"""Compile source files from a disposable D64 through the emulated 1541."""

import os
import re
from pathlib import Path
import shutil
from struct import pack, unpack, unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from workshop_disk import BUILD, DRIVE_ARGS, PROMPT, compile_file, run_monitor, symbols_for
from runtime_session_vice import capture_screen


C1541 = os.environ.get("C1541", "c1541")
TOKENS = "moo mOo moO mOO Moo MOo MoO MOO OOO MMM OOM oom".split()
TOKEN_RUN = re.compile("(?:" + "|".join(TOKENS) + ")+")


def checkpoint(monitor, address, condition=None):
    flags = pack("<HHBBBB", address, address, 1, 1, 4, 0)
    result = monitor.command(0x12, flags, response=0x11)
    number, = unpack_from("<I", result)
    if condition:
        text = condition.encode("ascii")
        monitor.command(0x22, pack("<IB", number, len(text)) + text)
    return number


def wait_checkpoint(monitor, number, address):
    hit = False
    while True:
        start, version, size, event, error, _ = unpack("<BBIBBI", monitor.stream.read(12))
        body = monitor.stream.read(size)
        assert (start, version, error, len(body)) == (2, 2, 0, size)
        if event == 0x11 and unpack_from("<I", body)[0] == number and body[4]:
            hit = True
        if event == 0x62 and hit:
            assert unpack("<H", body)[0] == address
            return


def advance(monitor, address, *, condition=None, key=None):
    # Keep the breakpoint armed until the client observes the stop. A frame
    # can reach it while a monitor command is still receiving its reply.
    number = checkpoint(monitor, address, condition)
    if key is None:
        monitor.resume()
    else:
        monitor.keyboard(key)
    wait_checkpoint(monitor, number, address)
    monitor.command(0x13, pack("<I", number))


def verify_game(monitor, symbols, screenshot=None):
    cells = {"state": 5, "jump_remaining": 7, "next_column": 9, "fire_latch": 11, "fine": 13}
    tape = symbols["cow_tape"]
    # Match the game’s two generic raster writes by the requested scanline.
    frame = symbols["io_raster_write_done"]
    args = symbols["io_args"]
    split = f"@ram:${args:04x} == $7d"

    def at_frame(condition=None, key=None):
        match = split if condition is None else f"({split}) && ({condition})"
        advance(monitor, frame, condition=match, key=key)

    def value(name):
        return monitor.memory(tape + cells[name])[0]

    def match_byte(name, expected):
        return f"@ram:${tape + cells[name]:04x} == ${expected:02x}"

    sprite_x, sprite_y = 64, 198
    monitor.command(0xA2, pack("<HH", 1, 0xFF))  # Set the simulated port idle before boot finishes.
    at_frame()
    assert monitor.memory(0xD018)[0] & 0xFE == 0x14
    credits = ("GREETZ TO EVERYTHING64 DISCORD", "To the MOOHeads:", "VanessaE & Rad Restoration")
    for row, expected in enumerate(credits):
        screen_codes = bytes(ord(c) - 96 if c.islower() else ord(c) for c in expected)
        assert monitor.memory(0x0454 + 40 * row, len(expected)) == screen_codes
    assert "SPACE / FIRE TO HOP THE FENCE!" in monitor.screen(), monitor.screen()
    assert monitor.memory(0xD015) == b"\x03"
    assert monitor.memory(0xD000, 4) == bytes([sprite_x, sprite_y] * 2)
    pointers = monitor.memory(0x07F8, 2)
    assert pointers == b"\xfe\xff"
    ink, body = (monitor.memory(pointer * 64, 63) for pointer in pointers)
    assert any(ink) and any(body) and not any(a & b for a, b in zip(ink, body))
    initial_fence = monitor.memory(0x0720, 40)
    assert initial_fence.index(b"\x5b") == 33   # PETSCII ┼ in screen memory.
    assert monitor.memory(0x0590 + 6, 4) == bytes([0x55, 0x43, 0x43, 0x49])
    assert monitor.memory(0x0748, 40) == b"\x63" * 40

    # Space arrives through the KERNAL keyboard queue. Inspect the VIC after
    # the raster split, first during pixel movement and then at a tile wrap.
    advance(monitor, frame, condition=f"@ram:${args:04x} == $eb")
    assert monitor.memory(0xD018)[0] & 0xFE == 0x16
    at_frame(condition=match_byte("state", 1), key=b" ")
    for fine in (4, 2, 0, 6):
        assert value("fine") == fine
        assert monitor.memory(0xD016)[0] & 15 == fine
        coords = monitor.memory(0xD000, 4)
        assert coords[0] == coords[2] == sprite_x
        assert coords[1] == coords[3] < sprite_y, coords
        row = monitor.memory(0x0720, 40)
        if fine == 6:
            assert row[:-1] == initial_fence[1:]
            assert monitor.memory(0x04D2, 3) == b"001"
        else:
            assert row == initial_fence
            at_frame()

    # Jump a second time while the first fence approaches, then let the next
    # fence hit the cow. Only the VIC collision latch can trigger the crash.
    at_frame(condition=match_byte("next_column", 63))
    assert value("jump_remaining") == 0
    at_frame(condition=match_byte("jump_remaining", 31), key=b" ")
    if screenshot:
        bottom = f"@ram:${args:04x} == $eb"
        number = checkpoint(monitor, frame, f"({bottom}) && ({match_byte('jump_remaining', 16)})")
        capture_screen(monitor, screenshot)
        assert value("jump_remaining") == 16
        monitor.command(0x13, pack("<I", number))
    fence_cleared = match_byte("next_column", (40 + 31) % 64)
    crashed = match_byte("state", 2)
    at_frame(condition=f"({fence_cleared}) || ({crashed})")
    assert value("state") == 1, monitor.screen()
    assert monitor.memory(0x04D2, 3) == b"031"
    missed_second_fence = match_byte("next_column", (40 + 56) % 64)
    at_frame(condition=f"({crashed}) || ({missed_second_fence})")
    assert "BUMP!   SPACE / FIRE TO RETRY" in monitor.screen()
    crashed_score = monitor.memory(0x04D2, 3)
    assert 50 <= int(crashed_score) < 56, crashed_score
    at_frame()
    assert monitor.memory(0x04D2, 3) == crashed_score
    # Press and hold the simulated port 2 fire line, then release it.
    monitor.command(0xA2, pack("<HH", 1, 0xEF))
    at_frame(condition=match_byte("state", 1))
    assert monitor.memory(0x04D2, 3) == b"000"
    assert monitor.memory(0x0720, 40) == initial_fence
    assert value("fire_latch") == 1
    at_frame(condition=match_byte("jump_remaining", 0))
    at_frame()
    assert value("jump_remaining") == 0, "holding fire should not repeat the jump"
    monitor.command(0xA2, pack("<HH", 1, 0xFF))
    at_frame()
    assert value("fire_latch") == 0


def run_result(monitor):
    monitor.keyboard(b"Y")
    monitor.wait_for(PROMPT, last_line=True)
    return monitor.screen()


def exercise(monitor, _):
    # This VICE joystick device exposes physical line levels through the monitor.
    monitor.command(0xA2, pack("<HH", 1, 0xFF))
    monitor.wait_for("COW64 COMPILER")
    compile_file(monitor, "ONE.MOO", "FIRST")
    capture_screen(monitor, BUILD / "cow64-compiler.png")
    assert "1" in [line.strip() for line in run_result(monitor).splitlines()]
    compile_file(monitor, "COUNT.MOO", "COUNTDOWN")
    assert "\n3\n2\n1\n" in "\n".join(line.rstrip() for line in run_result(monitor).splitlines())
    compile_file(monitor, "INDIRECT.MOO", "INDIRECT")
    assert "7" in [line.strip() for line in run_result(monitor).splitlines()]

    compile_file(monitor, "COUNT.MOO", "FIRST", "63, FILE EXISTS")
    compile_file(monitor, "MISSING.MOO", "MISSING", "62, FILE NOT FOUND")
    compile_file(monitor, "BAD.MOO", "BAD", "ERROR: UNMATCHED LOOP")
    compile_file(monitor, "EMPTY.MOO", "EMPTY", "ERROR: NO COW INSTRUCTIONS")
    compile_file(monitor, "COUNT.MOO", "SAVED ONLY")
    monitor.keyboard(b"N")
    monitor.wait_for(PROMPT, last_line=True)

    console = symbols_for(BUILD / "target-0.bin")
    compile_file(monitor, "ECHO.MOO", "ECHO")
    advance(monitor, console["cow_char_in"], key=b"Y")
    monitor.keyboard(b"A\r")
    monitor.wait_for(PROMPT, last_line=True)
    assert "A A" in monitor.screen(), monitor.screen()

    compile_file(monitor, "BORDER.MOO", "COLORS")
    run_result(monitor)
    assert bytes(value & 15 for value in monitor.memory(0xD020, 2)) == b"\x07\x06"

    compile_file(monitor, "MEMORY.MOO", "MEMORY")
    assert "A" in [line.strip() for line in run_result(monitor).splitlines()]
    assert monitor.memory(0xC000, 2) == b"UU"
    assert monitor.memory(0xC0FE, 4) == b"ABCD"
    assert monitor.memory(0xC110, 2) == b"AB"
    assert monitor.memory(0xC114, 2) == b"CD"
    assert monitor.memory(0xC120) == b"\xc1"

    c64 = symbols_for(BUILD / "target-1.bin")
    compile_file(monitor, "KEY.MOO", "KEYBOARD")
    advance(monitor, c64["cow_read"], key=b"Y")
    # Z is the runtime's input, and appears after the run response.
    monitor.keyboard(b"Z")
    monitor.wait_for(PROMPT, last_line=True)
    assert "Z" in monitor.screen().split("LOAD AND RUN IT (Y/N)? Y")[-1]

    compile_file(monitor, "JOY.MOO", "JOYSTICK")
    advance(monitor, c64["io_read_joystick"], key=b"Y")
    monitor.command(0xA2, pack("<HH", 1, 0xEF))
    monitor.resume()
    monitor.wait_for(PROMPT, last_line=True)
    assert monitor.memory(0xD020)[0] & 15 == 5
    monitor.command(0xA2, pack("<HH", 1, 0xFF))

    compile_file(monitor, "PASTURE.MOO", "MY PASTURE")
    monitor.keyboard(b"Y")
    monitor.wait_for("SPACE / FIRE TO HOP THE FENCE!", timeout=20)
    verify_game(monitor, symbols_for(BUILD / "target-1.bin"))


def main():
    source = BUILD.parent / "examples" / "pasture.moo"
    for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith(";"):
            assert not any(word in line for word in TOKENS), f"{source.name}:{number}: COW token in comment"
        else:
            assert all(TOKEN_RUN.fullmatch(word) for word in line.split()), f"{source.name}:{number}: non-COW token"

    with TemporaryDirectory(prefix="cow64-vice-") as directory:
        tmp = Path(directory)
        disk = tmp / "test.d64"
        shutil.copyfile(BUILD / "cow64.d64", disk)
        files = {"bad.moo": b"MOO MoO\n", "empty.moo": b"; Empty test source\n",
                 "indirect.moo": b"OOO MOO moo moo\nMoO MoO MoO MoO MoO MoO mOO OOM\n"}
        command = [C1541, "-attach", str(disk)]
        for name, data in files.items():
            source = tmp / name
            source.write_bytes(data)
            command += ["-write", str(source), name + ",s"]
        subprocess.run(command, check=True, capture_output=True)
        run_monitor(disk, disk, symbols_for(BUILD / "cow64.prg"), exercise,
                    vice_args=(*DRIVE_ARGS, "-controlport2device", "37"),
                    log_directory=BUILD)

        first = tmp / "first.prg"
        result = subprocess.run([C1541, "-attach", str(disk), "-read", "first", str(first), "-list"],
                                check=True, capture_output=True, text=True)
        payload = first.read_bytes()
        template = (BUILD / "target-0.bin").read_bytes()
        # The failed duplicate save must leave ONE's original native instructions intact.
        assert payload == b"\x01\x08" + template + bytes.fromhex("20 32 08 20 3e 08 4c 44 08")
        assert '"saved only"' in result.stdout and '"my pasture"' in result.stdout, result.stdout
        for name in ("bad", "empty", "missing"):
            assert f'"{name}"' not in result.stdout, result.stdout
    print("PASS COW64 native compiler, 1541 save/load, diagnostics, VIC input/output, and Pasture Hop")


if __name__ == "__main__":
    main()
