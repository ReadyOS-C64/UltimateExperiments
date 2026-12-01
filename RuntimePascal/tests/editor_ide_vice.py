"""Check row-local editing, scrolling, and color RAM on a running C64."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from desktop_vice import boot, check_frame, menu
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for


SCREEN = 0x0428
COLOR_DELTA = 0xD400
LEFT, RIGHT, UP, DOWN = b"\x9d", b"\x1d", b"\x91", b"\x11"
PAGE_UP, PAGE_DOWN = b"\x08", b"\x0a"

PASCAL_ROWS = [
    b"unit Viewport;",
    b"begin",
    b"  Exit(42); {'quote'}",
    b" (* many lines",
    b" in this comment *)",
    b"  name := 'hello';",
    b"A" * 85,
    *(b"ROW %02d SAMPLE TEXT" % line for line in range(1, 49)),
]
ASSEMBLY_ROWS = [b"assembly unit Demo;", b"  lda #$2a ; note", b"  .byte 'A'"]
RAW_ROWS = [b"Entry:", *ASSEMBLY_ROWS[1:]]
MANIFEST_ROWS = [b"rawtest.asm", b"@REU"]


def source_text(rows):
    return b"\r".join(rows) + b"\r"


def wrapped_offsets(rows):
    offsets, offset = [], 0
    for line in rows:
        offsets.extend(offset + column for column in range(0, len(line) + 1, 40))
        offset += len(line) + 1
    return offsets


def workflow(monitor, symbols):
    text = source_text(PASCAL_ROWS)
    offsets = wrapped_offsets(PASCAL_ROWS)

    def word(name, value):
        monitor.wait_state(symbols[name], value.to_bytes(2, "little"))

    def caret(row, offset):
        word("edit_cursor", offset)
        footer = bytes(ord(ch) if ch.isdigit() else ord(ch) - 64 for ch in f"{offset:04X}")
        monitor.wait_state(0x07C0, footer)
        monitor.wait_state(symbols["caret_row"], bytes([row]))

    def colors(row, column, count):
        start = SCREEN + COLOR_DELTA + 40 * row + column
        return [value & 15 for value in monitor.memory(start, count)]

    def mark_cell(row, column):
        cell = SCREEN + 40 * row + column
        monitor.write_memory(cell, b"\x1a")
        monitor.write_memory(cell + COLOR_DELTA, b"\x0f")
        return cell

    def check_mark(cell):
        assert monitor.memory(cell) == b"\x1a"
        assert monitor.memory(cell + COLOR_DELTA)[0] & 15 == 15

    def open_fixture(name):
        disk_action(monitor, symbols, 0x89, name, "SOURCE LOADED")
        monitor.keyboard(b"\x05\x13")
        monitor.wait_for("RUNTIME PASCAL")
        monitor.wait_for("STOP RETURNS")
        caret(0, 0)

    boot(monitor, symbols)
    open_fixture(b"VIEWPORT.PAS")
    assert "CTRL-A MENU" in monitor.screen().splitlines()[0]
    assert colors(0, 0, 4) == [3] * 4
    assert colors(2, 7, 2) == [14] * 2
    assert colors(3, 1, 5) == colors(4, 0, 5) == [13] * 5
    assert colors(5, 10, 7) == [7] * 7

    # The pull-down covers this mark. Escape restores the marked cells
    # and the live editor, with no viewport repaint on re-entry.
    inside_menu = mark_cell(3, 22)
    screen = monitor.memory(0x0400, 1000)
    color_ram = bytes(value & 15 for value in monitor.memory(0xD800, 1000))
    menu(monitor, b"B")
    monitor.wait_for("PROJECT TO BASIC")
    check_frame(monitor, 12, 25, 9 if "readyos_token" in symbols else 7)
    assert monitor.memory(SCREEN, 4) == screen[40:44]
    assert colors(0, 0, 4) == [3] * 4
    monitor.keyboard(b"\x1b" + RIGHT)
    caret(0, 1)
    check_mark(inside_menu)
    monitor.keyboard(LEFT)
    caret(0, 0)
    assert monitor.memory(0x0400, 1000) == screen
    assert bytes(value & 15 for value in monitor.memory(0xD800, 1000)) == color_ram

    unchanged = mark_cell(9, 35)
    monitor.keyboard(b"\x06EXIT\r")
    caret(2, offsets[2] + 2)
    check_mark(unchanged)
    monitor.keyboard(b"\x13")
    caret(0, 0)
    check_mark(unchanged)

    # A one-cell edit changes its row. Distant rows keep their
    # actual glyphs and colors, including a visible test sentinel.
    monitor.keyboard(b" ")
    caret(0, 1)
    assert monitor.memory(symbols["source"], len(text) + 2) == b" " + text + b"\0"
    check_mark(unchanged)
    monitor.keyboard(b"\x14")
    caret(0, 0)
    assert monitor.memory(symbols["source"], len(text) + 1) == text + b"\0"
    check_mark(unchanged)

    monitor.keyboard(DOWN * 3 + RIGHT * 3)
    caret(3, offsets[3] + 3)
    monitor.keyboard(b"\x14")          # Remove the opening comment's *.
    caret(3, offsets[3] + 2)
    assert colors(4, 0, 5) == [1] * 5
    check_mark(unchanged)
    monitor.keyboard(b"*")
    caret(3, offsets[3] + 3)
    assert colors(4, 0, 5) == [13] * 5
    check_mark(unchanged)

    monitor.keyboard(b"\x13" + DOWN * 6 + RIGHT * 39)
    caret(6, offsets[6] + 39)
    unchanged = mark_cell(9, 35)
    monitor.keyboard(b" ")
    caret(7, offsets[7])
    check_mark(unchanged)
    monitor.keyboard(b"\x14")
    caret(6, offsets[6] + 39)
    check_mark(unchanged)
    assert monitor.memory(symbols["source"], len(text) + 1) == text + b"\0"

    # Crossing already visible wraps moves the caret without painting
    # the screen. A viewport-edge move copies existing rows exactly.
    monitor.keyboard(RIGHT)
    caret(7, offsets[7])
    check_mark(unchanged)
    monitor.keyboard(LEFT)
    caret(6, offsets[7] - 1)
    check_mark(unchanged)
    monitor.keyboard(b"\x13" + DOWN * 21)
    caret(21, offsets[21])
    unchanged = mark_cell(9, 35)
    monitor.keyboard(DOWN)
    caret(21, offsets[22])
    word("top_offset", offsets[1])
    check_mark(unchanged - 40)
    monitor.keyboard(UP * 21)
    caret(0, offsets[1])
    monitor.keyboard(UP)
    caret(0, 0)
    word("top_offset", 0)
    check_mark(unchanged)

    monitor.keyboard(PAGE_DOWN)
    caret(0, offsets[22])
    word("top_offset", offsets[22])
    monitor.keyboard(PAGE_UP)
    caret(0, 0)
    word("top_offset", 0)

    monitor.keyboard(DOWN * 21)
    caret(21, offsets[21])
    unchanged = mark_cell(9, 35)
    monitor.keyboard(b"\r")
    caret(21, offsets[21] + 1)
    word("top_offset", offsets[1])
    check_mark(unchanged - 40)

    monitor.keyboard(b"\x03")
    open_fixture(b"EDITASM.PAS")
    assert colors(1, 2, 3) == [3] * 3
    assert colors(1, 7, 3) == [14] * 3
    assert colors(1, 11, 6) == [13] * 6
    assert colors(2, 2, 5) == [3] * 5
    assert colors(2, 8, 3) == [7] * 3
    unchanged = mark_cell(9, 35)
    monitor.keyboard(b"\x93")
    caret(3, len(source_text(ASSEMBLY_ROWS)))
    check_mark(unchanged)

    def browse_source(name, rows, index=0):
        menu(monitor, b"F", b"O")
        monitor.wait_for("OPEN SOURCE FILE")
        monitor.keyboard(b"\x85")
        monitor.wait_for("RETURN: USE NAME")
        monitor.wait_for(name)
        monitor.keyboard(DOWN * index + b"\r")
        monitor.wait_for("OPEN SOURCE FILE")
        monitor.wait_for(name)
        monitor.keyboard(b"\r")
        monitor.wait_for("SOURCE LOADED", last_line=True)
        monitor.wait_state(symbols["source"], source_text(rows) + b"\0")

    monitor.keyboard(b"\x03")
    browse_source("RAWTEST.ASM", RAW_ROWS)
    monitor.keyboard(b"\x05\x13")
    monitor.wait_for("STOP RETURNS")
    assert colors(1, 2, 3) == [3] * 3
    assert colors(1, 11, 6) == [13] * 6
    monitor.keyboard(b"\x03")
    menu(monitor, b"F", b"A")
    monitor.wait_for("SAVE SOURCE AS")
    monitor.keyboard(b"RAWCOPY.ASM\r")
    monitor.wait_for("SOURCE SAVED", last_line=True)
    browse_source("RAWTEST.RPA", MANIFEST_ROWS, index=1)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, nargs="?", default=ROOT / "build/desktop")
    parser.add_argument("--host", choices=("standalone", "readyos"), default="standalone")
    parser.add_argument("--reu", type=int, default=128, help="REU capacity in KiB")
    args = parser.parse_args()
    products = args.products.resolve()
    stem = "runtimepascal-readyos" if args.host == "readyos" else "runtimepascal"
    host = products / (stem + ".prg")
    overlay = products / ("rpedith" if args.host == "readyos" else "rpedit")
    with TemporaryDirectory(prefix="rp-ide-vice-") as temporary:
        folder = Path(temporary)
        disk = folder / "runtimepascal.d81"
        copyfile(products / disk.name, disk)
        # Use the first two source-directory entries for the browser fixture.
        for filename in ("a.pas", "b.pas"):
            disk_command(disk, "-delete", filename + ",s")
        for filename, rows in (("rawtest.asm", RAW_ROWS), ("rawtest.rpa", MANIFEST_ROWS),
                               ("viewport.pas", PASCAL_ROWS), ("editasm.pas", ASSEMBLY_ROWS)):
            source = folder / filename
            source.write_bytes(source_text(rows))
            disk_command(disk, "-write", source, filename + ",s")
        symbols = symbols_for(host) | symbols_for(overlay)
        workflow.__name__ = f"editor_ide_{args.host}_{args.reu}"
        run_monitor(disk, None, symbols, workflow, reu_kib=args.reu,
                    vice_args=("-pal", "+drive8truedrive", "-trapdevice8"))
        saved = folder / "rawcopy.asm"
        disk_command(disk, "-read", "rawcopy.asm,s", saved)
        assert saved.read_bytes() == source_text(RAW_ROWS)
    print(f"{args.host} {args.reu} KiB: incremental Edit, wrap, paging, and Pascal/Assembly color passed.")


if __name__ == "__main__":
    main()
