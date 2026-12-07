"""Replay guarded enum and subrange counted loops across the native editor and Run."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, run, run_export
from build_timing_vice import Stopwatch, build_once, local_port, run_diskless, watch_iec
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


NOMINAL = """unit LoopNom;
interface function Value: word;
implementation
type Shade = (Red, Green, Blue, Amber);
     Tint = Green..Amber;
var Tone: Tint;
function Value: word;
var Local: Tint;
    Sum: word;
begin
  for Tone := Green to Amber do Sum := Sum + Ord(Tone);
  for Local := Amber downto Green step 2 do Sum := Sum + Ord(Local);
  Exit(Sum)
end;
end.
"""

NUMERIC = """unit LoopNum;
interface function Value: word;
implementation
type Narrow = 5..7;
     Wide = 256..260;
var Small: Narrow;
function Value: word;
var Big: Wide;
    Sum: word;
begin
  for Small := 5 to 7 do Sum := Sum + Small;
  for Big := 260 downto 256 step 2 do Sum := Sum + Big;
  Exit(Sum)
end;
end.
"""

GUARD = """unit LoopGate;
interface
function BadBegin:word;
function BadEnd:word;
function Observe:word;
implementation
type Narrow = 5..7;
var Seen, Visits: word;
    Small: Narrow = 6;
function BadBegin:word;
var Local: Narrow = 6;
begin
  for Local := 261 to 5 do Visits := Visits+1;
  Seen := Local;
  Exit(Visits)
end;
function BadEnd:word;
begin
  for Small := 5 downto 261 do Visits := Visits+1;
  Seen := Small;
  Exit(Visits)
end;
function Observe:word;
begin Exit(Seen + Visits) end;
end.
"""

BAD = {
    "wrongroot": NOMINAL.replace("Tint = Green..Amber;", "Tint = Green..Amber; Other = (Off,On);")
                        .replace("Tone := Green to Amber", "Tone := Green to On"),
    "reassign": NUMERIC.replace("do Sum := Sum + Small", "do Small := 6"),
    "nest": NUMERIC.replace("do Sum := Sum + Small", "do for Small := 5 to 7 do Sum := Sum + Small"),
}


def exercise(monitor, symbols, watch):
    enter(monitor, symbols, ready_timeout=90 if "readyos_token" in symbols else 40)
    build(monitor, symbols, b"LOOPNOM.PAS")
    run(monitor, "000A")
    build(monitor, symbols, b"LOOPNUM.PAS")
    run(monitor, "0318")
    build(monitor, symbols, b"LOOPGATE.PAS")
    run_export(monitor, symbols, b"BADBEGIN\r", "ERROR $1A 0000")
    run_export(monitor, symbols, b"OBSERVE\r", "RESULT $0006")
    run_export(monitor, symbols, b"BADEND\r", "ERROR $1A 0000")
    run_export(monitor, symbols, b"OBSERVE\r", "RESULT $0005")
    for name in BAD:
        disk_action(monitor, symbols, 0x89, f"{name.upper()}.PAS".encode(), "SOURCE LOADED")
        status = symbols["err_syntax"]
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes((status,)))
        monitor.wait_for(f"ERROR ${status:02X}")
        assert monitor.memory(symbols["module_count"]) == b"\3"

    disk_action(monitor, symbols, 0x89, b"LOOPNOM.PAS", "SOURCE LOADED")
    serial = watch_iec(monitor, watch)
    watch.detach_disk()
    start = watch.breakpoint(symbols["build_editor_source"])
    data, stop = build_once(monitor, symbols, watch, start, serial_breakpoints=serial)
    run_diskless(monitor, symbols, watch, serial, "000A")
    if "readyos_token" in symbols:
        bank = monitor.memory(symbols["ordinal_stock_bank"])
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        resume = watch.breakpoint(symbols["shell_poll"])
        monitor.keyboard(b"\r")
        watch.expect_checkpoint(monitor, resume, "ReadyOS resume", serial)
        monitor.command(0x13, resume.to_bytes(4, "little"))
        assert monitor.memory(symbols["ordinal_stock_bank"]) == bank
        run_diskless(monitor, symbols, watch, serial, "000A")
        build_once(monitor, symbols, watch, start, stop, serial_breakpoints=serial)
        run_diskless(monitor, symbols, watch, serial, "000A")
    return data


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("host", choices=("readyos", "standalone"))
    parser.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    parser.add_argument("--reu-kib", type=int, default=256)
    args = parser.parse_args()
    symbols = symbols_for(args.products / args.host / "probe.prg")
    assert symbols["ordinal_typed_loops"] == 1
    with TemporaryDirectory(prefix="rp-typed-loops-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(args.products / "runtimepascal.d81", disk)
        for name, value in {"loopnom": NOMINAL, "loopnum": NUMERIC, "loopgate": GUARD, **BAD}.items():
            source = folder / f"{name}.pas"
            source.write_text(value)
            disk_command(disk, "-write", source, f"{name}.pas,s")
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
                    data = exercise(Monitor(binary), symbols, Stopwatch(text))
            finally:
                process.terminate()
    print(f"{args.host} {args.standard.upper()} at {args.reu_kib} KiB passed typed loop "
          "controls, endpoint guards, rollback and a detached rebuild.", data, flush=True)


if __name__ == "__main__":
    main()
