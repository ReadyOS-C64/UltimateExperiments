"""Build and install multi-module Assembly apps through the native Build menu."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from appimage_export_vice import BASIC, assemble, run_vice
from appimage_install_vice import TARGET
from applib_vice import FAST_DRIVE
from desktop_vice import ROOT, boot, check_frame, menu
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for
from wide_asm_vice import BOOT_APP, expected_image, sources


def write_seq(disk, folder, filename, content):
    fixture = folder / filename
    fixture.write_bytes(content)
    disk_command(disk, "-write", fixture, filename + ",s")


def project(monitor, command, filename, title, output, *, browse=False, capture=None):
    menu(monitor, b"B")
    monitor.wait_for("PROJECT TO BASIC")
    if capture:
        capture(monitor, "24-project-build-menu")
    monitor.keyboard(command)
    monitor.wait_for("OPEN PROJECT")
    check_frame(monitor, 0, 40, 8)
    if browse:
        monitor.keyboard(b"\x85")
        monitor.wait_for("RETURN: USE NAME")
        monitor.wait_for(filename.decode())
        check_frame(monitor, 0, 40, 11)
        if capture:
            capture(monitor, "25-project-browser")
        monitor.keyboard(b"\r")
        monitor.wait_for("OPEN PROJECT")
        monitor.keyboard(b"\r")
    else:
        monitor.keyboard(filename + b"\r")
    monitor.wait_for(title)
    if capture:
        capture(monitor, "26-project-output")
    monitor.keyboard(output + b"\r")


def verify_basic(products, folder, capture=None):
    disk = folder / "project-stand.d81"
    copyfile(products / "runtimepascal.d81", disk)
    working = b"(* KEEP THIS SOURCE OPEN *)\r" * 105
    write_seq(disk, folder, "working.pas", working)
    write_seq(disk, folder, "missing.rpa", b"someone.asm\r")
    write_seq(disk, folder, "overflow.rpa", b"largeh.asm\r" * 9)
    write_seq(disk, folder, "broken.rpa", b"broken.asm\r")
    write_seq(disk, folder, "broken.asm", b".module Broken\rjmp absent\r")

    def build_project(monitor, symbols):
        boot(monitor, symbols)
        disk_action(monitor, symbols, 0x89, b"A.PAS", "SOURCE LOADED")
        menu(monitor, b"B", b"B")
        monitor.wait_for("UNIT A", last_line=True)
        disk_action(monitor, symbols, 0x89, b"WORKING.PAS", "SOURCE LOADED")
        monitor.keyboard(b"\x05")
        monitor.wait_for("CTRL-A MENU")
        monitor.keyboard(b"XYZ")
        edited = working + b"XYZ\0"
        monitor.wait_state(symbols["source"], edited)
        fields = {"edit_length": 2, "edit_cursor": 2, "source_changed": 1, "source_filename": 12}
        saved = {field: monitor.memory(symbols[field], size) for field, size in fields.items()}
        assert saved["source_changed"] == b"\1"

        def verify_editor():
            assert monitor.memory(symbols["source"], len(edited)) == edited
            assert all(monitor.memory(symbols[field], size) == saved[field]
                       for field, size in fields.items())

        project(monitor, b"J", b"LARGE.RPA", "SAVE BASIC PRG", b"LARGE.PRG", browse=True, capture=capture)
        monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True, timeout=25)
        if capture:
            capture(monitor, "27-project-built")
        verify_editor()
        # Fail at manifest validation, module I/O and compilation. None of
        # these can publish an app or discard the unsaved editor contents.
        for manifest, message in ((b"OVERFLOW.RPA", "PROJECT NEEDS 1-8 FILENAMES"),
                                  (b"MISSING.RPA", "CANNOT READ PROJECT FILE SOMEONE.ASM"),
                                  (b"BROKEN.RPA", "ASSEMBLY ERROR IN BROKEN.ASM")):
            project(monitor, b"J", manifest, "SAVE BASIC PRG", b"FAILED.PRG")
            monitor.wait_for(message, last_line=True)
            verify_editor()
        monitor.keyboard(b"\x86")
        monitor.wait_for("RESULT $0A", last_line=True)
        monitor.keyboard(b"\x05")
        monitor.wait_for("CTRL-A MENU")
        verify_editor()

    layout = symbols_for(products / "runtimepascal.prg")
    run_monitor(disk, None, layout, build_project, reu_kib=256, vice_args=FAST_DRIVE)
    prg = folder / "built.prg"
    disk_command(disk, "-read", "large.prg,p", prg)
    data = prg.read_bytes()
    main_start = 0x1100 - 0x0801 + 2
    assert data.startswith(BASIC)
    assert data[main_start:main_start+7] == bytes.fromhex("20 00 b1 20 d2 ff 60")
    assert len(data) == main_start + 44 * 1024
    assert data[main_start+40*1024:][:3] == bytes.fromhex("a9 2a 60")
    boot_prg = assemble(folder, "boot", BOOT_APP)
    done = symbols_for(boot_prg)["done"]
    screen = folder / "screen"
    run_vice(folder, [f'load "{prg}" 0', f'load "{boot_prg}" 0', f'break {done:04x}',
                      'g 0200', f'bsave "{screen}" 0 0400 07e7'], "+reu")
    assert b"*" in screen.read_bytes()


def verify_readyos(products, folder):
    disk = folder / "project-host.d81"
    copyfile(products / "runtimepascal.d81", disk)
    files = list(sources(4096, 8))
    body = [files[0], *files[4:]]
    filenames = [f"part{index}.asm" for index in range(len(body))]
    for filename, text in zip(filenames, body):
        write_seq(disk, folder, filename, text.encode())
    write_seq(disk, folder, "eight.rpa", b"\r\n".join(name.encode() for name in filenames))
    original = assemble(folder, "target", TARGET, rp_app_hosted=1, replacement=0, image_size=0)
    disk_command(disk, "-write", original, "target")
    config = folder / "apps.cfg"
    disk_command(disk, "-read", "apps.cfg,s", config)
    content = config.read_bytes()
    assert b"LOAD_ALL_TO_REU=0" in content
    config.write_bytes(content.replace(b"LOAD_ALL_TO_REU=0", b"LOAD_ALL_TO_REU=1")
                       + b"8:TARGET:TARGET APP\rREPLACEABLE TEST APP\r")
    disk_command(disk, "-delete", "apps.cfg,s")
    disk_command(disk, "-write", config, "apps.cfg,s")

    image, state = expected_image(4096, 8)
    layout = symbols_for(products / "runtimepascal-readyos.prg")
    controller = symbols_for(products / "rpprjh")

    def host_project(monitor, symbols):
        boot(monitor, symbols)
        project(monitor, b"H", b"EIGHT.RPA", "SAVE READYOS PRG", b"EIGHT.PRG")
        monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True, timeout=25)
        monitor.wait_state(controller["rp_reu_slot_banks"], b"\xff")

        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x11\r")
        monitor.wait_for("OLD TARGET ACTIVE")
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\x91\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        project(monitor, b"S", b"EIGHT.RPA", "REPLACE READYOS APP", b"TARGET")
        monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True, timeout=25)
        monitor.wait_state(controller["rp_reu_slot_banks"], b"\xff")
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        for count, select in ((1, b"\x11\r"), (2, b"\r")):
            monitor.break_once(controller["rp_os_return"])
            monitor.keyboard(select)
            monitor.wait_state(0x111F, bytes([state[0] + count - 1, state[1], count]))
            assert monitor.memory(symbols["readyos_token"]) == b"\x02"
            monitor.wait_state(symbols["readyos_token"], b"\0")
            monitor.wait_for("READY OS")

    run_monitor(disk, None, layout, host_project, reu_kib=512, vice_args=FAST_DRIVE)
    prg = folder / "hosted.prg"
    disk_command(disk, "-read", "eight.prg,p", prg)
    assert prg.read_bytes()[258:] == image
    target = folder / "unmodified.prg"
    disk_command(disk, "-read", "target,p", target)
    assert target.read_bytes() == original.read_bytes()


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path, nargs="?", default=ROOT / "build/desktop")
    args = cli.parse_args()
    with TemporaryDirectory(prefix="rp-project-") as directory:
        verify_basic(args.products.resolve(), Path(directory))
    print("Desktop built 40 KiB + 4 KiB for BASIC and preserved unsaved source.", flush=True)
    with TemporaryDirectory(prefix="rp-project-") as directory:
        verify_readyos(args.products.resolve(), Path(directory))
    print("Desktop built eight 4 KiB modules for ReadyOS and installed and resumed the app.", flush=True)


if __name__ == "__main__":
    main()
