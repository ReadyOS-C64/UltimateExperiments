"""Assemble wide source on the C64, link across modules, and boot the PRG."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from appimage_export_vice import BASIC, assemble, run_vice
from appimage_pascal_vice import symbol_import
from applib_vice import DEFAULT_DISK, FAST_DRIVE, basic_run, package
from readyos_vice import disk_command, run_monitor, symbols_for
from vice import ROOT


BOOTSTRAP = """
* = $033c
start:
    cld
    jsr host_reu_claim
    jsr runtime_init
    bcs done
ready:
    jsr $7000
legacy_source:
    jsr build_current
    sta legacy_status
done:
    jmp done
legacy_status: !byte $ff
"""

ASSEMBLE = """
* = $7000
    lda #2
    jsr rp_wide_begin_app
    lda #0
    sta input_index
    lda #$90
    jsr transfer_driver
.next:
    lda #$91
    jsr transfer_driver
    ldx #2
-   lda file_prefix,x
    sta rp_image_name,x
    dex
    bpl -
    lda #4
    sta rp_image_name_length
    ldx input_index
    lda digits,x
    sta rp_image_name+3
    jsr $4903
    bcs .record
    jsr rp_wide_assemble
.record:
    ldx input_index
    sta statuses,x
    lda rp_wide_count
    sta counts,x
    cpx #0
    bne .next_source
    ; Main's first reference resolves within APP. The second needs AUX1.
    ; A failed bind must leave even the first placeholder untouched.
    jsr rp_wide_bind_named
    sta early_bind
    lda #0
    sta rp_wide_metadata_offset
    lda #1
    sta rp_wide_metadata_offset+1
    ldy #4
    jsr rp_wide_metadata_read
    lda rp_wide_metadata+2
    ora rp_wide_metadata+3
    sta early_patch
.next_source:
    inc input_index
    lda input_index
    cmp #test_modules+6
    bcc .next

    lda #$91
    jsr transfer_driver
    jsr $4900
    sta wide_result
    rts

; Emit replaces $4000-$4fff. Keep the IEC reader and app finalizer in
; the staging bank when their control code is outside the CPU window.
transfer_driver:
    ldx #0
    stx dma_c64
    stx dma_reu
    stx dma_len
    ldx #$49
    stx dma_c64+1
    ldx #$eb
    stx dma_reu+1
    ldx rp_wide_bank
    stx dma_reu+2
    ldx #7
    stx dma_len+1
    jmp dma

; Keep the wider test worker out of the resident archive and header
; routines at $7e00-$7fff. The standalone test owns $c000-$c2ff.
rp_image_buffer = $c000
rp_wide_metadata = $c100
wide_result = $c200
early_bind = wide_result+1
early_patch = early_bind+1
statuses = early_patch+1
counts = statuses+test_modules+6
input_index = counts+test_modules+6
file_prefix: !text "MOD"
digits: !text "0123456789ABCD"
!source "appimage/rp_appimage.asm"
!source "appimage/rp_wide_link.asm"
!source "appimage/rp_wide_asm.asm"
!if * > term_archive_ram { !error "Wide test worker overlaps compiler helpers" }
"""

EXPORT = """
* = $4900
    jmp export
    jmp rp_wide_load_source
export:
    lda #rp_image_standalone
    jsr rp_wide_prepare_app
    bcs .done
    ldx #7
-   lda basic_name,x
    sta rp_image_name,x
    dex
    bpl -
    lda #8
    sta rp_image_name_length
    jsr rp_image_save
    bcs .done

    lda #rp_image_readyos
    jsr rp_wide_prepare_app
    bcs .done
    ldx #7
-   lda hosted_name,x
    sta rp_image_name,x
    dex
    bpl -
    jmp rp_image_save
.done:
    rts
basic_name: !text "WIDE.PRG"
hosted_name: !text "WIDEHOST"
!source "appimage/rp_wide_app.asm"
"""

EXPORT_SOURCE_READER = """
!source "appimage/rp_wide_source.asm"
!if * > $5000 { !error "Wide finalizer overlaps compiler scratch" }
"""

BOOT_APP = """
* = $0200
    jsr $1000
done:
    jmp done
"""


def sources(main_size, modules):
    tail = main_size - 0xDF
    yield f""".module App
.export Main
.export Tail
.export Resume
.export Suspend
    .byte $60
Main:
    jsr APP.Tail
    jsr Aux1.eNtRy
    sta $02a7
    stx $02a8
    sta Value
    stx Value+1
    jsr $10f0
    rts
Resume:
    inc Value
    rts
Suspend:
    inc Count
    rts
Value:
    .word 0
Count:
    .byte 0
    .fill ${tail - 34:04x}, $ad
Tail:
    lda #>Tail
    ldx #<Tail
    rts
    .word Tail
    .byte <aux1.entry, >aux1.entry
    .fill ${main_size - tail - 9:04x}, 0
"""
    yield ".module Broken\n.word Missing.Symbol\njmp absent\n"
    yield ".fill $ffff, 0\n"
    yield ".module app\n.byte 1\n"
    for index in range(1, modules):
        call = f"    jsr Aux{index+1}.Entry\n" if index < modules - 1 else ""
        routine_size = 7 if call else 4
        yield f""".module Aux{index}
.export Entry
    .fill $321, $ea
Entry:
    clc
    adc #2
{call}    rts
    .fill ${0x1000 - 0x321 - routine_size:04x}, 0
"""


def expected_image(main_size, modules):
    tail = main_size - 0xDF
    offset = 0x1100 + tail
    address = offset.to_bytes(2, "little")
    first_target = (0x1100 + main_size + 0x321).to_bytes(2, "little")
    main = (b"\x60\x20" + address + b"\x20" + first_target
            + bytes.fromhex("8d a7 02 8e a8 02 8d 1f 11 8e 20 11 20 f0 10 60"
                            " ee 1f 11 60 ee 21 11 60 00 00 00"))
    main += b"\xad" * (tail - len(main)) + bytes((0xA9, address[1], 0xA2, address[0], 0x60))
    main += address + first_target
    image = main.ljust(main_size, b"\0")
    for index in range(1, modules):
        section = b"\xea" * 0x321 + bytes.fromhex("18 69 02")
        if index < modules - 1:
            link = 0x1100 + main_size + index * 0x1000 + 0x321
            section += b"\x20" + link.to_bytes(2, "little")
        image += (section + b"\x60").ljust(4096, b"\0")
    return image, bytes((address[1] + 2 * (modules - 1), address[0]))


def verify(runtime, folder, main_size, modules, readyos_base):
    disk = folder / "wide.d81"
    disk_command("-format", "compiler wide,01", "d81", disk)
    fixture = folder / "module"
    for index, text in enumerate(sources(main_size, modules)):
        payload = text.encode().replace(b"    ", b"\t")
        if index == 0:
            # Put most of Main past the lower 9 pages and span all newline forms.
            payload = (b";" + b"a" * 80 + b"\r\n;" + b"b" * 80 + b"\r") * 16 + payload
        fixture.write_bytes(payload)
        disk_command(disk, "-write", fixture, f"mod{index:x},s")
    # The next filename is missing. Follow it with invalid and overlong text.
    for index, payload in enumerate((b".byte 1\x00", b";" * 5376), modules + 4):
        fixture.write_bytes(payload)
        disk_command(disk, "-write", fixture, f"mod{index:x},s")
    imports = symbol_import(runtime)
    setup = assemble(folder, "setup", imports + BOOTSTRAP)
    worker = assemble(folder, "wide", imports + ASSEMBLE, test_modules=modules)
    finalizer = assemble(folder, "export", symbol_import(worker) + EXPORT + EXPORT_SOURCE_READER)
    layout = symbols_for(setup) | symbols_for(worker) | symbols_for(finalizer)
    result = folder / "result"
    legacy_result = folder / "legacy-result"
    legacy_source = folder / "legacy-source"
    legacy_source.write_bytes((ROOT / "examples/asmbranch.pas").read_bytes().replace(b"\n", b"\r") + b"\0")
    steps = [f'load "{runtime}" 0', f'load "{setup}" 0', f'break {layout["ready"]:04x}',
             f'break {layout["done"]:04x}', f'g {layout["start"]:04x}', f'load "{worker}" 0',
             f'load "{finalizer}" 0',
             f'break {layout["legacy_source"]:04x}', 'x']
    steps.append(f'bsave "{result}" 0 {layout["wide_result"]:04x} {layout["counts"]+modules+5:04x}')
    steps.extend((f'bload "{legacy_source}" 0 {layout["source"]:04x}', 'x',
                  f'bsave "{legacy_result}" 0 {layout["legacy_status"]:04x} {layout["legacy_status"]:04x}'))
    log = run_vice(folder, steps, "-reu", "-reusize", "256", "-drive8type", "1581",
                   "+drive8truedrive", "-trapdevice8", "-8", str(disk))
    assert result.read_bytes() == bytes([0, layout["rp_wide_err_symbol"], 0,
                                        0, layout["err_syntax"], layout["err_limit"], layout["err_syntax"]]
                                       + [0] * (modules - 1)
                                       + [layout["err_source_io"], layout["err_source_text"], layout["err_limit"]]
                                       + [1, 1, 1, 1] + list(range(2, modules + 1)) + [modules] * 3), log
    assert legacy_result.read_bytes() == b"\0", log

    prg, hosted = folder / "app.prg", folder / "apphost.prg"
    disk_command(disk, "-read", "wide.prg,p", prg)
    disk_command(disk, "-read", "widehost,p", hosted)
    expected, register_result = expected_image(main_size, modules)
    start = 0x1000 - 0x0801 + 2
    assert prg.read_bytes().startswith(BASIC)
    assert hosted.read_bytes().startswith(b"\0\x10\xd8")
    assert prg.read_bytes()[start + 256:] == hosted.read_bytes()[258:] == expected
    boot = assemble(folder, "boot-app", BOOT_APP)
    done = symbols_for(boot)["done"]
    result.unlink()
    run_vice(folder, [f'load "{prg}" 0', f'load "{boot}" 0', f'break {done:04x}',
                      'g 0200', f'bsave "{result}" 0 02a7 02a8'], "+reu")
    assert result.read_bytes() == register_result

    desktop = package(readyos_base, folder, hosted, prg)

    def lifecycle(monitor, symbols):
        returned = symbols["rp_os_return"]
        monitor.break_once(returned)
        basic_run(monitor, b"PREBOOT")
        monitor.wait_state(0x111F, register_result + b"\x01", timeout=25)
        monitor.wait_state(symbols["rp_wide_readyos_cookie"], b"\xa7\x58")
        token = monitor.memory(symbols["rp_os_token"])
        assert token != b"\0"
        monitor.wait_state(symbols["rp_os_token"], b"\0")
        monitor.wait_for("READY OS")
        monitor.break_once(returned)
        monitor.keyboard(b"\r")
        monitor.wait_state(0x111F, bytes([register_result[0] + 1, register_result[1], 2]))
        assert monitor.memory(symbols["rp_os_token"]) == token
        monitor.wait_state(symbols["rp_os_token"], b"\0")

    run_monitor(desktop, None, layout, lifecycle, reu_kib=128, vice_args=FAST_DRIVE)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/combined/runtimepascal.prg")
    parser.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    args = parser.parse_args()
    for main_size, modules in ((40 * 1024, 2), (4096, 8)):
        with TemporaryDirectory(prefix="rp-wide-asm-") as directory:
            verify(args.runtime.resolve(), Path(directory), main_size, modules, args.readyos_base.resolve())
        print(f"VICE built {main_size // 1024} KiB main and {modules-1} module(s) for BASIC and ReadyOS.")


if __name__ == "__main__":
    main()
