"""Compile and exercise record-array row assignment on each boot path."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


BAD_TYPE = """unit RowCopy;
interface function Value: word;
implementation
type Entry = record count: word end;
     Other = record count: word end;
var one: array[1..2] of Entry;
    two: array[1..2] of Other;
function Value: word;
begin one[1] := two[1]; Exit(0) end;
end.
"""

def boundary_fixture(assignment):
    return f"""unit RowBound;
interface
function Value: word;
procedure Check;
implementation
type Entry = record count: word end;
var a: array[5..6] of Entry = ((1), (2));
    b: array[10..11] of Entry = (($1234), (9));
function Value: word;
begin Exit(a[5].count + a[6].count + b[10].count + b[11].count) end;
procedure Check;
begin {assignment} end;
end.
"""

BOUNDARIES = (
    ("rowleft.pas", "a[7] := b[11]", "ERROR $16 0000"),
    ("rowright.pas", "a[5] := b[9]", "ERROR $16 0000"),
    ("rowsame.pas", "a[5] := a[5]", "PROCEDURE COMPLETE"),
)


def install(disk, folder):
    fixtures = [("rowbad.pas", BAD_TYPE)]
    fixtures.extend((name, boundary_fixture(assignment)) for name, assignment, _ in BOUNDARIES)
    for filename, source in fixtures:
        path = folder / filename
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, filename + ",s")


def verify(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ROWCOPY.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_record_copy"], symbols["object_record_copy"] + 1)
    run(monitor, "122A")
    release(monitor, symbols)
    run(monitor, "122A")
    print("Both indices ran once in source order. The alias copy crossed the arena page.", flush=True)

    checksums = [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")]
    disk_action(monitor, symbols, 0x89, b"ROWBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02")
    assert [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")] == checksums
    run(monitor, "122A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ROWCOPY.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"ROWCOPY.RPD", "DLL LOADED")

    for filename, _, message in BOUNDARIES:
        build(monitor, symbols, filename.upper().encode("ascii"))
        run(monitor, "1240")
        run_export(monitor, symbols, b"CHECK\r", message)
        run(monitor, "1240")
    print("Each failed bound preserved both arrays, and a row self-copy succeeded.", flush=True)

    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "1240")
    build(monitor, symbols, b"DATATAB.PAS")
    run(monitor, "2A")
    build(monitor, symbols, b"ROWCOPY.PAS")
    run(monitor, "122A")
    print("Native assembly and row compilation both worked after returning the phase loans.", flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"ROWCOPY.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "122A")
    print("The original row-copy DLL ran after a source-free reload.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-row-copy-") as temporary:
        folder = Path(temporary)
        disk = folder / "standalone.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        install(disk, folder)
        standalone = symbols_for(PRODUCTS / "runtimepascal.prg")
        run_monitor(disk, None, standalone, verify, reu_kib=128)
        disk_command(disk, "-delete", "rowcopy.pas,s")
        disk_command(disk, "-delete", "rowbad.pas,s")
        run_monitor(disk, None, standalone, reload, reu_kib=128)
        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        for kib in (1024, 128):
            hosted_disk = folder / f"readyos-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", hosted_disk)
            install(hosted_disk, folder)
            run_monitor(hosted_disk, None, hosted, verify, reu_kib=kib)
            run_monitor(disk, None, hosted, reload, reu_kib=kib)
