"""Verify grouped string operands, DLL borrowing, and compiler backing."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


FLAG_ROUTINE = """unit FlagAbi;
interface function Pick(Flag: boolean): word;
implementation
function Pick(Flag: boolean): word;
begin if Flag then Exit(42); Exit(0) end;
end.
"""

PREPARED_CALL = """assembly unit PrepLen;
interface function Value: word;
implementation
function Value: word;
    lda #$ff
    .prepbool
    .callprep FlagAbi.Pick
    .return
.endroutine
function Unused: word;
    lda #0
    ldx #0
    .return
.endroutine
end.
"""

LOCAL_BYTES = """unit ByteLoc;
interface function Value: word;
implementation
var Letters: array[2..3] of byte = (65, 66);
    Count: byte;
function LocalB(Amount: byte): byte;
begin
    if Length(Amount) <> 1 then Exit(0);
    Count := Count + Amount;
    Exit(90)
end;
function Value: word;
begin
    Count := 0;
    if Length(Letters[2] + LocalB(1) + Count) <> 3 then Exit(0);
    if Count <> 1 then Exit($FFFF);
    Exit($0103)
end;
end.
"""

QUALIFIED_COMPARISON = """unit AliasCmp;
interface function Value: word;
implementation
var ByteSeq: string[8] = 'ABC';
function Value: word;
begin
    ByteSeq.Reset;
    if ByteSeq.Step(1) <> 65 then Exit(1);
    if 65 <> ByteSeq.Step(2) then Exit(2);
    if ByteSeq <> 'ABC' then Exit(3);
    Exit(42)
end;
end.
"""


def install_cases(disk, work):
    template = (
        "unit GroupLen;\rinterface function Value: word;\rimplementation\r"
        "var Title: string[255] = '{}';\rfunction Value: word;\r"
        "begin Exit(Length({})) end;\rend.\r"
    )
    cases = {
        "wide": ("A" * 255, "Title + Title"),
        "minus": ("A", "Title - 'A'"),
        "times": ("A", "Title * 'A'"),
        "unary": ("A", "+Title"),
        "number": ("A", "Title + 256"),
        "trailing": ("A", "Title +"),
        "depth": ("A", "(" * 8 + "Title" + ")" * 8),
    }
    for name, operands in cases.items():
        file = work / f"{name}.pas"
        file.write_text(template.format(*operands), encoding="ascii")
        disk_command(disk, "-write", file, f"gl{name}.pas,s")
    for name, source in (("glflag", FLAG_ROUTINE), ("glprep", PREPARED_CALL), ("bllocal", LOCAL_BYTES),
                         ("aliascmp", QUALIFIED_COMPARISON),
                         ("glbadabi", PREPARED_CALL.replace(".prepbool", ".prepbyte"))):
        file = work / f"{name}.pas"
        file.write_text(source.replace("\n", "\r"), encoding="ascii")
        disk_command(disk, "-write", file, f"{name}.pas,s")
    byte_template = (
        "unit {};\rinterface function Value: word;\rimplementation\r"
        "var Title: string[8] = 'ABC'; Width: word; Flag: boolean;\r"
        "function Value: word;\rbegin Exit(Length({})) end;\rend.\r"
    )
    for name, unit, operand in (("blword", "ByteLen", "Title + Width"),
                                ("blbool", "ByteLen", "Title + Flag"),
                                ("blbound", "ByteOob", "Title + Title[9]")):
        path = work / f"{name}.pas"
        path.write_text(byte_template.format(unit, operand), encoding="ascii")
        disk_command(disk, "-write", path, f"{name}.pas,s")


def select(monitor, symbols, slot, name):
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.wait_for("UNIT " + name, last_line=True)


def verify(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"GROUPLEN.PAS")
    run(monitor, "0603")
    build(monitor, symbols, b"GLWIDE.PAS")
    run(monitor, "01FE")
    for name, status in ((b"MINUS", 2), (b"TIMES", 2), (b"UNARY", 2), (b"NUMBER", 3),
                         (b"TRAILING", 2), (b"DEPTH", 3)):
        disk_action(monitor, symbols, 0x89, b"GL" + name + b".PAS", "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([status]))
        run(monitor, "01FE")
    print("Grouped and 510-byte lengths, syntax, depth, and live rollback passed.", flush=True)

    build(monitor, symbols, b"STRCOUNT.PAS")
    build(monitor, symbols, b"COUNTUSE.PAS")
    run(monitor, "0007")
    release(monitor, symbols)
    run(monitor, "0007")
    build(monitor, symbols, b"STRCNT2.PAS")
    select(monitor, symbols, 2, "COUNTUSE")
    run(monitor, "0008")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "0008")
        build(monitor, symbols, b"COUNTUSE.PAS")
        run(monitor, "0008")
    save = symbols["key_save_dll"]
    disk_action(monitor, symbols, save, b"COUNTUSE.RPD", "DLL SAVED")
    select(monitor, symbols, 0, "GROUPLEN")
    select(monitor, symbols, 1, "STRCOUNT")
    disk_action(monitor, symbols, save, b"STRCOUNT.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"STRCOUNT.RPD", "DLL LOADED")
    print("Borrowed strings, replacement, and rebuild after ReadyOS resume passed.", flush=True)
    build(monitor, symbols, b"BYTESEQ.PAS")
    build(monitor, symbols, b"ALIASCMP.PAS")
    run(monitor, "002A")
    print("Qualified byte calls and a same-named owned string chose their comparison types.",
          flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"COUNTUSE.RPD", "DLL LOADED")
    run(monitor, "0008")
    print("Fresh session loaded the compiled string dependency chain.", flush=True)
    build(monitor, symbols, b"GLFLAG.PAS")
    build(monitor, symbols, b"GLPREP.PAS")
    run(monitor, "002A")
    disk_action(monitor, symbols, 0x89, b"GLBADABI.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], b"\x02")
    run(monitor, "002A")
    print("Invalid prepared assembly argument returned a diagnostic and kept the DLL live.",
          flush=True)

    build(monitor, symbols, b"BYTESEQ.PAS")
    build(monitor, symbols, b"BYTELEN.PAS")
    run(monitor, "0602")
    run(monitor, "0602")
    for name in (b"BLWORD.PAS", b"BLBOOL.PAS"):
        disk_action(monitor, symbols, 0x89, name, "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], b"\x02")
        run(monitor, "0602")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"BYTELEN.PAS")
        run(monitor, "0602")
    build(monitor, symbols, b"BLLOCAL.PAS")
    run(monitor, "0103")
    build(monitor, symbols, b"BLBOUND.PAS")
    monitor.keyboard(b"\x86")
    monitor.wait_state(symbols["last_error"], bytes([symbols["err_array_range"]]))
    print("Byte operands ran once in source order. Word and Boolean operands were rejected,"
          " and a discarded out-of-bounds character raised a runtime error.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-string-expression-") as temporary:
        work = Path(temporary)
        for program, kib in (("runtimepascal", 128), ("runtimepascal-readyos", 1024),
                             ("runtimepascal-readyos", 128)):
            print(program, kib, "KiB REU", flush=True)
            disk = work / f"{program}-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", disk)
            install_cases(disk, work)
            symbols = symbols_for(PRODUCTS / (program + ".prg"))
            run_monitor(disk, None, symbols, verify, reu_kib=kib)
            for name in ("strcount", "strcnt2", "countuse"):
                disk_command(disk, "-delete", f"{name}.pas,s")
            run_monitor(disk, None, symbols, reload, reu_kib=kib)
