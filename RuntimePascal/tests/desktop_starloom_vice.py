"""Build Star Loom and verify its ReadyOS bitmap and IRQ lifecycle."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from applib_vice import FAST_DRIVE
from desktop_project_vice import project
from desktop_vice import ROOT, boot
from readyos_vice import run_monitor, symbols_for


def bitmap_mode(monitor):
    deadline = monotonic() + 45
    while not monitor.memory(0xD011)[0] & 0x20:
        if monotonic() >= deadline:
            raise AssertionError(f"Star Loom never entered bitmap mode\n{monitor.screen()}")
        monitor.resume()
        sleep(0.1)


def verify(products, folder, vice_args):
    disk = folder / "starloom.d81"
    copyfile(products / "runtimepascal.d81", disk)
    symbols = symbols_for(products / "runtimepascal-readyos.prg")

    def lifecycle(monitor, layout):
        boot(monitor, layout)
        project(monitor, b"H", b"STARLOOM.RPA", "SAVE READYOS PRG", b"STARLOOM.PRG")
        monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True)
        project(monitor, b"S", b"STARLOOM.RPA", "INSTALL READYOS APP", b"STARLOOM")
        monitor.wait_for("PROJECT BUILD COMPLETE", last_line=True)

        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.wait_for("STARLOOM")
        monitor.keyboard(b"\x11\r")
        states = []
        for cycle in range(3):
            bitmap_mode(monitor)
            assert monitor.memory(layout["readyos_token"]) == b"\x02"
            assert monitor.memory(0xD01A)[0] & 1
            vector = monitor.memory(0x0314, 2)
            assert 0x1100 <= int.from_bytes(vector, "little") < 0x4000
            bitmap = monitor.memory(0xA000, 8000)
            assert len(set(bitmap)) > 20
            states.append(bitmap)

            monitor.keyboard(b"\x02")
            monitor.wait_for("READY OS")
            assert not monitor.memory(0xD011)[0] & 0x20
            assert not monitor.memory(0xD01A)[0] & 1
            assert monitor.memory(0x0314, 2) != vector
            if cycle < 2:
                monitor.keyboard(b"\r")

        first, second, third = states
        hud_bytes = 3 * 320
        assert first[hud_bytes:] == second[hud_bytes:] == third[hud_bytes:]
        assert len({bitmap[:hud_bytes] for bitmap in states}) == 3

    run_monitor(disk, None, symbols, lifecycle, reu_kib=1024, vice_args=vice_args)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, nargs="?", default=ROOT / "build/desktop")
    args = parser.parse_args()
    for model in ("-pal", "-ntsc"):
        with TemporaryDirectory(prefix="rp-starloom-") as scratch:
            verify(args.products.resolve(), Path(scratch), (*FAST_DRIVE, model))
        print(f"Star Loom {model[1:].upper()}: REU bitmap, counters and IRQ survived two resumes.")


if __name__ == "__main__":
    main()
