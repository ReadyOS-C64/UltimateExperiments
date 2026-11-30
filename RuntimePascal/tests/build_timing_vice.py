"""Measure 500-line F1 Build and rebuild on the signed C64 release in VICE."""

from argparse import ArgumentParser
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from shutil import copyfile
import socket
import subprocess
from tempfile import TemporaryDirectory

from acceptance_vice import enter, run
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "standalone": ("standalone", 128),
    "bankless": ("readyos", 128),
    "backed": ("readyos", 1024),
}
CLOCK_HZ = {"pal": 985_248, "ntsc": 1_022_730}
SOURCE_LINES = 500


@dataclass(frozen=True)
class Fixture:
    name: str
    source: bytes
    input_work: dict[str, int]
    expected: str


def fixture(name, lines, input_work, expected):
    source = ("\r".join(lines) + "\r").encode("ascii")
    assert source.count(b"\r") == SOURCE_LINES
    metrics = {**input_work, "blank_lines": lines.count(""), "comment_lines": 0}
    return Fixture(name, source, metrics, expected)


def pascal_fixture(element_count=400):
    values = [str(index % 10) for index in range(element_count)]
    lines = [
        "unit DenseP;",
        "",
        "interface",
        "function Value: byte;",
        "",
        "implementation",
        "",
        f"var Lut: array[{element_count}] of byte = (",
        *(f"{value}," for value in values[:-1]),
        values[-1],
        ");",
        "",
        "function Value: byte;",
        "begin",
        f"  Exit(Lut[{element_count - 1}])",
        "end;",
        "",
        "end.",
    ]
    lines[-1:-1] = [""] * (SOURCE_LINES - len(lines))
    return fixture("densep", lines, {"initializer_elements": len(values),
                                     "executable_statements": 1}, f"{int(values[-1]):02X}")


def arithmetic_fixture():
    update_count = 10
    lines = [
        "unit ArithP;",
        "interface",
        "function Value: word;",
        "implementation",
        "var Acc: word;",
        "function Value: word;",
        "begin",
        "  Acc := 1;",
        *(["  Acc := Acc + $0101;"] * update_count),
        "  if Acc > 256 then",
        "    Exit(Acc)",
        "  else",
        "    Exit(0)",
        "end;",
        "end.",
    ]
    lines[-1:-1] = [""] * (SOURCE_LINES - len(lines))
    return fixture("arithp", lines, {"executable_statements": update_count + 4,
                                     "arithmetic_updates": update_count,
                                     "conditional_branches": 1}, f"{1 + update_count * 257:04X}")


def assembly_fixture():
    header = [
        "assembly unit DenseA;",
        "interface",
        "function Value: byte;",
        "implementation",
        "function Value: byte;",
    ]
    tail = ["txa", ".endroutine", "end."]
    increment_count = SOURCE_LINES - len(header) - len(tail) - 1
    lines = [*header, "ldx #0", *(["inx"] * increment_count), *tail]
    return fixture("densea", lines, {"explicit_instructions": increment_count + 2},
                   f"{increment_count & 255:02X}")


class Stopwatch:
    """Use the text monitor only for cycle counts and exact execution stops."""

    def __init__(self, connection):
        self.connection = connection
        self.connection.settimeout(45)
        self.pending = b""

    def wait_for(self, pattern):
        match = re.search(pattern, self.pending)
        while match is None:
            block = self.connection.recv(4096)
            if not block:
                raise RuntimeError("VICE closed its text monitor connection")
            self.pending += block
            match = re.search(pattern, self.pending)
        self.pending = self.pending[match.end():]
        return match

    def send(self, command):
        self.connection.sendall(command.encode("ascii") + b"\n")

    def breakpoint(self, address):
        self.send(f"break exec {address:04x}")
        return int(self.wait_for(rb"BREAK: (\d+)\s+C:\$" +
                                 f"{address:04x}".encode("ascii"))[1])

    def stopped(self, checkpoint):
        self.wait_for(fr"#{checkpoint} \(Stop on\s+exec\b".encode("ascii"))

    def reset(self):
        self.send("stopwatch reset")
        self.wait_for(rb"Stopwatch reset to 0\.")

    def cycles(self):
        self.send("stopwatch")
        return int(self.wait_for(rb"Stopwatch:\s+(\d+)\r?\n")[1])


def build_return(monitor, start_address):
    """Read the shell JSR's saved return address at the compiler entry."""
    registers = {}
    data = monitor.command(0x31, b"\0")
    count = int.from_bytes(data[:2], "little")
    offset = 2
    for _ in range(count):
        length, register = data[offset:offset + 2]
        registers[register] = int.from_bytes(data[offset + 2:offset + 1 + length], "little")
        offset += 1 + length
    assert registers[0x03] == start_address
    stack = registers[0x04]
    lo = monitor.memory(0x100 + ((stack + 1) & 255))[0]
    hi = monitor.memory(0x100 + ((stack + 2) & 255))[0]
    return ((hi << 8 | lo) + 1) & 0xFFFF


def build_once(monitor, symbols, watch, start, end=None):
    monitor.keyboard(b"\x85")
    watch.stopped(start)
    if end is None:
        end = watch.breakpoint(build_return(monitor, symbols["build_editor_source"]))
    watch.reset()
    monitor.resume()
    watch.stopped(end)
    cycles = watch.cycles()
    status = monitor.memory(symbols["last_error"])[0]
    header = monitor.memory(symbols["meta"], 6)
    payload = header[3] + (256 if header[2] % 2 == 0 else 0)
    error_at = int.from_bytes(monitor.memory(symbols["error_at"], 2), "little")
    monitor.resume()
    if status:
        raise AssertionError(f"F1 Build reported ERROR ${status:02X} {error_at:04X}")
    monitor.wait_for("PUBLISHED")
    return ({"cycles": cycles, "payload_bytes": payload, "relocations": header[4],
             "imports": header[5], "object_version": header[2]}, end)


def local_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def measure(folder, disk, symbols, sample, profile, reu_kib, standard):
    binary_port = local_port()
    text_port = local_port()
    args = [
        os.environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound",
        f"-{standard}", "-reu", "-reusize", str(reu_kib), "-drive8type", "1581",
        "-drive8truedrive", "-8", str(disk), "-binarymonitor", "-binarymonitoraddress",
        f"ip4://127.0.0.1:{binary_port}", "-remotemonitor", "-remotemonitoraddress",
        f"ip4://127.0.0.1:{text_port}",
    ]
    with (folder / "vice.log").open("w") as log, subprocess.Popen(
        args, stdout=log, stderr=subprocess.STDOUT
    ) as process:
        try:
            with connect(binary_port, process) as binary, connect(text_port, process) as text:
                monitor = Monitor(binary)
                with monitor.stream:
                    enter(monitor, symbols)
                    if profile != "standalone":
                        is_bankless = monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
                        assert is_bankless == (profile == "bankless")
                    disk_action(monitor, symbols, 0x89, f"{sample.name.upper()}.PAS".encode(),
                                "SOURCE LOADED")
                    size = monitor.memory(symbols["edit_length"], 2)
                    assert int.from_bytes(size, "little") == len(sample.source)
                    assert monitor.memory(symbols["module_count"]) == b"\0"
                    watch = Stopwatch(text)
                    start = watch.breakpoint(symbols["build_editor_source"])
                    first, end = build_once(monitor, symbols, watch, start)
                    rebuild, _ = build_once(monitor, symbols, watch, start, end)
                    assert monitor.memory(symbols["module_count"]) == b"\1"
                    assert monitor.memory(symbols["last_error"]) == b"\0"
                    run(monitor, sample.expected)
        finally:
            if process.poll() is None:
                process.terminate()
    for trial in (first, rebuild):
        trial["c64_seconds"] = round(trial["cycles"] / CLOCK_HZ[standard], 6)
    return {
        "profile": profile,
        "video": standard,
        "reu_kib": reu_kib,
        "fixture": sample.name,
        "source_lines": SOURCE_LINES,
        "source_bytes": len(sample.source),
        **sample.input_work,
        "first": first,
        "rebuild": rebuild,
        "run_result": f"${sample.expected}",
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--products", type=Path, default=ROOT / "build/release",
                        help="signed build directory containing standalone/ and readyos/ symbol files")
    parser.add_argument("--disk", type=Path, default=ROOT / "releases/runtimepascal.d81",
                        help="signed D81 matching the symbol files")
    parser.add_argument("--profile", choices=PROFILES, action="append")
    parser.add_argument("--standard", choices=CLOCK_HZ, default="pal")
    parser.add_argument("--fixture", choices=("pascal", "assembly", "near-cap", "arithmetic"), action="append",
                        help="default: dense Pascal initializer and dense Assembly body")
    args = parser.parse_args()
    samples = {"pascal": pascal_fixture(), "assembly": assembly_fixture(),
               "near-cap": pascal_fixture(464), "arithmetic": arithmetic_fixture()}
    for profile in args.profile or ("standalone",):
        target, reu_kib = PROFILES[profile]
        symbols = symbols_for(args.products / target / "probe.prg")
        for name in args.fixture or ("pascal", "assembly"):
            sample = samples[name]
            with TemporaryDirectory(prefix="rp-build-timing-") as directory:
                folder = Path(directory)
                disk = folder / "timing.d81"
                copyfile(args.disk, disk)
                source = folder / f"{sample.name}.pas"
                source.write_bytes(sample.source)
                disk_command(disk, "-write", source, f"{source.name},s")
                result = measure(folder, disk, symbols, sample, profile, reu_kib, args.standard)
                print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
