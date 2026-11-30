"""Build, run and reload packed routine-local arrays on both C64 targets."""

from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import COMPARISON_FILE, PRODUCTS
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for


NESTED = """unit NestArr;
interface function Value: word;
implementation
type Cells = array[5..8] of word;
function Inner(arg: word): word;
var values: Cells;
begin values[5] := arg + 3; Exit(values[5] + values[6]) end;
function Value: word;
var values: Cells;
begin values[5] := 7; Exit(values[5] + Inner(4)) end;
end.
"""

BYTE_ARRAY = """unit ByteFrm;
interface function Value: byte;
implementation
function Value: byte;
var letters, other: array[300..303] of byte;
begin
    letters[302] := 21;
    other[302] := 9;
    Value := letters[302] + other[302] + letters[303]
end;
end.
"""

CHECKS = """unit FrmCheck;
interface
function Value: word;
procedure Bounds;
procedure Stack;
implementation
function Value: word;
var values: array[0..63] of word;
begin values[63] := 99; Exit(values[63]) end;
procedure Bounds;
var values: array[3..6] of word;
begin values[7] := 17 end;
procedure Stack;
var scratch: array[0..63] of word;
    ignored: word;
begin ignored := Value() end;
end.
"""


def put_fixtures(disk, folder):
    big = (ROOT / "examples/bigframe.pas").read_bytes()
    for name, source in (
        ("frmbad", big.replace(b"1..50", b"1..65")),
        ("nestarr", NESTED.encode("ascii")),
        ("bytefrm", BYTE_ARRAY.encode("ascii")),
        ("frmcheck", CHECKS.encode("ascii")),
    ):
        path = folder / (name + ".pas")
        path.write_bytes(source.replace(b"\n", b"\r"))
        disk_command(disk, "-write", path, path.name + ",s")


def resume_launcher(monitor):
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")


def verify(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"BIGFRAME.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    packed = symbols["object_packed_frame"]
    assert version in (packed, packed + 1)
    run(monitor, "1234")
    run(monitor, "1234")
    release(monitor, symbols)
    run(monitor, "1234")

    disk_action(monitor, symbols, 0x89, b"FRMBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $03")
    run(monitor, "1234")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"BIGFRAME.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"BIGFRAME.RPD", "DLL LOADED")

    for name, value in ((b"NESTARR.PAS", "000E"), (b"BYTEFRM.PAS", "1E"),
                        (b"FRMCHECK.PAS", "0063")):
        build(monitor, symbols, name)
        run(monitor, value)
    run_export(monitor, symbols, b"BOUNDS\r", "ERROR $16 0000")
    run_export(monitor, symbols, b"STACK\r", "ERROR $18 0000")
    run(monitor, "0063")


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"BIGFRAME.RPD", "DLL LOADED")
    run(monitor, "1234")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
    release(monitor, symbols)
    run(monitor, "1234")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-packed-array-") as temporary:
        folder = Path(temporary)
        for label, program, kib in (
            ("Standalone", "runtimepascal", 128),
            ("ReadyOS backed", "runtimepascal-readyos", 1024),
            ("ReadyOS bankless", "runtimepascal-readyos", 128),
        ):
            disk = folder / f"{program}-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", disk)
            put_fixtures(disk, folder)
            symbols = symbols_for(PRODUCTS / (program + ".prg"))
            run_monitor(disk, None, symbols, verify, reu_kib=kib)
            disk_command(disk, "-delete", "bigframe.pas,s")
            disk_command(disk, "-delete", COMPARISON_FILE)
            run_monitor(disk, None, symbols, reload, reu_kib=kib)
            print(f"{label}: packed frames, bounds, stack guard and source-free reload passed.",
                  flush=True)

        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        standalone = symbols_for(PRODUCTS / "runtimepascal.prg")
        run_monitor(folder / "runtimepascal-128.d81", None, hosted, reload, reu_kib=128)
        run_monitor(folder / "runtimepascal-readyos-128.d81", None, standalone, reload, reu_kib=128)
        print("The packed-frame DLL ran on the other host after each cross-host transfer.", flush=True)
