"""Build one mixed Assembly and wide Pascal project on each desktop host."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from appimage_export_vice import BASIC, assemble, run_vice
from appimage_pascal_vice import BOOT
from applib_vice import DEFAULT_DISK, FAST_DRIVE, basic_run, package
from desktop_project_vice import project, write_seq
from desktop_vice import ROOT, boot, menu
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for
from wide_pascal_vice import fixture


FRONT = """.module Front
.export Main
.export Resume
.export Suspend
.export Helper
Main:
    jsr BigPas.Main
    sta Saved
    stx Saved+1
    jsr Tag.Code
    clc
    adc Saved
    ldx Saved+1
    rts
Resume:
    jmp BigPas.Resume
Suspend:
    jmp BigPas.Suspend
Helper:
    lda #1
    rts
Saved:
    .word 0
"""

TAG = """unit Tag;
interface function Code: byte;
implementation
function Plus(a: word; b: byte): word; external Math.Plus;
function Raw: byte; external Front.Helper;
function Code: byte;
var Sum: word;
begin
    Sum := Plus($ff, 2);
    if Sum <> $0101 then Exit(0);
    Sum := Sum mod 5;
    if Sum <> 2 then Exit(0);
    Sum := Sum - 2;
    Sum := $1234 div Sum;
    if Sum <> 0 then Exit(0);
    Code := Raw()
end;
end.
"""

MATH = """unit Math;
interface function Plus(a: word; b: byte): word;
implementation
function Plus(a: word; b: byte): word;
var Scaled: word;
begin
    if b <> 2 then Exit(0);
    Scaled := a * 5;
    Plus := Scaled div 5 + 2
end;
end.
"""

BAD_ENTRY = """unit BadEntry;
interface function Main(a: word): word;
implementation
function Main(a: word): word;
begin Main := a end;
end.
"""


def build_project(products, folder, hosted):
    disk = folder / ("readyos-build.d81" if hosted else "basic-build.d81")
    copyfile(products / "runtimepascal.d81", disk)
    mixed = b"front.asm\rbigpas.pas\rtag.pas\rmath.pas\r"
    write_seq(disk, folder, "mixed.rpa", mixed)
    write_seq(disk, folder, "badabi.rpa", mixed.replace(b"math.pas", b"badmath.pas"))
    write_seq(disk, folder, "front.asm", FRONT.replace("\n", "\r").encode())
    write_seq(disk, folder, "bigpas.pas", fixture())
    write_seq(disk, folder, "tag.pas", TAG.replace("\n", "\r").encode())
    write_seq(disk, folder, "math.pas", MATH.replace("\n", "\r").encode())
    write_seq(disk, folder, "badmath.pas", MATH.replace("b: byte", "b: word").replace("\n", "\r").encode())
    write_seq(disk, folder, "badpas.rpa", b"bad.pas\r")
    write_seq(disk, folder, "bad.pas", b"unit Bad;\rthis should fail\r")
    write_seq(disk, folder, "badentry.rpa", b"badentry.pas\r")
    write_seq(disk, folder, "badentry.pas", BAD_ENTRY.replace("\n", "\r").encode())

    stem = "runtimepascal-readyos" if hosted else "runtimepascal"
    symbols = symbols_for(products / (stem + ".prg"))
    command, title = (b"H", "SAVE READYOS PRG") if hosted else (b"J", "SAVE BASIC PRG")

    def build_and_recover(monitor, symbols):
        boot(monitor, symbols)
        disk_action(monitor, symbols, 0x89, b"A.PAS", "SOURCE LOADED")
        length = monitor.memory(symbols["edit_length"], 2)
        cursor = monitor.memory(symbols["edit_cursor"], 2)
        content = monitor.memory(symbols["source"], int.from_bytes(length, "little") + 1)
        mapping = monitor.memory(1)
        loader = monitor.memory(symbols["overlay_load"], 3)

        project(monitor, command, b"BADPAS.RPA", title, b"MIXED.PRG")
        monitor.wait_for("PASCAL ERROR IN BAD.PAS", last_line=True)
        project(monitor, command, b"BADABI.RPA", title, b"MIXED.PRG")
        monitor.wait_for("PROJECT CALL SIGNATURE MISMATCH", last_line=True)
        project(monitor, command, b"BADENTRY.RPA", title, b"MIXED.PRG")
        monitor.wait_for("PROJECT CALL SIGNATURE MISMATCH", last_line=True)
        project(monitor, command, b"MIXED.RPA", title, b"MIXED.PRG")
        monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True)
        assert monitor.memory(symbols["source"], len(content)) == content
        assert monitor.memory(symbols["edit_cursor"], 2) == cursor
        assert monitor.memory(symbols["edit_length"], 2) == length
        assert monitor.memory(1) == mapping
        assert monitor.memory(symbols["overlay_load"], 3) == loader

        menu(monitor, b"B", b"B")
        monitor.wait_for("UNIT A", last_line=True)
        monitor.keyboard(b"\x86")
        monitor.wait_for("RESULT $0A", last_line=True)

    run_monitor(disk, None, symbols, build_and_recover, reu_kib=512, vice_args=FAST_DRIVE)
    output = folder / ("mixed-readyos.prg" if hosted else "mixed-basic.prg")
    disk_command(disk, "-read", "mixed.prg,p", output)
    return output


def verify(products, folder, readyos_base):
    basic = build_project(products, folder, False)
    hosted = build_project(products, folder, True)
    image = hosted.read_bytes()
    basic_image = basic.read_bytes()
    assert basic_image.startswith(BASIC)
    assert image[:2] == bytes.fromhex("00 10")
    assert len(image) > 6400
    start = 0x1000 - 0x0801 + 2
    assert basic_image[start+256:] == image[258:]

    boot_prg = assemble(folder, "boot", BOOT)
    done = symbols_for(boot_prg)["done"]
    result = folder / "main-result"
    error = folder / "math-error"
    symbols = symbols_for(products / "rpprjh")
    error_addr = symbols["rp_wide_runtime_error"]
    run_vice(folder, [f'load "{basic}" 0', f'load "{boot_prg}" 0', f'break {done:04x}',
                      'g 0200', f'bsave "{result}" 0 02a7 02a8',
                      f'bsave "{error}" 0 {error_addr:04x} {error_addr:04x}'], "+reu")
    assert result.read_bytes() == b"\x05\x02"
    assert error.read_bytes() == b"\x10"

    def absolute_operand(address, opcode):
        index = address - 0x1000 + 2
        assert image[index] == opcode
        return int.from_bytes(image[index+1:index+3], "little")

    front_main = absolute_operand(symbols["rp_wide_main_jump"], 0x4C)
    tag = absolute_operand(front_main + 9, 0x20)
    math = 0x1000 + len(image) - 2 - 256
    # Both Pascal routines begin with JSR to the same frame guard.
    guard = absolute_operand(tag, 0x20)
    assert guard == absolute_operand(math, 0x20)
    guard_boot = assemble(folder, "guard", f"""
* = $0200
    sei
    ldx #$40
    txs
    jsr ${guard:04x}
    sta $02a7
    stx $02a8
    php
    pla
    and #1
    sta $02a9
done:
    jmp done
""")
    done = symbols_for(guard_boot)["done"]
    run_vice(folder, [f'load "{basic}" 0', f'load "{guard_boot}" 0', f'break {done:04x}',
                      'g 0200', f'bsave "{result}" 0 02a7 02a9',
                      f'bsave "{error}" 0 {error_addr:04x} {error_addr:04x}'], "+reu")
    assert result.read_bytes() == b"\0\0\0"
    assert error.read_bytes() == b"\x18"

    front_resume = absolute_operand(symbols["rp_wide_resume_jump"], 0x4C)
    pascal_resume = absolute_operand(front_resume, 0x4C)
    state = absolute_operand(pascal_resume, 0xAD)
    disk = package(readyos_base, folder, hosted, basic)

    def lifecycle(monitor, symbols):
        monitor.break_once(symbols["rp_os_return"])
        basic_run(monitor, b"PREBOOT")
        monitor.wait_state(state, b"\x05\x02", timeout=25)
        assert monitor.memory(error_addr) == b"\x10"
        token = monitor.memory(symbols["rp_os_token"])
        assert token != b"\0"
        monitor.wait_state(symbols["rp_os_token"], b"\0")
        monitor.wait_for("READY OS")
        monitor.break_once(symbols["rp_os_return"])
        monitor.keyboard(b"\r")
        monitor.wait_state(state, b"\x08\x02")
        assert monitor.memory(symbols["rp_os_token"]) == token
        assert monitor.memory(error_addr) == b"\x10"

    run_monitor(disk, None, symbols, lifecycle, reu_kib=128, vice_args=FAST_DRIVE)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, nargs="?", default=ROOT / "build/desktop")
    parser.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-mixed-project-") as directory:
        verify(args.products.resolve(), Path(directory), args.readyos_base.resolve())
    print("BASIC and ReadyOS ran mixed project calls and rejected incompatible Pascal signatures.")


if __name__ == "__main__":
    main()
