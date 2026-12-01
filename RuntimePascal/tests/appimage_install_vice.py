"""Install an app snapshot and resume the replacement through Precog's launcher."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from appimage_export_vice import assemble
from readyos_vice import disk_command, run_monitor, symbols_for
from vice import ROOT


BASE = ROOT / "local" / "readyos-v0.5-d81.d81"

# Install and Target have already been assigned the first two snapshot banks.
# Reserve the test input through the ordinary ownership API before reading it.
STAGE_BANK = 6
STAGE_OFFSET = 0x5000
SIZE = 44 * 1024

INSTALLER = """
!source "applib/rp_app.inc"
* = $1000
+rp_app_entry cold,cold,before_suspend
cold:
    ldx #0
.print:
    lda prompt,x
    beq .wait
    jsr $ffd2
    inx
    bne .print
.wait:
    jsr $ffe4
    cmp #2
    beq before_suspend
    cmp #'I'
    bne .wait
    jsr install_fixture
    sta install_result
    inc install_count
    jmp .wait
before_suspend:
    rts

install_fixture:
    jsr rp_reu_init
    bcs .done
    lda #0
    sta source_slot
.claim:
    lda source_slot
    jsr rp_reu_claim
    bcs .done
    cmp #stage_bank
    beq .stage
    inc source_slot
    bne .claim
.stage:
    sta rp_image_bank
    lda #<stage_offset
    sta rp_image_offset
    lda #>stage_offset
    sta rp_image_offset+1
    lda #<image_size
    sta rp_image_size
    lda #>image_size
    sta rp_image_size+1
    lda rp_os_token
    jsr rp_image_install
    bcc .failed
    cmp #rp_image_err_slot
    bne .failed
    lda #2
    jsr rp_image_install
.done:
    rts
.failed:
    lda #$ff
    sec
    rts

prompt: !text 147,"INSTALLER ACTIVE",13,0
source_slot: !byte 0
install_result: !byte $fe
install_count: !byte 0
rp_image_buffer = $6800
!source "applib/rp_reu.asm"
!source "appimage/rp_appimage.asm"
!source "appimage/rp_install_readyos.asm"
"""

TARGET = """
!source "applib/rp_app.inc"
* = $1000
+rp_app_entry cold,resume,before_suspend
cold:
    jsr tail
!if replacement {
    ; The preload shim copies the full snapshot beyond the PRG payload.
    ldx $c500
    beq +
    lda #$ee
+
}
    sta target_result
    ldx #<new_prompt
    ldy #>new_prompt
    jmp show
resume:
    inc warm_count
    ldx #<resume_prompt
    ldy #>resume_prompt
show:
    stx .message+1
    sty .message+2
    ldx #0
.message:
    lda $ffff,x
    beq .wait
    jsr $ffd2
    inx
    bne .message
.wait:
    jsr $ffe4
    cmp #2
    bne .wait
before_suspend:
    rts

target_result: !byte 0
warm_count: !byte 0
!if replacement {
new_prompt: !text 147,"NEW TARGET ACTIVE",13,0
resume_prompt: !text 147,"NEW TARGET RESUMED",13,0
    !fill $b000-*, $ad
tail:
        lda #$42
        rts
    !fill $1000+image_size-*, $ea
} else {
new_prompt: !text 147,"OLD TARGET ACTIVE",13,0
resume_prompt: !text 147,"OLD TARGET RESUMED",13,0
tail:
        lda #$11
        rts
}
"""


def package(base, folder, installer, target):
    disk = folder / "apps.d81"
    disk_command("-format", "app install,01", "d81", disk)
    for name in ("preboot", "showcfg", "boot", "launcher"):
        program = folder / name
        disk_command(base, "-read", f"{name},p", program)
        disk_command(disk, "-write", program, name)
    config = folder / "apps.cfg"
    disk_command(base, "-read", "apps.cfg,s", config)
    header, section, _ = config.read_bytes().partition(b"[APPS]\r")
    assert section and b"RUNAPPFIRST=\r" in header and b"LOAD_ALL_TO_REU=0" in header
    header = (header.replace(b"RUNAPPFIRST=\r", b"RUNAPPFIRST=INSTALL\r")
              .replace(b"LOAD_ALL_TO_REU=0", b"LOAD_ALL_TO_REU=1"))
    config.write_bytes(header + section + b"8:INSTALL:INSTALLER\rAPP INSTALLER\r"
                       b"8:TARGET:TARGET\rA REPLACEABLE APP\r")
    disk_command(disk, "-write", config, "apps.cfg,s")
    disk_command(disk, "-write", installer, "install")
    disk_command(disk, "-write", target, "target")
    return disk


def verify(base, folder):
    installer = assemble(folder, "installer", INSTALLER, rp_app_hosted=1,
                         image_size=SIZE, stage_bank=STAGE_BANK, stage_offset=STAGE_OFFSET)
    original = assemble(folder, "original", TARGET, rp_app_hosted=1, replacement=0, image_size=SIZE)
    replacement = assemble(folder, "replacement", TARGET, rp_app_hosted=1, replacement=1, image_size=SIZE)
    disk = package(base, folder, installer, original)
    source = replacement.read_bytes()[2:]
    assert len(source) == SIZE
    stage = STAGE_BANK * 0x10000 + STAGE_OFFSET
    contents = bytearray(512 * 1024)
    contents[-65536:] = b"\xcf" * 65536
    contents[stage:stage + SIZE] = source
    reu = folder / "source.reu"
    reu.write_bytes(contents)
    layout = symbols_for(installer)
    layout["readyos_token"] = layout["rp_os_token"]
    old_target = symbols_for(original)
    target = symbols_for(replacement)

    def install_large_app(monitor, symbols):
        monitor.wait_for("READY.", last_line=True)
        monitor.keyboard(b'LOAD"PREBOOT",8\r')
        monitor.wait_for("LOADING")
        monitor.wait_for("READY.", last_line=True)
        monitor.keyboard(b"RUN\r")
        monitor.wait_for("INSTALLER ACTIVE")
        assert monitor.memory(symbols["rp_os_token"]) == b"\x01"

        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x11\r")
        monitor.wait_for("OLD TARGET ACTIVE")
        monitor.wait_state(old_target["target_result"], b"\x11")
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x91\r")
        monitor.wait_for("INSTALLER ACTIVE")

        monitor.keyboard(b"I")
        monitor.wait_state(symbols["install_count"], b"\x01")
        assert monitor.memory(symbols["install_result"]) == b"\x00"
        snapshot, old, source_bank = [monitor.memory(symbols[name])[0] for name in
                                      ("rp_image_new_bank", "rp_image_old_bank", "rp_image_bank")]
        assert len({snapshot, old, source_bank}) == 3 and source_bank == STAGE_BANK
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x11\r")
        monitor.wait_for("NEW TARGET ACTIVE")
        monitor.wait_state(target["target_result"], b"\x42")
        assert monitor.memory(target["warm_count"]) == b"\0"
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("NEW TARGET RESUMED")
        monitor.wait_state(target["warm_count"], b"\x01")
        assert monitor.memory(target["target_result"]) == b"\x42"

        # Another install can claim the now-free original snapshot bank.
        # Relaunching that same token must start cold again.
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x91\r")
        monitor.wait_for("INSTALLER ACTIVE")
        monitor.keyboard(b"I")
        monitor.wait_state(symbols["install_count"], b"\x02")
        assert monitor.memory(symbols["install_result"]) == b"\x00"
        assert monitor.memory(symbols["rp_image_new_bank"]) == bytes([old])
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x11\r")
        monitor.wait_for("NEW TARGET ACTIVE")
        assert monitor.memory(symbols["rp_os_token"]) == b"\x02"
        monitor.wait_state(target["target_result"], b"\x42")
        assert monitor.memory(target["warm_count"]) == b"\0"

    run_monitor(disk, None, layout, install_large_app, reu_kib=512,
                vice_args=("+drive8truedrive", "-trapdevice8", "-reuimage", str(reu),
                           "+reuimagerw"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--readyos-base", type=Path, default=BASE)
    args = cli.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="rp-app-install-") as temp:
        verify(args.readyos_base.resolve(), Path(temp))
    print("ReadyOS launched the installed 44 KiB replacement and resumed it after a launcher switch.")


if __name__ == "__main__":
    main()
