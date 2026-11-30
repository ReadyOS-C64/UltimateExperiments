"""Exercise checked whole-record copies through private pointers in VICE."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


def mixed_fixture(assignment):
    unit_pointer = "" if assignment.startswith("p^") else "    p: ^Entry;\n"
    frame_pointer = "var p: ^Entry;\n" if not unit_pointer else ""
    return f"""unit PtrMixed;
interface function Value: word;
implementation
type Entry = record count: word end;
var item: Entry = (42);
    saved: Entry = (9);
    rows: array[5..5] of Entry = ((13));
{unit_pointer}    calls: word;
function Idx: word;
begin calls := calls + 1; Exit(5) end;
function Value: word;
{frame_pointer}begin
  p := @item; {assignment};
  Exit(item.count + saved.count + rows[5].count + calls)
end;
end.
"""


def bounds_fixture(assignment):
    return f"""unit PtrBound;
interface
function Value: word;
procedure Check;
implementation
type Entry = record count: word end;
var item: Entry = (42);
    saved: Entry = (9);
    rows: array[5..5] of Entry = ((13));
    guard: Entry = (7);
    p, q: ^Entry = nil;
function Value: word;
begin Exit(item.count + saved.count + rows[5].count + guard.count) end;
procedure Check;
begin {assignment} end;
end.
"""


def mismatch_fixture(assignment):
    return f"""unit PtrCopy;
interface function Value: word;
implementation
type Entry = record count: word end;
     Other = record count: word end;
var item: Entry;
function Value: word;
var p: ^Other;
begin {assignment}; Exit(0) end;
end.
"""


MIXED = (
    ("ptrunit", "saved := p^", "0061"),
    ("unitptr", "p^ := saved", "001F"),
    ("ptrrowto", "rows[Idx()] := p^", "005E"),
    ("ptrrowfr", "p^ := rows[Idx()]", "0024"),
)
BOUNDS = (
    ("nilout", "q := @item; p^ := q^"),
    ("nilin", "p := @item; p^ := q^"),
    ("nilunit", "saved := p^"),
    ("nilrow", "rows[5] := p^"),
    ("idxout", "p := @item; rows[6] := p^"),
    ("idxin", "p := @item; p^ := rows[4]"),
)
MISMATCHES = (("ptrbadto", "p^ := item"), ("ptrbadfr", "item := p^"))


def install(disk, folder):
    fixtures = [(name, mixed_fixture(assignment)) for name, assignment, _ in MIXED]
    fixtures.extend((name, bounds_fixture(assignment)) for name, assignment in BOUNDS)
    fixtures.extend((name, mismatch_fixture(assignment)) for name, assignment in MISMATCHES)
    for name, source in fixtures:
        path = folder / (name + ".pas")
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")


def verify(monitor, symbols):
    enter(monitor, symbols)
    workspace = symbols["local_record_tool_ram"]
    length = symbols["local_record_tool_bytes"]
    pattern = bytes((index * 83 + 31) & 255 for index in range(length))
    disk_action(monitor, symbols, 0x89, b"PTRCOPY.PAS", "SOURCE LOADED")
    monitor.write_memory(workspace, pattern)
    monitor.keyboard(b"\x85")
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(workspace, length) == pattern
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_record_copy"], symbols["object_record_copy"] + 1)
    run(monitor, "1229")
    release(monitor, symbols)
    run(monitor, "0001")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRCOPY.RPD", "DLL SAVED")
    print("Frame and unit pointers copied an aliased record across the arena boundary.", flush=True)

    checksum_fields = ("module_sum", "module_sum_hi")
    checksums = [monitor.memory(symbols[key], 8) for key in checksum_fields]
    for name, _ in MISMATCHES:
        disk_action(monitor, symbols, 0x89, name.upper().encode() + b".PAS", "SOURCE LOADED")
        monitor.write_memory(workspace, pattern)
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], b"\x02")
        offset = int.from_bytes(monitor.memory(symbols["error_at"], 2), "little")
        monitor.wait_for(f"ERROR $02 {offset:04X}", last_line=True)
        assert monitor.memory(workspace, length) == pattern
        assert [monitor.memory(symbols[key], 8) for key in checksum_fields] == checksums
        run(monitor, "0001")
    print("Distinct same-sized pointees failed compilation and left the published DLL live.", flush=True)

    for name, _, value in MIXED:
        build(monitor, symbols, name.upper().encode() + b".PAS")
        run(monitor, value)
    print("Both mixed directions worked with units and rows. Each row index ran once.", flush=True)

    for name, _ in BOUNDS:
        build(monitor, symbols, name.upper().encode() + b".PAS")
        run(monitor, "0047")
        run_export(monitor, symbols, b"CHECK\r", "ERROR $16 0000")
        run(monitor, "0047")
    print("Nil and invalid indices preserved all record bytes and the adjacent sentinel.", flush=True)

    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"PTRCOPY.PAS")
        run(monitor, "1229")


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"PTRCOPY.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "1229")
    print("A fresh session restored the saved DLL without Pascal source.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-pointer-record-copy-") as temporary:
        folder = Path(temporary)
        for mode, filename, kib in (
            ("standalone", "runtimepascal.prg", 128),
            ("backed", "runtimepascal-readyos.prg", 1024),
            ("bankless", "runtimepascal-readyos.prg", 128),
        ):
            disk = folder / (mode + ".d81")
            copyfile(PRODUCTS / "runtimepascal.d81", disk)
            install(disk, folder)
            print(f"Testing {mode} with {kib} KiB REU", flush=True)
            symbols = symbols_for(PRODUCTS / filename)
            run_monitor(disk, None, symbols, verify, reu_kib=kib)
            disk_command(disk, "-delete", "ptrcopy.pas,s")
            run_monitor(disk, None, symbols, reload, reu_kib=kib)
