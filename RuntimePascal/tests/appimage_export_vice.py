"""Exercise the native app-image writer on an emulated IEC drive."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from readyos_vice import disk_command, symbols_for


ROOT = Path(__file__).resolve().parents[1]
BANK = 1
BASIC = bytes.fromhex("01 08 0b 08 0a 00 9e 34 30 39 36 00 00 00")
RESULT = 0x02A7

APP = """
* = $1000
    lda $01
    pha
    and #$fe
    sta $01
    jsr last_module
    sta $02a7
    pla
    sta $01
    rts
!fill module_base-*, $ad
last_module:
    lda #$42
    rts
!fill $1000+image_size-*, $ea
"""


EIGHT_MODULE_APP = """
* = $1000
    cld
    clc
    lda #0
!for i, 1, 8 {
    jsr $1100+(i-1)*$1000
}
    sta $02a7
    rts
!fill $1100-*, 0
!for i, 1, 8 {
    adc #i
    rts
    !fill $1100+i*$1000-*, $ea
}
!fill $1000+image_size-*, $ad
"""

WRITER = """
* = $0810
start:
    lda #image_bank
    sta rp_image_bank
    lda #<image_offset
    sta rp_image_offset
    lda #>image_offset
    sta rp_image_offset+1
    lda #<image_size
    sta rp_image_size
    lda #>image_size
    sta rp_image_size+1
    lda #image_format
    sta rp_image_format
    ldx #6
-   lda filename,x
    sta rp_image_name,x
    dex
    bpl -
    lda #7
    sta rp_image_name_length
    jsr checked_save
    sta results
    jsr checked_save
    sta results+1
    lda #$ff
    sta rp_image_offset+1
    jsr checked_save
    sta results+2
    lda #0
    sta rp_image_offset+1
    lda #'@'
    sta rp_image_name
    jsr checked_save
    sta results+3
done:
    jmp done
checked_save:
    jsr rp_image_save
    bcs +
    cmp #0
    beq +
    lda #$ff
+   rts
results: !fill 4,$ff
filename: !text "BIG.PRG"
rp_image_buffer = $0700
!source "appimage/rp_appimage.asm"
"""


def assemble(directory, name, source, **definitions):
    path = directory / f"{name}.asm"
    path.write_text(source)
    image = path.with_suffix(".prg")
    command = [os.environ.get("ACME", "acme"), "--strict-segments", "-f", "cbm",
               "-o", str(image), "-l", str(path.with_suffix(".sym"))]
    command.extend(f"-D{key}={value}" for key, value in definitions.items())
    subprocess.run([*command, str(path)], cwd=ROOT, check=True)
    return image


def run_vice(directory, steps, *options):
    monitor = directory / "run.mon"
    monitor.write_text("\n".join((*steps, "quit", "")))
    command = [os.environ.get("VICE", "x64sc"), "-default", "-console", "-warp",
               "+sound", "-initbreak", "ready", "-moncommands", str(monitor),
               "-limitcycles", "40000000", *options]
    result = subprocess.run(command, cwd=directory, capture_output=True, text=True, errors="replace", timeout=40)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return result.stdout


def verify_profile(directory, standalone, size, offset):
    source = APP if standalone else EIGHT_MODULE_APP
    app = assemble(directory, "image", source, image_size=size, module_base=0xB000).read_bytes()
    assert len(app) == size + 2
    writer = assemble(directory, "writer", WRITER, image_bank=BANK, image_offset=offset,
                      image_size=size, image_format=int(standalone))
    symbols = symbols_for(writer)
    contents = bytearray(128 * 1024)
    location = BANK * 0x10000 + offset
    contents[location:location + size] = app[2:]
    reu = directory / "images.reu"
    reu.write_bytes(contents)
    disk = directory / "output.d81"
    disk_command("-format", "app output,01", "d81", disk)
    status = directory / "status"
    output = run_vice(
        directory,
        [f'load "{writer}" 0', f'break {symbols["done"]:04x}', f'g {symbols["start"]:04x}',
         f'bsave "{status}" 0 {symbols["results"]:04x} {symbols["results"]+3:04x}'],
        "-reu", "-reusize", "128", "-reuimage", str(reu), "+reuimagerw",
        "-drive8type", "1581", "+drive8truedrive", "-trapdevice8", "-8", str(disk),
    )
    assert status.read_bytes() == bytes((0, symbols["rp_image_err_exists"],
                                        symbols["rp_image_err_extent"],
                                        symbols["rp_image_err_filename"])), (
        status.read_bytes().hex(), output
    )
    saved = directory / "saved.prg"
    disk_command(disk, "-read", "big.prg", saved)
    expected = BASIC + bytes(0x1000 - 0x080D) + app[2:] if standalone else app
    assert saved.read_bytes() == expected

    result = directory / "result"
    steps = [f'load "{saved}" 0', f'break store {RESULT:04x}']
    if standalone:
        # BASIC RUN invokes the wrapper, and its entry banks in the RAM
        # under BASIC before calling the 4 KiB module at $b000.
        steps.extend([f'> 002d {(0x1000+size)&255:02x} {(0x1000+size)>>8:02x}',
                      '> 0277 52 55 4e 0d', '> 00c6 04', 'x'])
    else:
        steps.append('g 1000')
    steps.append(f'bsave "{result}" 0 {RESULT:04x} {RESULT:04x}')
    run_vice(directory, steps, "+reu")
    assert result.read_bytes() == (b"\x42" if standalone else b"\x24")


def main():
    with TemporaryDirectory(prefix="rp-appimage-") as tmp:
        directory = Path(tmp)
        standalone = directory / "standalone"
        standalone.mkdir()
        verify_profile(standalone, True, 44 * 1024, 0x5000)
        readyos = directory / "readyos"
        readyos.mkdir()
        verify_profile(readyos, False, 8 * 4096 + 256 + 43, 0x41EF)
    print("VICE app image exporter passed 44 KiB standalone and an eight-module ReadyOS image export.")


if __name__ == "__main__":
    main()
