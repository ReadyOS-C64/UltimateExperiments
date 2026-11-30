"""Verify whole-record copies between unit variables and checked array rows."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


def mismatch_fixture(assignment):
    return f"""unit MixCopy;
interface function Value: word;
implementation
type Entry = record count: word end;
     Other = record count: word end;
var item: Entry;
    rows: array[5..6] of Other;
function Value: word;
begin {assignment}; Exit(0) end;
end.
"""


def bounds_fixture(assignment):
    return f"""unit MixBound;
interface
function Value: word;
procedure Check;
implementation
type Entry = record count: word end;
var rows: array[5..6] of Entry = ((1), (2));
    guard: Entry = (7);
    item: Entry = ($1234);
function Value: word;
begin Exit(rows[5].count + rows[6].count + guard.count + item.count) end;
procedure Check;
begin {assignment} end;
end.
"""


LATE_TYPE = """unit LateCopy;
interface function Value: word;
implementation
type Other = record
       a,b,c,d,e,f,g,h,i,j,k,l,m,n,o: byte
     end;
     Entry = record count: word end;
var item: Entry = (41);
    rows: array[5..5] of Entry;
function Value: word;
begin rows[5] := item; item := rows[5]; Exit(item.count + 1) end;
end.
"""


def install(disk, folder):
    fixtures = (
        ("mixbadto.pas", mismatch_fixture("rows[5] := item")),
        ("mixbadfr.pas", mismatch_fixture("item := rows[5]")),
        ("mixbound.pas", bounds_fixture("rows[7] := item")),
        ("mixinput.pas", bounds_fixture("item := rows[4]")),
        ("latecopy.pas", LATE_TYPE),
    )
    for filename, source in fixtures:
        path = folder / filename
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, filename + ",s")


def verify(monitor, symbols):
    enter(monitor, symbols)
    workspace = symbols["local_record_tool_ram"]
    length = symbols["local_record_tool_bytes"]
    pattern = bytes((index * 83 + 31) & 255 for index in range(length))
    disk_action(monitor, symbols, 0x89, b"MIXCOPY.PAS", "SOURCE LOADED")
    monitor.write_memory(workspace, pattern)
    monitor.keyboard(b"\x85")
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(symbols["last_error"]) == b"\0"
    assert monitor.memory(workspace, length) == pattern
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_record_copy"], symbols["object_record_copy"] + 1)
    run(monitor, "122B")
    release(monitor, symbols)
    run(monitor, "122B")
    print("The two mixed copies crossed the arena boundary and each dynamic index ran once.", flush=True)

    checksums = [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")]
    for filename in (b"MIXBADTO.PAS", b"MIXBADFR.PAS"):
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
        monitor.write_memory(workspace, pattern)
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], b"\x02")
        offset = int.from_bytes(monitor.memory(symbols["error_at"], 2), "little")
        monitor.wait_for(f"ERROR $02 {offset:04X}", last_line=True)
        assert monitor.memory(workspace, length) == pattern
        assert [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")] == checksums
        run(monitor, "122B")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"MIXCOPY.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"MIXCOPY.RPD", "DLL LOADED")

    for filename in (b"MIXBOUND.PAS", b"MIXINPUT.PAS"):
        build(monitor, symbols, filename)
        run(monitor, "123E")
        run_export(monitor, symbols, b"CHECK\r", "ERROR $16 0000")
        run(monitor, "123E")
    print("Both invalid indices preserved the rows, the unit record, and their adjacent sentinel.", flush=True)

    build(monitor, symbols, b"LATECOPY.PAS")
    run(monitor, "002A")
    print("Both copy directions accepted a nominal field-table start above $7f.", flush=True)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"MIXCOPY.PAS")
        run(monitor, "122B")


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"MIXCOPY.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "122B")
    print("The standalone DLL ran after a source-free reload.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-mixed-record-") as temporary:
        folder = Path(temporary)
        disk = folder / "standalone.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        install(disk, folder)
        standalone = symbols_for(PRODUCTS / "runtimepascal.prg")
        run_monitor(disk, None, standalone, verify, reu_kib=128)
        disk_command(disk, "-delete", "mixcopy.pas,s")
        run_monitor(disk, None, standalone, reload, reu_kib=128)
        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        for kib in (1024, 128):
            hosted_disk = folder / f"readyos-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", hosted_disk)
            install(hosted_disk, folder)
            run_monitor(hosted_disk, None, hosted, verify, reu_kib=kib)
            run_monitor(disk, None, hosted, reload, reu_kib=kib)
