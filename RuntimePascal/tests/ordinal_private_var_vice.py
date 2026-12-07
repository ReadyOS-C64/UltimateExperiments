"""Verify checked private ordinal VAR calls after detaching the release disk."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import enter, run_export
from build_timing_vice import Stopwatch, local_port, run_diskless, shell_command_diskless, watch_iec
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


FORWARDED = """unit RefAlias;
interface function Value: byte;
implementation
type Small = 1..9; Twin = 1..9;
var UnitCell: Twin = 7;
function ReadCell(var Target: Small): byte;
begin Exit(Target) end;
function Relay(var Target: Small): byte;
begin Exit(ReadCell(Target)) end;
function Value: byte;
var Frame: Small = 1;
begin Exit(Relay(UnitCell) + ReadCell(Frame)) end;
end.
"""

ESCAPE = """unit RefCast;
interface function Value: word;
implementation
type Span = $100..$200;
procedure Raw(var Target: word);
begin Target := 1 end;
procedure Relay(var Target: Span);
begin Raw(Target) end;
function Value: word;
var Frame: Span = $100;
begin Relay(Frame); Exit(Frame) end;
end.
"""

ENUM = """unit RefEnum;
interface function Value: byte;
implementation
type Hue = (Red, Green); Shade = (Dawn, Dusk);
procedure Paint(var Cell: Hue);
begin Cell := Green end;
function Inspect(var Cell: Hue): byte;
begin if Cell = Green then Exit(Ord(Cell)) else Exit(0) end;
function Value: byte;
var Frame: Hue = Red;
begin Paint(Frame); Exit(Inspect(Frame)) end;
end.
"""

MIXED = """unit RefMixed;
interface function Value: byte; function Reject: byte; function Observe: byte;
implementation
type Small = 1..9;
var State: Small = 3;
procedure Put(var Cell: Small; Next: Small);
begin Cell := Next end;
function Value: byte; begin Put(State, 8); Exit(State) end;
function Reject: byte; begin Put(State, $105); Exit(State) end;
function Observe: byte; begin Exit(State) end;
end.
"""

MULTIWORD = """unit RefWide;
interface function Value: byte;
implementation
type Span = 1..9;
procedure Put(var Cell: Span; var Data: array of byte);
begin end;
function Value: byte;
begin Exit(1) end;
end.
"""

INTERACTION = """unit RefIndex;
interface function Value: byte;
implementation
type Tone = (Red, Green, Blue); Palette = array[Tone] of byte;
function SetTone(var C: Tone): byte;
var A: Palette;
begin
  A[Blue] := 9;
  C := Succ(C);
  Exit(A[C])
end;
function Value: byte;
var C: Tone = Green;
begin Exit(SetTone(C)) end;
end.
"""


def assignment(unit, width, bounds, initial, good, bad):
    return f"""unit {unit};
interface function Value: {width}; function Reject: {width}; function Observe: {width};
implementation
type Span = {bounds};
var State: Span = {initial};
procedure Put(var Cell: Span; Next: word);
begin Cell := Next end;
function Value: {width}; begin Put(State, {good}); Exit(State) end;
function Reject: {width}; begin Put(State, {bad}); Exit(State) end;
function Observe: {width}; begin Exit(State) end;
end.
"""


def source_bytes(source):
    return source.upper().replace("\n", "\r").encode("ascii")


def edit_source(monitor, symbols, watch, serial, source):
    monitor.keyboard(b"\x87")
    monitor.wait_state(symbols["edit_length"], b"\0\0")
    encoded = source_bytes(source)
    for start in range(0, len(encoded), 240):
        chunk = encoded[start:start + 240]
        monitor.keyboard(chunk)
        monitor.wait_state(symbols["edit_length"], (start + len(chunk)).to_bytes(2, "little"))
    returned = watch.breakpoint(symbols["shell_poll"])
    monitor.keyboard(b"\x03")
    watch.expect_checkpoint(monitor, returned, "Exit editor", serial)
    monitor.command(0x13, returned.to_bytes(4, "little"))


def damage_checkout(monitor, symbols, watch, serial):
    """Spoil the mounted copy after DMA and verify the native reject path."""
    checksum = watch.breakpoint(symbols["checksum_through_page"])
    returned = watch.breakpoint(symbols["shell_poll"])
    checkpoints = serial | {checksum: "ordinal checksum", returned: "Build return"}
    monitor.keyboard(b"\x85")
    while True:
        stopped = watch.next_checkpoint()
        assert stopped in checkpoints, f"Unexpected checkout checkpoint {stopped}"
        assert stopped != returned, "Build never checked the RPOVAR checkout"
        if stopped in serial:
            assert not monitor.memory(1)[0] & 2, f"Build used IEC {serial[stopped]}"
        elif monitor.memory(symbols["dma_reu"] + 1)[0] == symbols["stock_rpovar_page"]:
            address = symbols["ordinal_coordinator_ram"]
            monitor.write_memory(address, bytes((monitor.memory(address)[0] ^ 1,)))
            break
        monitor.resume()
    monitor.command(0x13, checksum.to_bytes(4, "little"))
    monitor.resume()
    watch.expect_checkpoint(monitor, returned, "Damaged RPOVAR Build", serial)
    monitor.command(0x13, returned.to_bytes(4, "little"))
    assert monitor.memory(symbols["last_error"]) == bytes((symbols["err_reu"],)), monitor.screen()


def replay(monitor, symbols, watch, *, corrupt=True):
    disk_action(monitor, symbols, 0x89, b"REFALIAS.PAS", "SOURCE LOADED")
    serial = watch_iec(monitor, watch)
    watch.detach_disk()

    def build(operation, source=None, *, error=0):
        if source is not None:
            edit_source(monitor, symbols, watch, serial, source)
        shell_command_diskless(monitor, symbols, watch, serial, b"\x85", "build_editor_source", operation)
        actual = monitor.memory(symbols["last_error"])[0]
        assert actual == error, (operation, f"wanted ${error:02X}, got ${actual:02X}", monitor.screen())

    def run(answer):
        run_diskless(monitor, symbols, watch, serial, answer)

    def rejected(operation, source, prior):
        build(operation, source, error=symbols["err_syntax"])
        run(prior)

    build("Matched unit, frame and forwarded VAR arguments")
    run("08")
    if corrupt:
        damage_checkout(monitor, symbols, watch, serial)
        run("08")
        build("Retry after damaged checkout")
        run("08")
    rejected("Reject different canonical bounds", FORWARDED.replace("Twin = 1..9", "Twin = 1..8"), "08")
    rejected("Reject an ordinal REU scalar declaration", FORWARDED.replace("UnitCell: Twin", "UnitCell: reu Twin"), "08")
    rejected("Reject forwarding to unchecked var word", ESCAPE, "08")
    rejected("Reject borrowing a checked by-value formal as var word",
             ESCAPE.replace("Relay(var Target", "Relay(Target"), "08")
    address_escape = ESCAPE.replace(
        "begin Raw(Target) end;",
        "var P: ^word; begin P := @Target; P^ := 1 end;",
    )
    rejected("Reject taking the address of an ordinal parameter", address_escape, "08")

    for label, source, answer in (
        ("Byte-range write", assignment("RefByte", "byte", "1..9", "3", "8", "$105"), "08"),
        ("Word-range write", assignment("RefWord", "word", "$100..$200", "$100", "$108", "$308"), "0108"),
        ("Mixed by-value and VAR header", MIXED, "08"),
    ):
        build(label, source)
        run(answer)
        run_export(monitor, symbols, b"REJECT\r", f"ERROR ${symbols['err_ordinal_range']:02X} 0000")
        run_export(monitor, symbols, b"OBSERVE\r", f"RESULT ${answer}")

    rejected("Reject a mixed multiword managed formal", MULTIWORD, "08")

    build("Enum VAR assignment and read through Ord", ENUM)
    run("01")
    rejected("Reject different enum in actual", ENUM.replace("Frame: Hue = Red", "Frame: Shade = Dawn"), "01")
    rejected("Reject different enum in assignment", ENUM.replace("Cell := Green", "Cell := Dusk"), "01")
    rejected("Reject raw numeric assignment to enum", ENUM.replace("Cell := Green", "Cell := 1"), "01")
    answer = "01"
    if all(symbols.get(name) for name in ("ordinal_array_nominal", "ordinal_step_stock")):
        build("VAR with a nominal array index and Succ", INTERACTION)
        answer = "09"
        run(answer)
    shell_command_diskless(monitor, symbols, watch, serial, b"\x8b", "park_library", "F6")
    run(answer)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("host", choices=("standalone", "readyos"))
    parser.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    parser.add_argument("--reu-kib", type=int, default=256)
    parser.add_argument("--drive-traps", action="store_true")
    args = parser.parse_args()
    symbols = symbols_for(args.products / args.host / "probe.prg")
    assert symbols["ordinal_var_stock"] == 1
    assert symbols["stock_rpovar_page"] == 0x6E
    assert symbols["stock_rpovar_capacity"] == 10
    with TemporaryDirectory(prefix="rp-ordinal-var-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(args.products / "runtimepascal.d81", disk)
        path = folder / "refalias.pas"
        path.write_bytes(source_bytes(FORWARDED))
        disk_command(disk, "-write", path, "refalias.pas,s")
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
                    if args.host == "readyos":
                        assert (monitor.memory(symbols["parser_helpers_bank"]) == b"\xff") == (args.reu_kib == 256)
                    replay(monitor, symbols, watch)
            finally:
                process.terminate()
    print(f"{args.host} {args.standard.upper()} {args.reu_kib} KiB passed private ordinal VAR and detached F6.")


if __name__ == "__main__":
    main()
