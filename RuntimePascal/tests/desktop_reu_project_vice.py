"""Link the bundled REU library on each host and use it after export."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from appimage_export_vice import assemble, run_vice
from appimage_pascal_vice import BOOT
from applib_vice import DEFAULT_DISK, FAST_DRIVE, basic_run, package
from desktop_project_vice import project, write_seq
from desktop_vice import ROOT, boot
from readyos_vice import disk_command, run_monitor, symbols_for


LARGE = b""".module LargeReu
.export Main
Main:
    jsr AppReu.Init
    bcs Store
    jsr Helper.Mark
Store:
    sta Result
    rts
Result:
    .byte $ff
    .fill $9ff3, 0
""".replace(b"\n", b"\r")


def build(products, folder, hosted):
    disk = folder / "build.d81"
    copyfile(products / "runtimepascal.d81", disk)
    auxiliary = [f"extra{index}.asm" for index in range(6)]
    for index, name in enumerate(auxiliary):
        write_seq(disk, folder, name, f".module Extra{index}\rrts\r".encode())
    manifest = "\r".join(("reudemo.asm", "reucode.pas", *auxiliary, "@reu"))
    write_seq(disk, folder, "eightreu.rpa", manifest.encode())
    if hosted:
        write_seq(disk, folder, "largereu.asm", LARGE)
        write_seq(disk, folder, "largereu.rpa", b"largereu.asm\rlargeh.asm\r@REU\r")
    layout = symbols_for(products / ("runtimepascal-readyos.prg" if hosted else "runtimepascal.prg"))

    def build_reu_apps(monitor, symbols):
        boot(monitor, symbols)
        for command, title, name in ((b"J", "SAVE BASIC PRG", b"REUBASIC.PRG"),
                                     (b"H", "SAVE READYOS PRG", b"REUHOST.PRG")):
            project(monitor, command, b"EIGHTREU.RPA", title, name)
            monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True)
        if hosted:
            project(monitor, b"H", b"LARGEREU.RPA", "SAVE READYOS PRG", b"REULARGE.PRG")
            monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True)

    run_monitor(disk, None, layout, build_reu_apps, reu_kib=512, vice_args=FAST_DRIVE)
    basic, native = folder / "basic.prg", folder / "readyos.prg"
    disk_command(disk, "-read", "reubasic.prg,p", basic)
    disk_command(disk, "-read", "reuhost.prg,p", native)
    if hosted:
        large = folder / "large.prg"
        disk_command(disk, "-read", "reularge.prg,p", large)
        assert 0xB500 < len(large.read_bytes()) - 2 <= 0xB600
    return basic, native


def verify(products, folder, base):
    basic_host, readyos_host = folder / "basic-host", folder / "readyos-host"
    basic_host.mkdir()
    readyos_host.mkdir()
    basic, native = build(products, basic_host, False)
    other_basic, other_native = build(products, readyos_host, True)
    assert basic.read_bytes() == other_basic.read_bytes()
    assert native.read_bytes() == other_native.read_bytes()

    harness = assemble(folder, "boot", BOOT)
    done = symbols_for(harness)["done"]
    result = folder / "result"
    commands = [f'load "{basic}" 0', f'load "{harness}" 0', f'break {done:04x}',
                'g 0200', f'bsave "{result}" 0 02a7 02a8']
    run_vice(folder, commands, "-reu", "-reusize", "128")
    assert result.read_bytes() == b"\x2a\0"
    run_vice(folder, commands, "+reu")
    assert result.read_bytes() == b"\x01\x01"

    symbols = symbols_for(products / "rpprjh")
    image = native.read_bytes()

    def operand(address, opcode):
        start = address - 0x1000 + 2
        assert image[start] == opcode
        return int.from_bytes(image[start+1:start+3], "little")

    main = operand(symbols["rp_wide_main_jump"], 0x4C)
    store = operand(main + 8, 0x4C)
    state = operand(store, 0x8D)
    disk = package(base, folder, native, basic)

    def owns_reu_across_suspend(monitor, symbols):
        monitor.break_once(symbols["rp_os_return"])
        basic_run(monitor, b"PREBOOT")
        monitor.wait_state(state, b"\x2a\x00", timeout=25)
        token = monitor.memory(symbols["rp_os_token"])
        assert token != b"\0"
        monitor.wait_state(symbols["rp_os_token"], b"\0")
        monitor.wait_for("READY OS")
        monitor.break_once(symbols["rp_os_return"])
        monitor.keyboard(b"\r")
        # Resume fetched the same byte, released the bank and then saw $105.
        monitor.wait_state(state, b"\x05\x01")
        assert monitor.memory(symbols["rp_os_token"]) == token

    run_monitor(disk, None, symbols, owns_reu_across_suspend, reu_kib=256, vice_args=FAST_DRIVE)

    large_folder = folder / "large-app"
    large_folder.mkdir()
    large = package(base, large_folder, readyos_host / "large.prg", basic)

    def uses_library_after_44_kib(monitor, symbols):
        monitor.break_once(symbols["rp_os_return"])
        basic_run(monitor, b"PREBOOT")
        monitor.wait_state(0x110C, b"\x2a", timeout=25)
        assert monitor.memory(symbols["rp_os_token"]) != b"\0"

    run_monitor(large, None, symbols, uses_library_after_44_kib, reu_kib=256, vice_args=FAST_DRIVE)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, nargs="?", default=ROOT / "build/desktop")
    parser.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-reu-project-") as directory:
        verify(args.products.resolve(), Path(directory), args.readyos_base.resolve())
    print("Desktop REU projects transferred data in BASIC and retained and released it in ReadyOS.")


if __name__ == "__main__":
    main()
