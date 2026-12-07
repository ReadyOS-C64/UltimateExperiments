"""Keep ordinary var parameters from bypassing a checked ordinal type."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import enter
from build_timing_vice import (
    Stopwatch, build_once, local_port, run_diskless, shell_command_diskless, watch_iec,
)
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


SOURCE = """unit OrdRef;
interface function Value: byte;
implementation
var Cell: byte = 4;
procedure SetByte(var Target: byte);
begin Target := 10 end;
function Value: byte;
begin SetByte(Cell); Exit(Cell) end;
end.
"""

POINTER = """unit OrdRef;
interface function Value: byte;
implementation
var Cell: byte = 4;
    P: ^byte;
function Value: byte;
begin P := @Cell; P^ := 10; Exit(Cell) end;
end.
"""

FORWARDED = """unit RefPlain;
interface function Value: word;
implementation
var Cell: byte;
    Wide: word;
procedure SetByte(var Target: byte);
begin Target := 7 end;
procedure SetWord(var Target: word);
begin Target := $1200 end;
procedure Relay(var Target: byte);
begin SetByte(Target) end;
function Value: word;
var Local: byte;
begin
  Relay(Cell);
  Relay(Local);
  SetWord(Wide);
  Exit(Wide + Cell + Local)
end;
end.
"""

REJECTED = {
    b"NARROW.PAS": SOURCE.replace("var Cell: byte", "type Small = 1..9;\nvar Cell: Small"),
    b"NOMINAL.PAS": SOURCE.replace("var Cell: byte = 4;", "type Shade = (Red, Green);\nvar Cell: Shade = Red;")
        .replace("Exit(Cell)", "Exit(Ord(Cell))"),
}


def replay_forwarded(monitor, watch, symbols):
    disk_action(monitor, symbols, 0x89, b"REFPLAIN.PAS", "SOURCE LOADED")
    serial = watch_iec(monitor, watch)
    watch.detach_disk()
    canaries = {}
    if "readyos_scalar_reference" in symbols:
        for phase, seals in (("parse", 0), ("emit", 2)):
            address = symbols[f"{phase}_record_selector_dispatch"]
            size = symbols[f"record_selector_{phase}_bytes"] + seals
            canary = bytes((index * 11 + address) & 255 for index in range(size))
            canaries[address] = canary
            monitor.write_memory(address, canary)
    for operation in ("F1 plain references", "F1 replacement with plain references"):
        shell_command_diskless(monitor, symbols, watch, serial, b"\x85", "build_editor_source", operation)
        assert monitor.memory(symbols["last_error"]) == b"\0", monitor.screen()
        for address, canary in canaries.items():
            assert monitor.memory(address, len(canary)) == canary, f"Unrestored bytes at ${address:04X}"
        run_diskless(monitor, symbols, watch, serial, "120E")
    shell_command_diskless(monitor, symbols, watch, serial, b"\x8b", "park_library", "F6")
    run_diskless(monitor, symbols, watch, serial, "120E")


def replay(monitor, watch, symbols, sources, rejected):
    start = watch.breakpoint(symbols["build_editor_source"])
    end = None
    fingerprint = None
    for filename in sources:
        if filename == b"REFPLAIN.PAS":
            continue
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
        serial = watch_iec(monitor, watch)
        if filename not in rejected:
            _, end = build_once(monitor, symbols, watch, start, end, serial_breakpoints=serial)
            fingerprint = tuple(monitor.memory(symbols[name]) for name in ("module_sum", "module_sum_hi"))
        else:
            try:
                build_once(monitor, symbols, watch, start, end, serial_breakpoints=serial)
            except AssertionError as error:
                assert f"ERROR ${symbols['err_syntax']:02X}" in str(error), (filename, error)
            else:
                raise AssertionError(f"{filename.decode()} allowed a mutable ordinal to become an ordinary byte")
            assert tuple(monitor.memory(symbols[name]) for name in ("module_sum", "module_sum_hi")) == fingerprint
        assert monitor.memory(symbols["module_count"]) == b"\1"
        run_diskless(monitor, symbols, watch, serial, "0A")
        for checkpoint in serial:
            monitor.command(0x13, checkpoint.to_bytes(4, "little"))
    for checkpoint in (start, end):
        monitor.command(0x13, checkpoint.to_bytes(4, "little"))
    replay_forwarded(monitor, watch, symbols)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("host", choices=("standalone", "readyos"))
    parser.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    parser.add_argument("--reu-kib", type=int, default=256)
    parser.add_argument("--positive-only", action="store_true", help="exercise ordinary reference calls")
    parser.add_argument("--check-address-of", action="store_true", help="exercise ordinary and ordinal @ operands")
    parser.add_argument("--drive-traps", action="store_true")
    args = parser.parse_args()
    symbols = symbols_for(args.products / args.host / "probe.prg")
    sources = {b"ORDREF.PAS": SOURCE, b"REFPLAIN.PAS": FORWARDED}
    rejected = {} if args.positive_only else dict(REJECTED)
    if args.check_address_of:
        sources[b"PTRREF.PAS"] = POINTER
        if not args.positive_only:
            rejected[b"PTRBAD.PAS"] = POINTER.replace("var Cell: byte", "type Small = 1..9;\nvar Cell: Small")
    sources.update(rejected)
    with TemporaryDirectory(prefix="rp-ordinal-reference-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(args.products / "runtimepascal.d81", disk)
        for filename, content in sources.items():
            name = filename.decode().lower()
            source = folder / name
            source.write_bytes(content.replace("\n", "\r").encode("ascii"))
            disk_command(disk, "-write", source, f"{name},s")
        binary_port, text_port = local_port(), local_port()
        drive = ["+drive8truedrive", "-trapdevice8"] if args.drive_traps else ["-drive8truedrive"]
        command = [
            environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound",
            f"-{args.standard}", "-reu", "-reusize", str(args.reu_kib), "-drive8type", "1581",
            *drive, "-8", str(disk), "-binarymonitor", "-binarymonitoraddress",
            f"ip4://127.0.0.1:{binary_port}", "-remotemonitor", "-remotemonitoraddress",
            f"ip4://127.0.0.1:{text_port}",
        ]
        with (folder / "vice.log").open("w") as log, Popen(command, stdout=log, stderr=STDOUT) as process:
            try:
                with connect(binary_port, process) as binary, connect(text_port, process) as text:
                    monitor, watch = Monitor(binary), Stopwatch(text)
                    enter(monitor, symbols, ready_timeout=90)
                    replay(monitor, watch, symbols, sources, rejected)
            finally:
                process.terminate()
    checks = "ordinary byte, word, local and forwarded var calls"
    if args.check_address_of:
        checks += " and ordinary @ operands"
    if rejected:
        checks += f" and rejected {len(rejected)} incompatible ordinal aliases"
    print(f"{args.host} {args.standard} {args.reu_kib} KiB accepted {checks}. "
          "Detached rebuild and restore used zero IEC.")


if __name__ == "__main__":
    main()
