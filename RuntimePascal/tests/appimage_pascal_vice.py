"""Build a Pascal unit on the C64, export it there, then boot the result independently."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from appimage_export_vice import BASIC, assemble, run_vice
from applib_vice import DEFAULT_DISK, FAST_DRIVE, basic_run, package
from readyos_vice import disk_command, run_monitor, symbols_for
from vice import ROOT


SOURCE = b"""unit OutApp;
interface
function Spare: word;
function Main: word;
procedure Resume;
procedure Suspend;
implementation
var State: word;
function Helper(Arg: word): word;
begin Helper := Arg + 1 end;
function Spare: word;
begin Spare := 0 end;
function Main: word;
begin State := 255; Main := Helper($1000) + $0234 end;
procedure Resume;
begin State := State + 2 end;
procedure Suspend;
begin State := State + 1 end;
end.
""".replace(b"\n", b"\r") + b"\0"

BUILD = """
* = $033c
test_begin:
    cld
    jsr host_reu_claim
    jsr runtime_init
    bcs test_done
test_source:
    jsr build_current
    bcs test_done
    lda #phase_disk
    jsr overlay_load
test_export:
    jsr export
    sta test_status
test_done:
    jmp test_done
test_status:
    !byte $ff
export = $7000
"""

EXPORT = """
* = $7000
    lda #2                  ; the compiler's own banks are 0 and 1
    sta rp_image_bank
    lda #7
    sta rp_image_name_length
    ldx #6
-   lda basic_name,x
    sta rp_image_name,x
    dex
    bpl -
    lda #rp_image_standalone
    jsr rp_image_export_named
    bcs .done
    ldx #6
-   lda hosted_name,x
    sta rp_image_name,x
    dex
    bpl -
    lda #rp_image_readyos
    jmp rp_image_export_named
.done:
    rts
basic_name: !text "APP.PRG"
hosted_name: !text "APPHOST"
rp_image_buffer = $7700
!source "appimage/rp_appimage.asm"
!source "appimage/rp_export_legacy.asm"
!if * > rp_image_buffer { !error "Exporter overlaps test buffer" }
"""

BOOT = """
* = $0200
    jsr $1000
    sta $02a7
    stx $02a8
done:
    jmp done
"""


def symbol_import(runtime):
    return f'!source "{runtime.with_suffix(".sym")}"\n'


def verify(runtime, directory, readyos_base):
    assembler_symbols = symbol_import(runtime)
    build = assemble(directory, "build", assembler_symbols + BUILD)
    export = assemble(directory, "export", assembler_symbols + EXPORT)
    layout = symbols_for(build)
    result = directory / "status"
    source = directory / "source"
    source.write_bytes(SOURCE)
    disk = directory / "apps.d81"
    disk_command("-format", "compiler output,01", "d81", disk)
    output = run_vice(directory, [
        f'load "{runtime}" 0', f'load "{build}" 0',
        f'break {layout["test_source"]:04x}', f'break {layout["test_export"]:04x}',
        f'break {layout["test_done"]:04x}', f'g {layout["test_begin"]:04x}',
        f'bload "{source}" 0 {layout["source"]:04x}', 'x',
        f'load "{export}" 0', 'x',
        f'bsave "{result}" 0 {layout["test_status"]:04x} {layout["test_status"]:04x}',
    ], "-reu", "-reusize", "256", "-drive8type", "1581", "+drive8truedrive",
       "-trapdevice8", "-8", str(disk))
    assert result.read_bytes() == b"\0", (result.read_bytes().hex(), output)

    basic = directory / "app.prg"
    disk_command(disk, "-read", "app.prg", basic)
    hosted = directory / "apphost.prg"
    disk_command(disk, "-read", "apphost", hosted)
    verify_app_prgs(basic, hosted, symbols_for(export), directory, readyos_base)


def verify_app_prgs(basic, hosted, app_symbols, directory, readyos_base):
    assert basic.read_bytes().startswith(BASIC)
    assert hosted.read_bytes().startswith(b"\0\x10\xd8")
    boot = assemble(directory, "boot", BOOT)
    status = symbols_for(boot)
    result = directory / "app-result"
    run_vice(directory, [
        f'load "{basic}" 0', f'load "{boot}" 0', f'break {status["done"]:04x}',
        'g 0200', f'bsave "{result}" 0 02a7 02a8',
    ], "+reu")
    assert result.read_bytes() == b"\x35\x12"

    desktop = package(readyos_base, directory, hosted, basic)
    app_symbols = dict(app_symbols, readyos_token=app_symbols["rp_os_token"])

    def lifecycle(monitor, symbols):
        # The launcher replaces the CPU window on suspend. Stop just before
        # the shim saves it to verify the app's live state and callbacks.
        return_to_readyos = symbols["rp_os_return"]
        monitor.break_once(return_to_readyos)
        basic_run(monitor, b"PREBOOT")
        state = symbols["rp_image_legacy_state"]
        cookie = symbols["rp_image_legacy_cookie"]
        # Main stores 255 and Suspend increments the word across a byte.
        monitor.wait_state(state, b"\0\x01", timeout=25)
        monitor.wait_state(cookie, b"\xa7\x58")
        token = monitor.memory(symbols["readyos_token"])
        assert token != b"\0"
        monitor.wait_state(symbols["readyos_token"], b"\0")
        monitor.wait_for("READY OS")
        monitor.break_once(return_to_readyos)
        monitor.keyboard(b"\r")
        # Warm Resume adds two and Suspend runs again on the retained word.
        monitor.wait_state(state, b"\x03\x01")
        assert monitor.memory(symbols["readyos_token"]) == token
        monitor.wait_state(symbols["readyos_token"], b"\0")

    run_monitor(desktop, None, app_symbols, lifecycle, reu_kib=128, vice_args=FAST_DRIVE)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runtime", type=Path, default=ROOT / "build/combined/runtimepascal.prg")
    cli.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    args = cli.parse_args()
    with TemporaryDirectory(prefix="rp-appimage-pascal-") as tmp:
        verify(args.runtime.resolve(), Path(tmp), args.readyos_base.resolve())
    print("VICE compiled one Pascal unit into a BASIC app and a ReadyOS app. "
          "The ReadyOS app ran Main, Suspend, and Resume and retained its state.")


if __name__ == "__main__":
    main()
