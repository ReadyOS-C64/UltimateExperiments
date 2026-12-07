"""Check signed ordinal stack locals and diskless rebuilds in VICE."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, run, run_export
from build_timing_vice import Stopwatch, build_once, local_port, run_diskless, watch_iec
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for

SOURCE = """unit OrdLoc;
interface function Value: word;
implementation
type Shade = (Red, Green, Blue);
     Tint = Green..Blue;
     Small = 5..7;
     Wide = 256..511;
     Count = Small;
function Extra: word;
var Left, Right: Count;
begin Left := 6; Exit(Left + Right) end;
function Value: word;
var Color: Tint;
    Big: Wide = 257;
    Last: Small;
begin
  Color := Blue;
  Big := Big + 1;
  if Color = Blue then Exit(Big + Ord(Color) + Extra() + Last);
  Exit(0)
end;
end.
"""
GUARD = """unit OrdGate;
interface
function Reject: word;
function Observe: word;
implementation
type Small = 5..7;
var Kept: word;
function Reject: word;
var Keeper: Small = 6;
begin
  Keeper := 261;
  Kept := Keeper;
  Exit(Keeper)
end;
function Observe: word;
begin Exit(Kept) end;
end.
"""
REJECTED_SOURCES = {
    "locbad": SOURCE.replace("Color := Blue;", "Color := 2;"),
    "locaddr": GUARD.replace("var Keeper: Small = 6;", "var Keeper: Small = 6; p: ^byte;")
        .replace("Keeper := 261;", "p := @Keeper;"),
    "locloop": GUARD.replace("Keeper := 261;", "for Keeper := 5 to 6 do begin end;"),
    "locinit": GUARD.replace("Keeper: Small = 6", "Keeper: Small = 8"),
}

def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("host", choices=("readyos", "standalone"))
    parser.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    args = parser.parse_args()
    products = args.products
    symbols = symbols_for(products / args.host / "probe.prg")
    if "ordinal_local_variables" not in symbols:
        parser.error("the signed build must include ordinal stack locals")
    rejected = {name: source for name, source in REJECTED_SOURCES.items()
                if name != "locloop" or "ordinal_typed_loops" not in symbols}
    with TemporaryDirectory(prefix="rp-ordinal-stack-locals-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(products / "runtimepascal.d81", disk)
        for name, text in {"ordloc": SOURCE, "ordgate": GUARD, **rejected}.items():
            source = folder / f"{name}.pas"
            source.write_text(text)
            disk_command(disk, "-write", source, f"{name}.pas,s")
        b, t = local_port(), local_port()
        cmd = [environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound", f"-{args.standard}",
               "-reu", "-reusize", "512" if args.host == "readyos" else "256", "-drive8type", "1581",
               "-drive8truedrive", "-8", str(disk), "-binarymonitor", "-binarymonitoraddress",
               f"ip4://127.0.0.1:{b}", "-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{t}"]
        with (folder / "vice.log").open("w") as log, Popen(cmd, stdout=log, stderr=STDOUT) as process:
            try:
                with connect(b, process) as binary, connect(t, process) as text:
                    monitor, watch = Monitor(binary), Stopwatch(text)
                    enter(monitor, symbols)
                    disk_action(monitor, symbols, 0x89, b"ORDLOC.PAS", "SOURCE LOADED")
                    start = watch.breakpoint(symbols["build_editor_source"])
                    data, end = build_once(monitor, symbols, watch, start)
                    monitor.command(0x13, start.to_bytes(4, "little"))
                    monitor.command(0x13, end.to_bytes(4, "little"))
                    print("Build", data, flush=True)
                    run(monitor, "0114")
                    build(monitor, symbols, b"ORDGATE.PAS")
                    run_export(monitor, symbols, b"REJECT\r",
                               f"ERROR ${symbols['err_ordinal_range']:02X} 0000")
                    run_export(monitor, symbols, b"OBSERVE\r", "RESULT $0006")
                    monitor.keyboard(b"\x8c")
                    monitor.wait_state(symbols["current_slot"], b"\0")
                    run(monitor, "0114")
                    print("Byte and word defaults, separate frames, enum result and rejected stack write passed.",
                          flush=True)
                    for name in rejected:
                        filename = f"{name.upper()}.PAS".encode()
                        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
                        status = symbols["err_limit"] if name == "locinit" else symbols["err_syntax"]
                        monitor.keyboard(b"\x85")
                        monitor.wait_state(symbols["last_error"], bytes((status,)))
                        monitor.wait_for(f"ERROR ${status:02X}")
                        assert monitor.memory(symbols["module_count"]) == b"\2"
                    disk_action(monitor, symbols, 0x89, b"ORDLOC.PAS", "SOURCE LOADED")
                    serial = watch_iec(monitor, watch)
                    watch.detach_disk()
                    start = watch.breakpoint(symbols["build_editor_source"])
                    data, _ = build_once(monitor, symbols, watch, start, serial_breakpoints=serial)
                    run_diskless(monitor, symbols, watch, serial, "0114")
                    print(f"{args.host} published and rebuilt ordinal locals without IEC.", data, flush=True)
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
