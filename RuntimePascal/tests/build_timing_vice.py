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
    expected_body: bytes = b""


def fixture(name, lines, input_work, expected, *, expected_body=b""):
    source = ("\r".join(lines) + "\r").encode("ascii")
    assert source.count(b"\r") == SOURCE_LINES
    metrics = {**input_work, "blank_lines": lines.count(""), "comment_lines": 0}
    return Fixture(name, source, metrics, expected, expected_body)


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


def opcode_fixture(*, symbolic_branches=True):
    # This source table is the baseline NMOS instruction specification.
    # The signed profiles use a different packed representation for its rows.
    table = (ROOT / "src/asmopcodes.asm").read_text()
    rows = re.findall(r'!byte (\d+) : !text "([a-z]{3})" : !byte ([^\n]+)', table)
    operands = (
        ("", b""), (" A", b""), (" #$42", b"\x42"), (" $21", b"\x21"),
        (" $21,X", b"\x21"), (" $21,Y", b"\x21"), (" $1234", b"\x34\x12"),
        (" $1234,X", b"\x34\x12"), (" $1234,Y", b"\x34\x12"),
        (" ($1234)", b"\x34\x12"), (" ($21,X)", b"\x21"), (" ($21),Y", b"\x21"),
        ("", b"\xfe"),
    )
    lines = ["assembly unit OpForms;", "interface", "function Value: byte;",
             "implementation", "function Value: byte;", "LDA #42", "RTS"]
    expected = bytearray((0xA9, 42, 0x60))
    form_count = 0
    for count, name, row in rows:
        fields = row.split(",")
        assert len(fields) == 2 * int(count)
        for mode, opcode in zip(fields[::2], fields[1::2]):
            mode = int(mode)
            mnemonic = name.upper() if form_count % 2 else name
            syntax, encoded = operands[mode]
            if mode == 12:
                # Branch to the same instruction in either source form.
                # The early return keeps these cases out of the run path.
                line = f"L{name}: {mnemonic} L{name}" if symbolic_branches else f"{mnemonic} -2"
            else:
                line = mnemonic + syntax
            lines.append(line)
            expected.extend((int(opcode[1:], 16), *encoded))
            form_count += 1
    assert form_count == 151
    lines.extend([""] * (SOURCE_LINES - len(lines) - 2))
    lines.extend((".endroutine", "end."))
    name = "opforms" if symbolic_branches else "plainops"
    return fixture(name, lines, {"opcode_forms": form_count}, "2A", expected_body=bytes(expected))


def relocation_fixture():
    lines = (ROOT / "examples/asmaddr.pas").read_text().splitlines()
    lines.insert(lines.index("implementation") + 1, "const Answer = 42;")
    lines[lines.index("Data: .byte 7,42")] = "Data: .byte 7,Answer"
    lines[-1:-1] = [""] * (SOURCE_LINES - len(lines))
    return fixture("reloc", lines, {"named_constants": 1, "relocation_example": 1}, "2A")


def macro_library_fixture():
    lines = (ROOT / "examples/asmlib.pas").read_text().splitlines()
    lines[-1:-1] = [""] * (SOURCE_LINES - len(lines))
    return fixture("asmlib", lines, {"macro_libraries": 1}, "2A")


def paged_macro_fixture():
    lines = (ROOT / "examples/asmctl.pas").read_text().splitlines()
    body = lines.index("    lda #7")
    lines[body] = "    lda #';' ; quoted semicolon"
    comment = "    ; " + "body comment before the next operation " * 3
    lines[body:body] = [comment] * 29
    definition = lines.index("        .assert Enabled")
    lines.insert(definition, comment)
    lines[-1:-1] = [""] * (SOURCE_LINES - len(lines))
    return fixture("parkmac", lines, {"uses_parked_source": 1}, "5E")


def dense_macro_fixture():
    iterations = 245
    lines = [
        "assembly unit MacDense;",
        "interface",
        "function Value: byte;",
        "implementation",
        "function Value: byte;",
        "    ldx #0",
        "    .mcall Tick",
        "    .mcall Tick",
        "    txa",
        "    .macro Tick",
        f"        .repeat {iterations}",
        "            inx",
        "        .endrep",
        "    .endmacro",
        ".endroutine",
        "end.",
    ]
    lines[-1:-1] = [""] * (SOURCE_LINES - len(lines))
    increments = 2 * iterations
    expected_body = bytes((0xa2, 0)) + bytes((0xe8,)) * increments + bytes((0x8a, 0x60))
    return fixture("macdense", lines, {"expanded_instructions": increments + 2},
                   f"{increments & 255:02X}", expected_body=expected_body)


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

    def next_checkpoint(self):
        return int(self.wait_for(rb"#(\d+) \(Stop on\s+exec\b")[1])

    def reset(self):
        self.send("stopwatch reset")
        self.wait_for(rb"Stopwatch reset to 0\.")

    def cycles(self):
        self.send("stopwatch")
        return int(self.wait_for(rb"Stopwatch:\s+(\d+)\r?\n")[1])

    def expect_checkpoint(self, monitor, expected, operation, serial_breakpoints):
        while True:
            stopped = self.next_checkpoint()
            if stopped == expected:
                return
            if stopped not in serial_breakpoints:
                raise AssertionError(f"{operation} reached unexpected VICE checkpoint {stopped}")
            # VICE also stops for compiler code executing in RAM under
            # KERNAL at the same numeric address. IEC requires HIRAM on.
            if not monitor.memory(1)[0] & 2:
                monitor.resume()
                continue
            routine = serial_breakpoints[stopped]
            raise AssertionError(f"{operation} used IEC {routine} after {self.cycles():,} cycles")

    def detach_disk(self):
        prompt = rb"(?s)(.*?)\(C:\$[0-9a-f]+\) "
        self.wait_for(prompt)
        self.send("detach 8")
        response = self.wait_for(prompt)[1]
        if re.search(rb"error|could not|cannot", response, flags=re.IGNORECASE):
            raise AssertionError(f"VICE could not detach drive 8: {response!r}")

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


def build_once(monitor, symbols, watch, start, end=None, *, serial_breakpoints=None):
    monitor.keyboard(b"\x85")
    watch.stopped(start)
    if end is None:
        end = watch.breakpoint(build_return(monitor, symbols["build_editor_source"]))
    watch.reset()
    monitor.resume()
    if serial_breakpoints is None:
        watch.stopped(end)
    else:
        watch.expect_checkpoint(monitor, end, "F1 Build", serial_breakpoints)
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


def watch_iec(monitor, watch):
    # Break at the ROM destinations so internal KERNAL calls count too.
    # LISTEN and TALK initiate writes/reads. Check the byte entry points
    # as well so a compiler cannot reuse a pre-opened IEC channel.
    routines = {0xFFB1: "LISTEN", 0xFFB4: "TALK", 0xFFA8: "CIOUT",
                0xFFA5: "ACPTR", 0xFF93: "SECOND", 0xFF96: "TKSA"}
    checkpoints = {}
    for entry, name in routines.items():
        jump = monitor.memory(entry, 3)
        if jump[0] != 0x4C:
            raise ValueError(f"Expected a ROM JMP at ${entry:04X}")
        address = int.from_bytes(jump[1:], "little")
        checkpoints[watch.breakpoint(address)] = name
    return checkpoints


def shell_command_diskless(monitor, symbols, watch, serial, key, entry, operation):
    start = watch.breakpoint(symbols[entry])
    watch.reset()
    monitor.keyboard(key)
    watch.expect_checkpoint(monitor, start, operation, serial)
    stop = watch.breakpoint(symbols["shell_poll"])
    monitor.resume()
    watch.expect_checkpoint(monitor, stop, operation, serial)
    for checkpoint in (start, stop):
        monitor.command(0x13, checkpoint.to_bytes(4, "little"))


def run_diskless(monitor, symbols, watch, serial, expected):
    shell_command_diskless(monitor, symbols, watch, serial, b"\x86", "run_current", "F3 Run")
    monitor.wait_for(f"RESULT ${expected}", last_line=True)


def check_reload(monitor, symbols, watch, serial, sample, profile, build_start, build_end):
    shell_command_diskless(monitor, symbols, watch, serial, b"\x8b", "park_library", "F6 Release")
    assert monitor.memory(symbols["module_pages"], symbols["max_modules"]) == bytes(symbols["max_modules"])
    run_diskless(monitor, symbols, watch, serial, sample.expected)
    if profile == "standalone":
        return
    ordinal_stock = symbols.get("ordinal_stock_bank")
    ordinal_bank = monitor.memory(ordinal_stock) if ordinal_stock is not None else None
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    resume = watch.breakpoint(symbols["shell_poll"])
    watch.reset()
    monitor.keyboard(b"\r")
    watch.expect_checkpoint(monitor, resume, "ReadyOS resume", serial)
    monitor.command(0x13, resume.to_bytes(4, "little"))
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    assert monitor.memory(symbols["module_count"]) == b"\1"
    if ordinal_stock is not None:
        assert monitor.memory(ordinal_stock) == ordinal_bank
    run_diskless(monitor, symbols, watch, serial, sample.expected)
    build_once(monitor, symbols, watch, build_start, build_end, serial_breakpoints=serial)
    run_diskless(monitor, symbols, watch, serial, sample.expected)


def measure(folder, disk, symbols, sample, profile, reu_kib, standard, *, require_diskless=False,
            detach=False, verify_reload=False):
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
                    serial = watch_iec(monitor, watch) if require_diskless else None
                    if detach:
                        watch.detach_disk()
                    first, end = build_once(monitor, symbols, watch, start, serial_breakpoints=serial)
                    if sample.input_work.get("uses_parked_source"):
                        assert monitor.memory(symbols["source_parked"]) == b"\1"
                    rebuild, _ = build_once(monitor, symbols, watch, start, end, serial_breakpoints=serial)
                    assert monitor.memory(symbols["module_count"]) == b"\1"
                    assert monitor.memory(symbols["last_error"]) == b"\0"
                    if sample.expected_body:
                        obj = monitor.memory(symbols["object"], 512)
                        assert sample.expected_body in obj, f"Emitted instruction bytes differ in {sample.name}"
                    if serial is None:
                        run(monitor, sample.expected)
                    else:
                        run_diskless(monitor, symbols, watch, serial, sample.expected)
                        if verify_reload:
                            check_reload(monitor, symbols, watch, serial, sample, profile, start, end)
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
    parser.add_argument("--reu-kib", type=int, help="override the profile's emulated REU size")
    parser.add_argument("--standard", choices=CLOCK_HZ, default="pal")
    parser.add_argument("--fixture", choices=("pascal", "assembly", "opcode-forms", "plain-opcodes", "relocation",
                                              "macro-library", "macro-pages", "macro-dense",
                                              "near-cap", "arithmetic"),
                        action="append",
                        help="default: dense Pascal initializer and dense Assembly body")
    parser.add_argument("--require-diskless", action="store_true",
                        help="fail if Build or Run reaches a C64 serial-bus routine")
    parser.add_argument("--detach-disk", action="store_true",
                        help="detach drive 8 after staging the source")
    parser.add_argument("--verify-reload", action="store_true",
                        help="also check F6 and ReadyOS resume with drive 8 detached")
    args = parser.parse_args()
    if args.detach_disk and not args.require_diskless:
        parser.error("--detach-disk requires --require-diskless")
    if args.verify_reload and not args.detach_disk:
        parser.error("--verify-reload requires --detach-disk")
    samples = {"pascal": pascal_fixture(), "assembly": assembly_fixture(),
               "opcode-forms": opcode_fixture(),
               "plain-opcodes": opcode_fixture(symbolic_branches=False), "relocation": relocation_fixture(),
               "macro-library": macro_library_fixture(), "macro-pages": paged_macro_fixture(),
               "macro-dense": dense_macro_fixture(),
               "near-cap": pascal_fixture(464), "arithmetic": arithmetic_fixture()}
    for profile in args.profile or ("standalone",):
        target, reu_kib = PROFILES[profile]
        reu_kib = args.reu_kib or reu_kib
        symbols = symbols_for(args.products / target / "probe.prg")
        for name in args.fixture or ("pascal", "assembly"):
            sample = samples[name]
            with TemporaryDirectory(prefix="rp-build-timing-") as directory:
                folder = Path(directory)
                disk = folder / "timing.d81"
                copyfile(args.disk, disk)
                source = folder / f"{sample.name}.pas"
                source.write_bytes(sample.source)
                if name == "macro-library":
                    disk_command(disk, "-delete", f"{source.name},s")
                disk_command(disk, "-write", source, f"{source.name},s")
                result = measure(folder, disk, symbols, sample, profile, reu_kib, args.standard,
                                 require_diskless=args.require_diskless, detach=args.detach_disk,
                                 verify_reload=args.verify_reload)
                print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
