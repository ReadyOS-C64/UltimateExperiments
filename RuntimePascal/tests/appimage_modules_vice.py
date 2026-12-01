"""Link eight independent 4 KiB REU modules into a native app in VICE."""

from pathlib import Path
from tempfile import TemporaryDirectory

from appimage_export_vice import BANK, BASIC, assemble, run_vice
from readyos_vice import disk_command, symbols_for


LINK = """
* = $0810
start:
    lda #image_bank
    jsr rp_wide_reset
    lda #$10
    sta rp_wide_length+1
.next:
    jsr rp_wide_add
    bcs rejected
    tax
    cpx #7
    bne .next
    jsr rp_wide_add
    bcc rejected
    cmp #rp_wide_err_slots
    bne rejected

    ; An operand at the very end cannot spill into the next module.
    lda #$ff
    sta rp_wide_operand
    lda #$0f
    sta rp_wide_operand+1
    ldx #0
    ldy #1
    jsr rp_wide_relocate
    bcc rejected
    cmp #rp_wide_err_offset
    beq link_modules
rejected:
    lda #$ff
    sta output
    jmp done

link_modules:
    ; Module zero runs at its base. All other entries are past $00ff.
    lda #3
    sta rp_wide_symbol+1
    lda #$21
    sta rp_wide_symbol
    lda #0
    sta rp_wide_operand+1
    lda #1
    sta rp_wide_operand
    sta target
.fix:
    ldy target
    tya
    tax
    dex
    jsr rp_wide_relocate
    bcs rejected
    lda #3
    sta rp_wide_operand+1
    lda #$22
    sta rp_wide_operand
    inc target
    lda target
    cmp #8
    bcc .fix

    lda #image_bank
    sta rp_image_bank
    lda rp_wide_size
    sta rp_image_size
    lda rp_wide_size+1
    sta rp_image_size+1
    lda #rp_image_standalone
    sta rp_image_format
    ldx #7
-   lda filename,x
    sta rp_image_name,x
    dex
    bpl -
    lda #8
    sta rp_image_name_length
    jsr rp_image_save
    sta output
done:
    jmp done

target: !byte 0
output: !byte $ff
filename: !text "WIDE.PRG"
rp_image_buffer = $0700
!source "appimage/rp_appimage.asm"
!source "appimage/rp_wide_link.asm"
"""

BOOT = """
* = $0200
    jsr $1000
    sta $02a7
done:
    jmp done
"""


def modules():
    payload = bytearray(8 * 4096)
    caller = bytes.fromhex("20 ff ff 18 69 01 60")
    for index in range(7):
        entry = index * 4096 + (0x321 if index else 0)
        payload[entry:entry + len(caller)] = caller
    last_entry = 7 * 4096 + 0x321
    payload[last_entry:last_entry + 3] = bytes.fromhex("a9 23 60")
    return payload


def verify(work):
    linker = assemble(work, "wide_link", LINK, image_bank=BANK)
    layout = symbols_for(linker)
    stage = work / "stage.reu"
    contents = bytearray(128 * 1024)
    payload = modules()
    contents[0x10000:0x10000 + len(payload)] = payload
    stage.write_bytes(contents)
    disk = work / "wide.d81"
    disk_command("-format", "wide modules,01", "d81", disk)
    status = work / "status"
    log = run_vice(work, [
        f'load "{linker}" 0', f'break {layout["done"]:04x}', f'g {layout["start"]:04x}',
        f'bsave "{status}" 0 {layout["output"]:04x} {layout["output"]:04x}',
    ], "-reu", "-reusize", "128", "-reuimage", str(stage), "+reuimagerw",
       "-drive8type", "1581", "+drive8truedrive", "-trapdevice8", "-8", str(disk))
    assert status.read_bytes() == b"\0", log

    app = work / "wide.prg"
    disk_command(disk, "-read", "wide.prg,p", app)
    data = app.read_bytes()
    base = 0x1000 - 0x0801 + 2
    assert data.startswith(BASIC) and len(data) == base + len(payload)
    for index in range(7):
        entry = index * 4096 + (0x321 if index else 0)
        destination = 0x1000 + (index + 1) * 4096 + 0x321
        payload[entry + 1:entry + 3] = destination.to_bytes(2, "little")
    assert data[base:] == payload

    boot = assemble(work, "boot", BOOT)
    exit_address = symbols_for(boot)["done"]
    status.unlink()
    run_vice(work, [f'load "{app}" 0', f'load "{boot}" 0', f'break {exit_address:04x}',
                    'g 0200', f'bsave "{status}" 0 02a7 02a7'], "+reu")
    assert status.read_bytes() == b"\x2a"


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-wide-link-") as directory:
        verify(Path(directory))
    print("VICE linked eight 4 KiB REU modules, verified every patched address, and ran the PRG without REU.")
