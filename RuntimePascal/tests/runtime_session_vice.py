"""Replay the A–D editor and DLL session on an existing signed D81."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shutil import copyfile
from struct import pack, unpack_from
from tempfile import TemporaryDirectory
from time import sleep
from zlib import compress, crc32

from acceptance_vice import build, enter, release, run
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for


UNITS = ("A", "B", "C", "D", "CHECKD")
PROFILES = {"standalone": ("standalone", 128), "bankless": ("readyos", 128),
            "backed": ("readyos", 1024)}


def select_slot(monitor, symbols, slot):
    selected = symbols["current_slot"]
    current = monitor.memory(selected)[0]
    while current != slot:
        current = (current + 1) % len(UNITS)
        monitor.keyboard(b"\x8c")
        monitor.wait_state(selected, bytes([current]))


def fingerprints(monitor, symbols):
    return tuple(zip(*(monitor.memory(symbols[name], len(UNITS))
                       for name in ("module_sum", "module_sum_hi"))))


def edit_increment(monitor, symbols, source, digit):
    offset = monitor.memory(symbols["edit_cursor"], 2)
    start = int.from_bytes(offset, "little") + 2
    assert source[start:start + 1] in (b"1", b"2")
    monitor.keyboard(b"\x1d" * 3 + b"\x14" + digit)
    expected = source[:start] + digit + source[start + 1:]
    monitor.wait_state(symbols["source"], expected)
    return expected


def capture_screen(monitor, path):
    # Capture a completed VIC-II frame through VICE's binary monitor.
    monitor.resume()
    sleep(0.12)
    frame = monitor.command(0x84, b"\x01\0")
    _, width, height, left, top, inner_width, inner_height, depth, size = unpack_from("<I6HBI", frame)
    assert depth == 8 and size == width * height
    palette_data = monitor.command(0x91, b"\x01")
    count, = unpack_from("<H", palette_data)
    assert len(palette_data) == 2 + 4 * count
    palette = b"".join(palette_data[i + 1:i + 4] for i in range(2, len(palette_data), 4))
    pixels = frame[-size:]
    x1, y1 = max(0, left - 16), max(0, top - 16)
    x2, y2 = min(width, left + inner_width + 16), min(height, top + inner_height + 16)
    scanlines = b"".join(b"\0" + pixels[y * width + x1:y * width + x2] for y in range(y1, y2))

    def chunk(tag, data):
        return pack(">I", len(data)) + tag + data + pack(">I", crc32(tag + data))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", x2 - x1, y2 - y1, 8, 3, 0, 0, 0))
                     + chunk(b"PLTE", palette) + chunk(b"IDAT", compress(scanlines)) + chunk(b"IEND", b""))


def replay(products, profile, standard, screenshots, demo_disk, reu_kib=None):
    host, reu = PROFILES[profile]
    reu = reu_kib or reu
    layout = symbols_for(products / host / "probe.prg")
    settings = dict(reu_kib=reu, vice_args=(f"-{standard}",))
    if screenshots:
        screenshots = screenshots / f"{profile}-{standard}"
        screenshots.mkdir(parents=True, exist_ok=True)

    def capture(monitor, name):
        if screenshots:
            capture_screen(monitor, screenshots / f"{name}.png")

    def live(monitor, symbols):
        enter(monitor, symbols)
        if host == "readyos":
            assert (monitor.memory(symbols["parser_helpers_bank"]) == b"\xff") == (profile == "bankless")
        for unit in UNITS:
            build(monitor, symbols, f"{unit}.PAS".encode())
        run(monitor, "40")
        original = fingerprints(monitor, symbols)

        # Edit the original provider in place and publish its unsaved source.
        disk_action(monitor, symbols, 0x89, b"D.PAS", "SOURCE LOADED")
        length = int.from_bytes(monitor.memory(symbols["edit_length"], 2), "little")
        source = monitor.memory(symbols["source"], length + 1)
        increment = source.lower().index(b"+ 1 end")
        monitor.keyboard(b"\x05\x13\x06+ 1 END\r")
        monitor.wait_state(symbols["edit_cursor"], increment.to_bytes(2, "little"))
        edited = edit_increment(monitor, symbols, source, b"2")
        capture(monitor, "01-edit-d")
        monitor.keyboard(b"\x85")
        monitor.wait_for("BUILT", last_line=True)
        assert monitor.memory(symbols["source"], len(edited)) == edited
        capture(monitor, "02-built-d")
        run(monitor, "21")
        changed = fingerprints(monitor, symbols)
        assert changed[3] != original[3]
        assert changed[:3] + changed[4:] == original[:3] + original[4:]

        # A malformed replacement must leave the registered graph intact.
        monitor.keyboard(b"\x13\x0e")
        monitor.wait_for("NOT FOUND", last_line=True)
        monitor.keyboard(b"\x06+ 2 END\r")
        monitor.wait_state(symbols["edit_cursor"], increment.to_bytes(2, "little"))
        edit_increment(monitor, symbols, edited, b")")
        monitor.keyboard(b"\x85")
        monitor.wait_for("ERROR $02", last_line=True)
        assert monitor.memory(symbols["last_error"]) == bytes([symbols["err_syntax"]])
        assert fingerprints(monitor, symbols) == changed
        capture(monitor, "03-rejected-d")
        run(monitor, "21")
        monitor.keyboard(b"\x03")

        for filename, result in ((b"D.PAS", "40"), (b"D2.PAS", "42")):
            build(monitor, symbols, filename)
            select_slot(monitor, symbols, 4)
            run(monitor, result)
            current = fingerprints(monitor, symbols)
            assert current[:3] + current[4:] == original[:3] + original[4:]
        release(monitor, symbols)
        run(monitor, "42")
        capture(monitor, "04-live-and-restored")

        if host == "readyos":
            monitor.keyboard(b"\x02")
            monitor.wait_for("READY OS")
            monitor.keyboard(b"\r")
            monitor.wait_for("RUNTIME PASCAL RESUMED")
            run(monitor, "42")

        for slot, unit in enumerate(UNITS):
            select_slot(monitor, symbols, slot)
            disk_action(monitor, symbols, symbols["key_save_dll"], f"{unit}.RPD".encode(), "DLL SAVED")
        # Read the final save through the emulated drive before detaching it.
        disk_action(monitor, symbols, symbols["key_load_library"], b"CHECKD.RPD", "DLL LOADED")
        assert monitor.memory(symbols["module_count"]) == bytes([len(UNITS)])

    def cold(monitor, symbols):
        enter(monitor, symbols)
        assert monitor.memory(symbols["module_count"]) == b"\0"
        disk_action(monitor, symbols, symbols["key_load_library"], b"CHECKD.RPD", "DLL LOADED")
        assert monitor.memory(symbols["module_count"]) == bytes([len(UNITS)])
        names = monitor.memory(symbols["module_names"], 8 * len(UNITS))
        assert {names[index:index + 8].rstrip(b"\0").upper() for index in range(0, len(names), 8)} == {
            unit.encode() for unit in UNITS
        }
        run(monitor, "42")
        capture(monitor, "05-cold-library")

    live.__name__ = f"runtime_session_live_{profile}_{standard}"
    cold.__name__ = f"runtime_session_cold_{profile}_{standard}"
    with TemporaryDirectory(prefix="rp-runtime-session-") as directory:
        disk = Path(directory) / "session.d81"
        source_free = Path(directory) / "source-free.d81"
        copyfile(products / "runtimepascal.d81", disk)
        run_monitor(disk, None, layout, live, **settings)
        copyfile(disk, source_free)
        for stem in (*UNITS, "D2"):
            disk_command(source_free, "-delete", f"{stem.lower()}.pas,s")
        run_monitor(source_free, None, layout, cold, **settings)
        if demo_disk:
            demo_disk.parent.mkdir(parents=True, exist_ok=True)
            copyfile(disk, demo_disk)
    print(f"{profile} {standard.upper()}: edited and rebuilt D, rejected malformed replacement, "
          "restored live caller from REU and loaded all five saved DLLs without sources.", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path, nargs="?", default=ROOT / "build/release")
    cli.add_argument("--profile", choices=PROFILES, action="append")
    cli.add_argument("--reu-kib", type=int)
    cli.add_argument("--standard", choices=("pal", "ntsc"), action="append")
    cli.add_argument("--screens", type=Path)
    cli.add_argument("--demo-disk", type=Path, help="save the first profile's demo sources and compiled DLLs")
    args = cli.parse_args()
    if args.demo_disk and args.demo_disk.resolve() == (args.products / "runtimepascal.d81").resolve():
        cli.error("The demo disk path must differ from the source D81")
    matrix = [(profile, standard) for standard in (args.standard or ("pal", "ntsc"))
              for profile in (args.profile or PROFILES)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(replay, args.products, profile, standard, args.screens,
                            args.demo_disk if index == 0 else None, args.reu_kib)
                for index, (profile, standard) in enumerate(matrix)]
        for job in jobs:
            job.result()
