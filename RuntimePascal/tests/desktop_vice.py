"""Drive the native desktop menu on a packaged standalone or ReadyOS disk."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from readyos_vice import ROOT, disk_command, run_monitor, symbols_for


PROFILES = {
    "standalone": ("runtimepascal", 128),
    "readyos": ("runtimepascal-readyos", 128),
    "readyos-backed": ("runtimepascal-readyos", 1024),
}


def boot(monitor, symbols):
    program = b"PREBOOT" if "readyos_token" in symbols else b"RPSTAND"
    monitor.wait_for("READY.")
    monitor.keyboard(b'LOAD"' + program + b'",8\r')
    monitor.wait_for("LOADING")
    monitor.wait_for("READY.")
    monitor.keyboard(b"RUN\r")
    monitor.wait_for("CTRL-A")


def menu(monitor, *keys):
    monitor.keyboard(b"\x01")
    monitor.wait_for("FILE  EDIT  BUILD  RUN  UNIT  SESSION")
    assert monitor.screen().splitlines()[0].strip() == "FILE  EDIT  BUILD  RUN  UNIT  SESSION"
    for key in keys:
        monitor.keyboard(key)


def check_frame(monitor, left, width, rows):
    top = 0x400 + 40 + left
    bottom = 0x400 + 40 * rows + left
    monitor.wait_state(top, b"\x70" + b"\x40" * (width - 2) + b"\x6e")
    monitor.wait_state(bottom, b"\x6d" + b"\x40" * (width - 2) + b"\x7d")
    assert monitor.memory(top + 40) == b"\x5d"
    assert monitor.memory(top + 40 + width - 1) == b"\x5d"
    assert [value & 15 for value in monitor.memory(top + 0xd400, width)] == [14] * width


def workflow(monitor, symbols):
    boot(monitor, symbols)

    before = monitor.memory(0x400, 480)
    menu(monitor, b"F")
    monitor.wait_for("SAVE AS")
    check_frame(monitor, 0, 25, 7)
    monitor.keyboard(b"\x03")
    monitor.wait_state(0x400, before)

    menu(monitor, b"F")
    monitor.wait_for("OPEN SOURCE")
    monitor.keyboard(b"O")
    monitor.wait_for("OPEN PASCAL SOURCE")
    check_frame(monitor, 0, 40, 8)
    monitor.keyboard(b"\x85")
    monitor.wait_for("RETURN: USE NAME")
    monitor.wait_for("A.PAS")
    check_frame(monitor, 0, 40, 11)
    monitor.keyboard(b"\x11" * 5)
    monitor.wait_for("VARIABLES.PAS")
    monitor.keyboard(b"\x91")
    monitor.wait_for("A.PAS")
    monitor.keyboard(b"\x91" * 4)
    monitor.keyboard(b"\r")
    monitor.wait_for("OPEN PASCAL SOURCE")
    monitor.keyboard(b"\r")
    monitor.wait_for("SOURCE LOADED", last_line=True)

    # The direct F2 shortcut still works with the original prompt.
    monitor.keyboard(b"\x89")
    monitor.wait_for("NAME (STOP CANCELS):", last_line=True)
    monitor.keyboard(b"\x03")
    monitor.wait_state(symbols["source_action"], b"\0")

    menu(monitor, b"F")
    monitor.wait_for("SAVE AS")
    # Down moves to Save As. Return must dispatch the regular F4 action.
    monitor.keyboard(b"\x11\r")
    monitor.wait_for("SAVE SOURCE AS")
    monitor.keyboard(b"\x03")
    monitor.wait_state(symbols["source_action"], b"\0")
    menu(monitor, b"F", b"A")
    monitor.wait_for("SAVE SOURCE AS")
    monitor.keyboard(b"EDITMENUX\x14")
    monitor.keyboard(b".PAS\r")
    monitor.wait_for("SOURCE SAVED", last_line=True)

    menu(monitor, b"B")
    monitor.wait_for("BUILD UNIT")
    monitor.keyboard(b"B")
    monitor.wait_for("UNIT A", last_line=True)

    menu(monitor, b"R")
    monitor.wait_for("RUN SELECTED")
    monitor.keyboard(b"R")
    monitor.wait_for("RESULT $0A", last_line=True)

    # Direct command keys continue to use the same shell handlers.
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED", last_line=True)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0A", last_line=True)

    monitor.keyboard(b"\x05")
    monitor.wait_for("CTRL-A MENU")
    monitor.wait_for("PAGE  STOP RETURNS")
    position = monitor.memory(symbols["edit_cursor"], 2)
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT")
    monitor.wait_state(symbols["edit_cursor"], position)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0A")
    monitor.wait_state(symbols["edit_cursor"], position)

    menu(monitor, b"E")
    monitor.wait_for("GO TO ERROR")
    monitor.keyboard(b"E")
    monitor.wait_for("PAGE  STOP RETURNS")
    monitor.keyboard(b"\x03")

    if "readyos_token" in symbols:
        menu(monitor, b"S")
        monitor.wait_for("LAUNCHER")
        monitor.keyboard(b"L")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        menu(monitor, b"R")
        monitor.wait_for("RUN EXPORT")
        monitor.keyboard(b"\x03")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", nargs="?", type=Path, default=ROOT / "build/desktop")
    cli.add_argument("--profile", choices=PROFILES, action="append")
    args = cli.parse_args()
    products = args.products.resolve()
    for profile in args.profile or PROFILES:
        stem, reu_kib = PROFILES[profile]
        symbols = symbols_for(products / (stem + ".prg"))
        with TemporaryDirectory(prefix="rp-desktop-") as temporary:
            disk = Path(temporary) / "desktop.d81"
            copyfile(products / "runtimepascal.d81", disk)
            run_monitor(disk, None, symbols, workflow, reu_kib=reu_kib,
                        vice_args=("-pal", "+drive8truedrive", "-trapdevice8"))
            saved = Path(temporary) / "editmenu.pas"
            disk_command(disk, "-read", "editmenu.pas,s", saved)
            assert saved.read_bytes() == (ROOT / "examples/a.pas").read_bytes().replace(b"\n", b"\r")
        print(f"Desktop menu and source dialogs passed on {profile}.", flush=True)


if __name__ == "__main__":
    main()
