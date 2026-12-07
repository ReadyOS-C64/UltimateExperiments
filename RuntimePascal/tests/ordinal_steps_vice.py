"""Exercise scoped Succ and Pred in an exact combined D81."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, run, run_export
from build_timing_vice import (Stopwatch, build_once, local_port, run_diskless,
                               shell_command_diskless, watch_iec)
from ordinal_public_nominal_vice import ENUM_PROVIDER
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


ONCE = """unit StepOnce;
interface function Score:byte;
implementation
var Calls:byte;
function ReadIn(dummy:byte):byte;
begin Calls := Calls+1; Exit(5) end;
function Score:byte;
var Item:byte;
begin
  Item := Succ(ReadIn(0));
  Exit(Calls*16+Item)
end;
end.
"""

WORD = """unit StepWord;
interface function Score:word;
implementation
var Input:word = 256;
function Score:word;
begin Exit(Pred(Succ(Input))) end;
end.
"""

NOMINAL = """unit StepEnum;
interface function Score:byte;
implementation
type Hue = (Red, Green, Blue);
     Band = Green..Blue;
var Tone:Band = Green;
function Score:byte;
begin
  Tone := Succ(Tone);
  Exit(Ord(Tone)+10)
end;
end.
"""

LIMITS = """unit StepEdge;
interface function BadUpper:byte; function Observe:byte; function BadLower:word; function BadLocal:byte;
implementation
type Narrow = 5..7;
var Edge:Narrow = 7;
function BadUpper:byte;
begin Edge := Succ(Edge); Exit(Edge) end;
function Observe:byte;
begin Exit(Edge) end;
function BadLower:word;
begin Exit(Pred(0)) end;
function BadLocal:byte;
var Item:Narrow = 7;
begin Exit(Succ(Item)) end;
end.
"""

SHADOW = """unit StepHide;
interface function Score:byte;
implementation
function Succ(x:byte):byte;
begin Exit(x+3) end;
function Pred(x:byte):byte;
begin Exit(x+4) end;
function Score:byte;
begin Exit(Succ(7)+Pred(7)) end;
end.
"""

INVALID = NOMINAL.replace("Band = Green..Blue;", "Band = Green..Blue; Other = (Off,On);").replace(
    "Succ(Tone)", "Succ(On)"
)
TOO_DEEP = WORD.replace("Pred(Succ(Input))", "Succ(" * 10 + "Input" + ")" * 10)
NEAR_DEPTH = WORD.replace("StepWord", "StepNear").replace(
    "Pred(Succ(Input))", "Succ(" * 5 + "Input" + ")" * 5
)

MIXED = """unit StepMix;
interface function Value:word;
implementation
uses OrdPub;
type Row = record X:word end;
type Hue = OrdPub.Shade;
type Span = 1..2;
type Samples = array[Span] of byte;
var Data:Samples = (1,2);
    Item:Row = ($3456);
function MakeRow:Row;
begin Exit(Item) end;
function Value:word;
var I:Span; T:Hue;
begin
  T := OrdPub.Green;
  for I := 1 to Succ(1) do begin end;
  Exit(MakeRow().X + Data[I])
end;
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
    assert "ordinal_step_stock" in symbols
    mixed = all(name in symbols for name in ("ordinal_typed_loops", "ordinal_array_domains", "record_selector_parse_bytes"))
    with TemporaryDirectory(prefix="rp-ordinal-steps-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(args.products / "runtimepascal.d81", disk)
        fixtures = {
            "steponce": ONCE, "stepword": WORD, "stepenum": NOMINAL, "stepedge": LIMITS,
            "stephide": SHADOW, "stepbad": INVALID, "stepdeep": TOO_DEEP, "stepnear": NEAR_DEPTH,
        }
        if mixed:
            fixtures.update(ordpub=ENUM_PROVIDER, stepmix=MIXED)
        for name, source in fixtures.items():
            path = folder / f"{name}.pas"
            path.write_text(source)
            disk_command(disk, "-write", path, f"{name}.pas,s")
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
                    if args.host == "readyos":
                        stock_only = monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
                        assert stock_only == (args.reu_kib == 256)
                        bank = monitor.memory(symbols["ordinal_stock_bank"])
                        assert bank != b"\xff"
                    for filename, answer in (
                        (b"STEPONCE.PAS", "16"), (b"STEPWORD.PAS", "0100"),
                        (b"STEPENUM.PAS", "0C"), (b"STEPHIDE.PAS", "15"), (b"STEPNEAR.PAS", "0105"),
                    ):
                        try:
                            build(monitor, symbols, filename)
                        except AssertionError:
                            print(filename, "status", monitor.memory(symbols["last_error"]),
                                  "cursor", monitor.memory(symbols["error_at"], 2), flush=True)
                            raise
                        run(monitor, answer)
                        print(filename.decode(), answer, flush=True)
                    build(monitor, symbols, b"STEPEDGE.PAS")
                    run_export(monitor, symbols, b"BADUPPER\r", "ERROR $1A 0000")
                    run_export(monitor, symbols, b"OBSERVE\r", "RESULT $07")
                    run_export(monitor, symbols, b"BADLOWER\r", "ERROR $1A 0000")
                    run_export(monitor, symbols, b"BADLOCAL\r", "ERROR $1A 0000")
                    print("Both edges rejected and bounded assignment preserved.", flush=True)
                    disk_action(monitor, symbols, 0x89, b"STEPBAD.PAS", "SOURCE LOADED")
                    monitor.keyboard(b"\x85")
                    monitor.wait_for("ERROR $02")
                    assert monitor.memory(symbols["last_error"]) == b"\2"
                    print("Mismatched nominal root rejected.", flush=True)
                    disk_action(monitor, symbols, 0x89, b"STEPDEEP.PAS", "SOURCE LOADED")
                    monitor.keyboard(b"\x85")
                    monitor.wait_for("ERROR $03")
                    assert monitor.memory(symbols["last_error"]) == b"\3"
                    build(monitor, symbols, b"STEPENUM.PAS")
                    run(monitor, "0C")
                    print("Expression-depth abort returned the parser to a usable state.", flush=True)
                    if mixed:
                        build(monitor, symbols, b"ORDPUB.PAS")
                    filename, answer = (b"STEPMIX.PAS", "3458") if mixed else (b"STEPWORD.PAS", "0100")
                    disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
                    checkpoints = watch_iec(monitor, watch)
                    watch.detach_disk()
                    address = watch.breakpoint(symbols["build_editor_source"])
                    data, stop = build_once(monitor, symbols, watch, address, serial_breakpoints=checkpoints)
                    run_diskless(monitor, symbols, watch, checkpoints, answer)
                    shell_command_diskless(monitor, symbols, watch, checkpoints, b"\x8b", "park_library",
                                           "F6 Release")
                    run_diskless(monitor, symbols, watch, checkpoints, answer)
                    if args.host == "readyos":
                        monitor.keyboard(b"\x02")
                        monitor.wait_for("READY OS")
                        resume = watch.breakpoint(symbols["shell_poll"])
                        monitor.keyboard(b"\r")
                        watch.expect_checkpoint(monitor, resume, "ReadyOS resume", checkpoints)
                        monitor.command(0x13, resume.to_bytes(4, "little"))
                        assert monitor.memory(symbols["ordinal_stock_bank"]) == bank
                        run_diskless(monitor, symbols, watch, checkpoints, answer)
                        build_once(monitor, symbols, watch, address, stop, serial_breakpoints=checkpoints)
                        run_diskless(monitor, symbols, watch, checkpoints, answer)
                    print(f"{args.host} {args.standard.upper()} {args.reu_kib} KiB passed detached {filename!r}",
                          data, flush=True)
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
