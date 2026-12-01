"""Compile source and export both app formats from the desktop Build menu."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from appimage_export_vice import assemble
from appimage_install_vice import TARGET
from appimage_pascal_vice import DEFAULT_DISK, SOURCE, verify_app_prgs
from desktop_vice import ROOT, boot, menu
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


def export(monitor, command, title, filename):
    menu(monitor, b"B")
    monitor.wait_for("EXPORT READYOS PRG")
    monitor.keyboard(command)
    monitor.wait_for(title)
    monitor.keyboard(filename + b"\r")


def desktop_export_app(monitor, symbols):
    boot(monitor, symbols)
    disk_action(monitor, symbols, 0x89, b"OUTAPP.PAS", "SOURCE LOADED")
    menu(monitor, b"B", b"B")
    monitor.wait_for("UNIT OUTAPP", last_line=True)

    export(monitor, b"P", "SAVE BASIC PRG", b"OUTBASIC.PRG")
    monitor.wait_for("APP PRG SAVED", last_line=True)
    export(monitor, b"R", "SAVE READYOS PRG", b"OUTREADY.PRG")
    monitor.wait_for("APP PRG SAVED", last_line=True)
    export(monitor, b"R", "SAVE READYOS PRG", b"OUTREADY.PRG")
    monitor.wait_for("APP FILE EXISTS", last_line=True)

    # The app export must leave the selected cached module usable afterward.
    monitor.keyboard(b"\x06")
    monitor.wait_for("EXPORT (STOP CANCELS):", last_line=True)
    monitor.keyboard(b"MAIN\r")
    monitor.wait_for("RESULT $1235", last_line=True)


def verify_desktop_install(products, folder):
    disk = folder / "install.d81"
    copyfile(products / "runtimepascal.d81", disk)
    target = assemble(folder, "target", TARGET, rp_app_hosted=1, replacement=0, image_size=0)
    disk_command(disk, "-write", target, "target")
    config = folder / "apps.cfg"
    disk_command(disk, "-read", "apps.cfg,s", config)
    content = config.read_bytes()
    assert b"LOAD_ALL_TO_REU=0" in content
    config.write_bytes(content.replace(b"LOAD_ALL_TO_REU=0", b"LOAD_ALL_TO_REU=1")
                       + b"8:TARGET:TARGET APP\rREPLACEABLE TEST APP\r")
    disk_command(disk, "-delete", "apps.cfg,s")
    disk_command(disk, "-write", config, "apps.cfg,s")
    for filename, source in (("outapp.pas", SOURCE),
                             ("outapp2.pas", SOURCE.replace(b"State := 255", b"State := 511"))):
        local = folder / filename
        local.write_bytes(source.rstrip(b"\0"))
        disk_command(disk, "-write", local, filename + ",s")
    layout = symbols_for(products / "runtimepascal-readyos.prg")
    exporter = symbols_for(products / "rpexph")
    original = symbols_for(target)

    def replace_launcher_slot(monitor, symbols):
        def build_source(filename):
            disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
            menu(monitor, b"B", b"B")
            monitor.wait_for("UNIT OUTAPP", last_line=True)

        def leave_compiler():
            monitor.keyboard(b"\x02")
            monitor.wait_for("READY OS")
            monitor.wait_state(symbols["readyos_token"], b"\0")

        def back_to_compiler():
            monitor.keyboard(b"\x91\r")
            monitor.wait_for("RUNTIME PASCAL RESUMED")

        def run_replacement(state, select_target):
            monitor.break_once(exporter["rp_os_return"])
            monitor.keyboard(b"\x11\r" if select_target else b"\r")
            monitor.wait_state(exporter["rp_image_legacy_state"], state.to_bytes(2, "little"))
            monitor.wait_state(exporter["rp_image_legacy_cookie"], b"\xa7\x58")
            assert monitor.memory(symbols["readyos_token"]) == b"\x02"
            monitor.wait_state(symbols["readyos_token"], b"\0")
            monitor.wait_for("READY OS")

        boot(monitor, symbols)
        build_source(b"OUTAPP.PAS")
        leave_compiler()
        monitor.keyboard(b"\x11\r")
        monitor.wait_for("OLD TARGET ACTIVE")
        monitor.wait_state(original["target_result"], b"\x11")
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        back_to_compiler()

        export(monitor, b"I", "REPLACE READYOS APP", b"UNKNOWN")
        monitor.wait_for("NEED A UNIQUE LOADED APP SLOT", last_line=True)
        export(monitor, b"I", "REPLACE READYOS APP", b"TARGET")
        monitor.wait_for("READYOS APP INSTALLED", last_line=True)
        first_bank = monitor.memory(exporter["rp_image_old_bank"])
        assert monitor.memory(exporter["rp_image_new_bank"]) != first_bank
        leave_compiler()
        run_replacement(256, select_target=True)
        run_replacement(259, select_target=False)
        back_to_compiler()

        build_source(b"OUTAPP2.PAS")
        export(monitor, b"I", "REPLACE READYOS APP", b"TARGET")
        monitor.wait_for("READYOS APP INSTALLED", last_line=True)
        monitor.wait_state(exporter["rp_image_new_bank"], first_bank)
        leave_compiler()
        run_replacement(512, select_target=True)
        run_replacement(515, select_target=False)

    run_monitor(disk, None, layout, replace_launcher_slot, reu_kib=512,
                vice_args=("-pal", "+drive8truedrive", "-trapdevice8"))
    disk_copy = folder / "original-on-disk.prg"
    disk_command(disk, "-read", "target", disk_copy)
    assert disk_copy.read_bytes() == target.read_bytes()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, nargs="?", default=ROOT / "build/desktop")
    parser.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    args = parser.parse_args()
    products = args.products.resolve()
    outputs = []
    for stem in ("runtimepascal", "runtimepascal-readyos"):
        with TemporaryDirectory(prefix="rp-desktop-app-") as temporary:
            folder = Path(temporary)
            disk = folder / "desktop.d81"
            copyfile(products / "runtimepascal.d81", disk)
            src_file = folder / "outapp.pas"
            src_file.write_bytes(SOURCE.rstrip(b"\0"))
            disk_command(disk, "-write", src_file, "outapp.pas,s")
            layout = symbols_for(products / (stem + ".prg"))
            run_monitor(disk, None, layout, desktop_export_app, reu_kib=128,
                        vice_args=("-pal", "+drive8truedrive", "-trapdevice8"))
            basic, hosted = folder / "outbasic.prg", folder / "outready.prg"
            for image in (basic, hosted):
                disk_command(disk, "-read", image.name, image)
            outputs.append((basic.read_bytes(), hosted.read_bytes()))
        print(f"{stem}: exported both app PRGs from the Build menu.", flush=True)
    assert outputs[0] == outputs[1]
    with TemporaryDirectory(prefix="rp-desktop-app-boot-") as temporary:
        folder = Path(temporary)
        basic, hosted = folder / "basic.prg", folder / "hosted.prg"
        basic.write_bytes(outputs[0][0])
        hosted.write_bytes(outputs[0][1])
        verify_app_prgs(basic, hosted, symbols_for(products / "rpexph"), folder,
                        args.readyos_base.resolve())
    print("Desktop PRGs booted independently in BASIC and ReadyOS.")
    with TemporaryDirectory(prefix="rp-desktop-install-") as temporary:
        verify_desktop_install(products, Path(temporary))
    print("ReadyOS Build installed two versions in the same launcher slot and resumed both.")


if __name__ == "__main__":
    main()
