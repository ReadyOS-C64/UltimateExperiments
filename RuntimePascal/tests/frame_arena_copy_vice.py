"""Test whole-record transfers between frame slots and packed arena bytes."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


MIXED = (
    ("frmget", "tmp := item", "tmp.count", "1229"),
    ("frmput", "item := tmp", "item.count", "002A"),
    ("frmrowin", "tmp := rows[Idx()]", "tmp.count + calls", "2346"),
    ("frmrowou", "rows[Idx()] := tmp", "rows[5].count + calls", "002B"),
    ("frmptrin", "p := @rows[5]; tmp := p^", "tmp.count", "2345"),
    ("frmptrou", "home := @rows[5]; home^ := tmp", "rows[5].count", "002A"),
)
BOUNDS = (
    ("frmbdti", "tmp := rows[4]"),
    ("frmbdto", "rows[6] := tmp"),
    ("frmnili", "tmp := p^"),
    ("frmnilo", "p^ := tmp"),
)
MISMATCHES = (("frmbadi", "tmp := item"), ("frmbado", "item := tmp"))
NARROW = """unit FrmSmall;
interface function Value: word;
implementation
type Entry = record count: word end;
var item: Entry = (42);
function Value: word;
var tmp: Entry;
begin tmp := item; Exit(tmp.count) end;
end.
"""


def mixed_fixture(assignment, result):
    return f"""unit FrmMix;
interface function Value: word;
implementation
type Row = record tag: byte; count: word end;
     Alias = Row;
var item: Row = (7, $1229);
    pad: array[0..250] of byte;
    rows: array[5..5] of Row = ((9, $2345));
    calls: word;
    home: ^Row;
function Idx: word;
begin calls := calls + 1; Exit(5) end;
function Value: word;
var tmp: Alias = (2,42);
    p: ^Alias;
begin {assignment}; Exit({result}) end;
end.
"""


def bounds_fixture(assignment):
    return f"""unit FrmBound;
interface
function Value: word;
procedure Check;
implementation
type Entry = record count: word end;
var rows: array[5..5] of Entry = ((42));
    guard: Entry = (9);
    observed: word;
function Value: word;
begin Exit(rows[5].count + guard.count + observed) end;
procedure Check;
var tmp: Entry = (17);
    p: ^Entry = nil;
begin {assignment}; observed := tmp.count end;
end.
"""


def mismatch_fixture(assignment):
    return f"""unit FrmCopy;
interface function Value: word;
implementation
type Entry = record count: word end;
     Other = record count: word end;
var item: Entry;
function Value: word;
var tmp: Other;
begin {assignment}; Exit(0) end;
end.
"""


def eight_slot_fixture(frame_source):
    initialization = "(1,2,3,4,5,6,7,8)"
    frame = "tmp: Entry = " + initialization if frame_source else "tmp: Entry"
    arena = "item: Entry" if frame_source else "item: Entry = " + initialization
    source, destination = ("tmp", "item") if frame_source else ("item", "tmp")
    return f"""unit FrmEight;
interface function Value: word;
implementation
type Entry = record a,b: byte; c,d: word; e: byte; f: word; g: byte; h: word end;
var {arena};
function Value: word;
var {frame};
begin
  {destination} := {source};
  if {destination}.a <> 1 then Exit(0);
  if {destination}.g <> 7 then Exit(0);
  Exit({destination}.c + {destination}.h)
end;
end.
"""


def install(disk, folder):
    fixtures = [(name, mixed_fixture(assignment, result)) for name, assignment, result, _ in MIXED]
    fixtures.extend((name, bounds_fixture(assignment)) for name, assignment in BOUNDS)
    fixtures.extend((name, mismatch_fixture(assignment)) for name, assignment in MISMATCHES)
    fixtures.extend((("frmeight", eight_slot_fixture(True)), ("frmeigin", eight_slot_fixture(False))))
    fixtures.append(("frmsmall", NARROW))
    for name, source in fixtures:
        path = folder / (name + ".pas")
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")


def verify(monitor, symbols):
    enter(monitor, symbols)
    workspace = symbols["local_record_tool_ram"]
    length = symbols["local_record_tool_bytes"]
    pattern = bytes((index * 83 + 31) & 255 for index in range(length))
    disk_action(monitor, symbols, 0x89, b"FRMCOPY.PAS", "SOURCE LOADED")
    monitor.write_memory(workspace, pattern)
    monitor.keyboard(b"\x85")
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(workspace, length) == pattern
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_frame_record_copy"], symbols["object_frame_record_copy"] + 1)
    run(monitor, "122A")
    release(monitor, symbols)
    run(monitor, "122A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"FRMCOPY.RPD", "DLL SAVED")
    print("The second frame slot copied into a packed row with a page-crossing word.", flush=True)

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
        run(monitor, "122A")
    print("Same-width distinct record types were rejected with the published generation intact.", flush=True)

    for name, _, _, value in MIXED:
        build(monitor, symbols, name.upper().encode() + b".PAS")
        run(monitor, value)
    for name in (b"FRMEIGHT.PAS", b"FRMEIGIN.PAS"):
        build(monitor, symbols, name)
        run(monitor, "000B")
    build(monitor, symbols, b"FRMSMALL.PAS")
    assert monitor.memory(symbols["magic"] + 2)[0] == symbols["object_frame_record_copy"]
    run(monitor, "002A")
    print("Frame records copied both ways with unit records, rows, and record pointers.", flush=True)
    print("The compact version ran, indices ran once, and the bitmap handled all eight slots.", flush=True)

    for name, _ in BOUNDS:
        build(monitor, symbols, name.upper().encode() + b".PAS")
        run(monitor, "0033")
        run_export(monitor, symbols, b"CHECK\r", "ERROR $16 0000")
        run(monitor, "0044")
    print("Nil and invalid indices preserved both arena state and the frame record.", flush=True)

    build(monitor, symbols, b"PTRCOPY.PAS")
    run(monitor, "1229")
    release(monitor, symbols)
    run(monitor, "0001")
    print("The earlier packed-to-packed record copy still ran after release.", flush=True)

    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"FRMCOPY.PAS")
        run(monitor, "122A")


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"FRMCOPY.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "122A")
    print("A fresh session restored the saved DLL without Pascal source.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-frame-arena-copy-") as temporary:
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
            disk_command(disk, "-delete", "frmcopy.pas,s")
            run_monitor(disk, None, symbols, reload, reu_kib=kib)
