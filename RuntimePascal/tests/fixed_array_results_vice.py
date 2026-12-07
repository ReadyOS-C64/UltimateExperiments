"""Replay numeric fixed-array results against the signed release disk."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import enter
from build_timing_vice import (Stopwatch, build_once, local_port, run_diskless,
                               shell_command_diskless, watch_iec)
from handbook_examples_vice import handbook_listings
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


FRAME_RESULT = """unit ArrayFrm;
interface function Value: word;
implementation
type Row = array[1..2] of word;
function Make: Row;
var A: Row;
begin A[1] := $3456; Exit(A) end;
function Value: word;
var B: Row;
begin B := Make(); Exit(B[1]) end;
end.
"""

OWNED_RESULT = FRAME_RESULT.replace("ArrayFrm", "ArrayOwn").replace(
    "function Make: Row;\nvar A: Row;", "var A, B: Row;\nfunction Make: Row;"
).replace("var B: Row;\n", "")

SCALAR = """unit Plain;
interface function Value: word;
implementation
function Value: word;
begin Exit(256) end;
end.
"""


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("host", choices=("standalone", "readyos"))
    parser.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    parser.add_argument("--reu-kib", type=int, default=256)
    args = parser.parse_args()

    symbols = symbols_for(args.products / args.host / "probe.prg")
    managed_version = symbols["object_fixed_array_value"]
    managed_provider = symbols["provider_array_value"]
    listings = handbook_listings()
    tutorial = "tutorial/05-contracts.md"
    cases = (
        ("ARRAYFRM", FRAME_RESULT, "3456", True),
        ("ARRAYOWN", OWNED_RESULT, "3456", True),
        ("PLAIN", SCALAR, "0100", False),
        ("ARRLIB", listings[tutorial, "ARRLIB"], "0041", True),
        ("ARRUSE", listings[tutorial, "ARRUSE"], "0042", True),
    )

    with TemporaryDirectory(prefix="rp-fixed-array-results-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(args.products / "runtimepascal.d81", disk)
        for name, source, _, _ in cases:
            file = folder / f"{name.lower()}.pas"
            file.write_text(source)
            disk_command(disk, "-write", file, f"{file.name},s")
        binary_port, text_port = local_port(), local_port()
        command = [
            environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound",
            f"-{args.standard}", "-reu", "-reusize", str(args.reu_kib), "-drive8type", "1581",
            "-drive8truedrive", "-8", str(disk), "-binarymonitor", "-binarymonitoraddress",
            f"ip4://127.0.0.1:{binary_port}", "-remotemonitor", "-remotemonitoraddress",
            f"ip4://127.0.0.1:{text_port}",
        ]
        with (folder / "vice.log").open("w") as log, Popen(command, stdout=log, stderr=STDOUT) as process:
            try:
                with connect(binary_port, process) as binary, connect(text_port, process) as text:
                    monitor, watch = Monitor(binary), Stopwatch(text)
                    enter(monitor, symbols)
                    start = watch.breakpoint(symbols["build_editor_source"])
                    stop = None
                    for name, _, result, managed in cases:
                        filename = f"{name}.PAS".encode("ascii")
                        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
                        serial = watch_iec(monitor, watch)
                        if name == "ARRUSE":
                            watch.detach_disk()
                        data, stop = build_once(monitor, symbols, watch, start, stop,
                                                serial_breakpoints=serial)
                        version = data["object_version"]
                        expected = (managed_version, managed_version + 1) if managed else (7,)
                        assert version in expected, (name, data)
                        slot = monitor.memory(symbols["current_slot"])[0]
                        providers = monitor.memory(symbols["module_heap_providers"] + slot)[0]
                        assert bool(providers & managed_provider) == managed, (name, providers)
                        run_diskless(monitor, symbols, watch, serial, result)
                        if name == "ARRUSE":
                            shell_command_diskless(monitor, symbols, watch, serial, b"\x8b",
                                                   "park_library", "F6 Release")
                            run_diskless(monitor, symbols, watch, serial, result)
                        for checkpoint in serial:
                            monitor.command(0x13, checkpoint.to_bytes(4, "little"))
                        print(f"{name} V{version} returned ${result}", flush=True)
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
