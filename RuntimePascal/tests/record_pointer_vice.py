"""Compile private record pointer sources and run their DLLs on both hosts."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import COMPARISON_FILE, PRODUCTS
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for
from string_comparison_vice import verify_resumed_assembly


ROW = (ROOT / "examples/recrowp.pas").read_text()
SOURCES = {
    "rowbound": ROW.replace("unit RecRow;", "unit RowBound;").replace("position := 6", "position := 7"),
    "recnest": """unit RecNest;
interface function Value: word;
implementation
type Entry = record count: word end;
     Other = record tag: byte end;
var rows: array[0..1] of Entry = (($1010), ($2222));
    selected: ^Entry;
    shadow: Other;
    marker: ^Other;
function Pos(Flag: boolean): word;
begin if Flag then Exit(1); Exit(0) end;
function Value: word;
begin
    selected := @rows[1];
    marker := @shadow;
    if selected <> @rows[Pos(marker <> nil)] then Exit(0);
    Exit(selected^.count)
end;
end.
""",
    "recnil": """unit RecNil;
interface function Value: word; function Store: word; function Check: word;
implementation
type Entry = record tag: byte; count: word end;
var home: ^Entry = nil;
    item: Entry = (2, $1234);
function Value: word;
begin Exit(home^.count) end;
function Store: word;
begin home^.count := 9; Exit(1) end;
function Check: word;
begin Exit(item.count) end;
end.
""",
    "rectype": """unit RecType;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
     Other = record tag: byte; count: word end;
var home: ^Entry;
    row: Other;
function Value: word;
begin home := @row; Exit(0) end;
end.
""",
    "recsink": """unit RecSink;
interface procedure Bump(var Count: word);
implementation
procedure Bump(var Count: word);
begin Count := Count + 1 end;
end.
""",
    "recasm": """assembly unit RecSink;
interface procedure Bump(var Count: word);
implementation
procedure Bump(var Count: word);
    .loadref Count
    clc
    adc #1
    bcc save
    inx
save: .storeref Count
    .return
.endroutine
end.
""",
    "recvar": """unit RecVar;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
var row: Entry = (1, 41);
    home: ^Entry;
function Value: word;
begin home := @row; RecSink.Bump(home^.count); Exit(row.count) end;
end.
""",
    "recfvar": """unit RecFVar;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
var rows: array[0..1] of Entry = ((1, 10), (2, 41));
function Value: word;
var selected: ^Entry; position: word;
begin
    position := 1;
    selected := @rows[position];
    position := 0;
    RecSink.Bump(selected^.count);
    Exit(selected^.count)
end;
end.
""",
    "recfreus": """unit RecFReus;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
     Mark = record spare: word; tag: byte end;
var row: Entry = (1, 41);
    marker: Mark = (0, 7);
function Count: word;
var p: ^Entry;
begin p := @row; Exit(p^.count) end;
function Value: word;
var p: ^Mark; raw: ^word;
begin
    p := @marker;
    if p^.tag <> 7 then Exit(0);
    raw := @row.count;
    raw^ := Count() + 1;
    Exit(raw^)
end;
end.
""",
    "recfnil": """unit RecFNil;
interface function Value: word; function Store: word;
implementation
type Entry = record tag: byte; count: word end;
function Value: word;
var p: ^Entry;
begin Exit(p^.count) end;
function Store: word;
var p: ^Entry = nil;
begin p^.count := 42; Exit(1) end;
end.
""",
    "recfbad": """unit RecFBad;
interface function Value: word;
implementation
type Entry = record count: word end;
     Other = record count: word end;
function Value: word;
var p: ^Entry; q: ^Other;
begin p := q; Exit(0) end;
end.
""",
    "recfaddr": """unit RecFAddr;
interface function Value: word;
implementation
type Entry = record count: word end;
function Value: word;
var p, q: ^Entry;
begin p := @q; Exit(0) end;
end.
""",
    "fallbool": """unit FallBool;
interface function Value: word;
implementation
const Enabled: boolean = true; Alias = Enabled;
function Value: word;
begin if Alias then Exit(42); Exit(0) end;
end.
""",
    "recbig": """unit RecBig;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
var row: Entry; home: ^Entry;
function Value: word;
begin
    home := @row;
""" + "    home^.count := 1;\n" * 20 + """
    Exit(home^.count)
end;
end.
""",
}


def install(disk, folder):
    for name, source in SOURCES.items():
        path = folder / (name + ".pas")
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")


def save(monitor, symbols, name):
    disk_action(monitor, symbols, symbols["key_save_dll"], name + b".RPD", "DLL SAVED")


def verify(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RECPTR.PAS")
    run(monitor, "1235")
    release(monitor, symbols)
    run(monitor, "1236")
    save(monitor, symbols, b"RECPTR")
    print("Aliased record pointers read and wrote a word across the arena page boundary.", flush=True)

    build(monitor, symbols, b"RECROWP.PAS")
    run(monitor, "2222")
    save(monitor, symbols, b"RECROW")
    build(monitor, symbols, b"RECNEST.PAS")
    run(monitor, "2222")
    print("Indexed record pointers kept the selected row and type across nested evaluation.", flush=True)

    build(monitor, symbols, b"RECSINK.PAS")
    save(monitor, symbols, b"RECSINK")
    build(monitor, symbols, b"RECVAR.PAS")
    run(monitor, "002A")
    save(monitor, symbols, b"RECVAR")
    build(monitor, symbols, b"RECASM.PAS")
    monitor.keyboard(b"\x8c")
    monitor.wait_for("UNIT RECVAR", last_line=True)
    run(monitor, "002B")
    print("A projected field supplied a checked word var argument before and after native DLL replacement.",
          flush=True)

    build(monitor, symbols, b"ROWBOUND.PAS")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $16 0000", last_line=True)
    build(monitor, symbols, b"RECNIL.PAS")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $17 0000", last_line=True)
    run_export(monitor, symbols, b"STORE\r", "ERROR $17 0000")
    run_export(monitor, symbols, b"CHECK\r", "RESULT $1234")
    count = monitor.memory(symbols["module_count"])
    disk_action(monitor, symbols, 0x89, b"RECTYPE.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], b"\x02")
    assert monitor.memory(symbols["module_count"]) == count
    print("Nil reads, nil writes, bounds, and mismatched record identities were checked.", flush=True)

    if "record_tool_bank" in symbols:
        address = symbols["record_pointer_tool_ram"]
        length = symbols["record_pointer_tool_size"]
        buffer = monitor.memory(address, length)
        hook = symbols["record_shape_hook"]
        instruction = monitor.memory(hook, 3)
        disk_action(monitor, symbols, 0x89, b"RECBIG.PAS", "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_for("ERROR $03", last_line=False)
        assert monitor.memory(symbols["active_overlay"]) == bytes((symbols["phase_emit"],))
        assert monitor.memory(symbols["module_count"]) == count
        assert monitor.memory(address, length) == buffer
        assert monitor.memory(hook, 3) == instruction
        build(monitor, symbols, b"RECROWP.PAS")
        run(monitor, "2222")
        print("Emit overflow restored the borrowed buffer and Parse hook before the next build.", flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    for name, value in ((b"RECPTR", "1235"), (b"RECROW", "2222"), (b"RECVAR", "002A")):
        disk_action(monitor, symbols, symbols["key_load_library"], name + b".RPD", "DLL LOADED")
        release(monitor, symbols)
        run(monitor, value)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "002B")
    print("The source-free DLLs and their dependency ran from disk and after release.", flush=True)


def verify_frame(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RECSINK.PAS")
    save(monitor, symbols, b"RECSINK")
    build(monitor, symbols, b"RECFVAR.PAS")
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002B")
    save(monitor, symbols, b"RECFVAR")
    build(monitor, symbols, b"RECASM.PAS")
    monitor.keyboard(b"\x8c")
    monitor.wait_for("UNIT RECFVAR", last_line=True)
    run(monitor, "002C")

    build(monitor, symbols, b"RECFRAME.PAS")
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")
    build(monitor, symbols, b"RECFREUS.PAS")
    run(monitor, "002A")

    build(monitor, symbols, b"RECFNIL.PAS")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $17 0000", last_line=True)
    run_export(monitor, symbols, b"STORE\r", "ERROR $17 0000")
    generation = [monitor.memory(symbols[name], 8) for name in ("module_sum", "module_sum_hi")]
    for filename in (b"RECFBAD.PAS", b"RECFADDR.PAS"):
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], b"\x02")
        assert [monitor.memory(symbols[name], 8) for name in ("module_sum", "module_sum_hi")] == generation
    build(monitor, symbols, b"RECFRAME.PAS")
    run(monitor, "002A")
    print("Local record handles survived frame reuse and DLL replacement. Nil and escape checks passed.",
          flush=True)


def reload_frame(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"RECFVAR.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "002A")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "002B")
    else:
        monitor.keyboard(b"\x88")
        monitor.wait_for("READY.", last_line=True)
        monitor.keyboard(b"RUN\r")
        monitor.wait_state(symbols["module_count"], b"\0")
        monitor.wait_for("CTRL-L LOAD LIBRARY")
        disk_action(monitor, symbols, symbols["key_load_library"], b"RECFVAR.RPD", "DLL LOADED")
        run(monitor, "002A")
    print("The saved DLL and its dependency ran in a fresh session without their source.", flush=True)


def verify_fallback(monitor, symbols):
    enter(monitor, symbols)
    record_bank = symbols["record_tool_bank"]
    assert monitor.memory(record_bank) == b"\0"
    bankless = monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
    for name in (b"LENLIT.PAS", b"BYTESEQ.PAS", b"CATCMP.PAS"):
        build(monitor, symbols, name)
    run(monitor, "002A")

    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    assert monitor.memory(record_bank) == b"\0"
    if bankless:
        assert monitor.memory(symbols["comparison_bank"]) == b"\0"
    run(monitor, "002A")

    for name, value in ((b"PTRROW.PAS", "1335"), (b"PTRFIELD.PAS", "0100"),
                        (b"FALLBOOL.PAS", "002A")):
        build(monitor, symbols, name)
        run(monitor, value)
    verify_resumed_assembly(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == bytes((symbols["max_modules"],))
    directory = [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")]
    disk_action(monitor, symbols, 0x89, b"RECPTR.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02")
    assert [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")] == directory
    disk_action(monitor, symbols, 0x89, b"RECFRAME.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02")
    assert [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")] == directory
    run(monitor, "002A")
    print("Classic Pascal and native macros built after ReadyOS resume without the compiler companion.",
          flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-record-pointer-") as temporary:
        folder = Path(temporary)
        disk = folder / "runtimepascal.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        install(disk, folder)
        standalone = symbols_for(PRODUCTS / "runtimepascal.prg")
        frame_disk = folder / "frame.d81"
        copyfile(disk, frame_disk)
        run_monitor(frame_disk, None, standalone, verify_frame, reu_kib=128)
        for name in ("recfvar", "recsink", "recframe"):
            disk_command(frame_disk, "-delete", name + ".pas,s")
        run_monitor(frame_disk, None, standalone, reload_frame, reu_kib=128)
        run_monitor(disk, None, standalone, verify, reu_kib=128)
        for name in ("recptr", "recrowp", "recsink", "recvar"):
            disk_command(disk, "-delete", name + ".pas,s")
        run_monitor(disk, None, standalone, reload, reu_kib=128)
        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        for kib in (1024, 128):
            print(f"ReadyOS source-free compatibility with {kib} KiB REU", flush=True)
            run_monitor(disk, None, hosted, reload, reu_kib=kib)
            hosted_disk = folder / f"readyos-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", hosted_disk)
            install(hosted_disk, folder)
            hosted_frame_disk = folder / f"readyos-frame-{kib}.d81"
            copyfile(hosted_disk, hosted_frame_disk)
            print(f"ReadyOS source compilation with {kib} KiB REU", flush=True)
            run_monitor(hosted_frame_disk, None, hosted, verify_frame, reu_kib=kib)
            run_monitor(frame_disk, None, hosted, reload_frame, reu_kib=kib)
            run_monitor(hosted_disk, None, hosted, verify, reu_kib=kib)

        fallback = folder / "fallback.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", fallback)
        install(fallback, folder)
        disk_command(fallback, "-delete", COMPARISON_FILE)
        for kib in (1024, 128):
            print(f"ReadyOS compiler fallback with {kib} KiB REU", flush=True)
            run_monitor(fallback, None, hosted, verify_fallback, reu_kib=kib)
