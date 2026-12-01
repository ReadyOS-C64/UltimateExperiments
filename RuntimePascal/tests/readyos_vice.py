"""Boot the packaged D81 and exercise the real ReadyOS launcher and shim."""
import os
import re
import socket
import shutil
import tempfile
import struct
import subprocess
import time

from pathlib import Path

from vice import ROOT, expanded_import_fixtures, many_import_fixtures, wide_tail_units


class Monitor:
    """Memory reads, keyboard input and resume via VICE binary monitor v2."""

    def __init__(self, connection):
        self.connection = connection
        self.stream = connection.makefile("rb")
        self.request = 0

    def command(self, operation, data=b"", *, response=None):
        response = operation if response is None else response
        self.request += 1
        self.connection.sendall(struct.pack("<BBIIB", 2, 2, len(data),
                                            self.request, operation) + data)
        while True:
            header = self.stream.read(12)
            if len(header) != 12:
                raise RuntimeError("VICE closed the monitor connection")
            stx, version, size, event, error, request = struct.unpack("<BBIBBI", header)
            body = self.stream.read(size)
            if len(body) != size or (stx, version) != (2, 2):
                raise RuntimeError("Invalid VICE monitor response")
            if request == self.request:
                if error or event != response:
                    raise RuntimeError(f"VICE operation {operation:#x} failed ({event:#x}, {error})")
                return body

    def memory(self, start, size=1):
        payload = self.command(1, struct.pack("<BHHBH", 0, start, start + size - 1, 0, 0))
        assert len(payload) == size + 2
        return payload[2:]

    def write_memory(self, start, data):
        self.command(2, struct.pack("<BHHBH", 0, start, start + len(data) - 1, 0, 0) + data)

    def resume(self):
        self.command(0xAA)

    def break_once(self, address):
        self.command(0x12, struct.pack("<HHBBBB", address, address, 1, 1, 4, 1), response=0x11)

    def keyboard(self, data):
        self.command(0x72, bytes([len(data)]) + data)
        self.resume()

    def screen(self):
        # The high bit marks inverse video on the launcher's menu.
        codes = [c & 0x7f for c in self.memory(0x400, 1000)]
        # Represent the PETSCII left arrow as the ASCII filename character.
        text = "".join("_" if c == 31 else chr(c + 64 if 1 <= c <= 26 else c) for c in codes)
        return "\n".join(text[i:i + 40] for i in range(0, 1000, 40))

    def wait_for(self, text, timeout=25, *, last_line=False):
        deadline = time.monotonic() + timeout
        while True:
            screen = self.screen()
            if (screen.rstrip().endswith(text) if last_line else text in screen):
                return
            if time.monotonic() >= deadline:
                raise AssertionError(f"Expected {text!r} on the C64 screen\n{screen}")
            self.resume()
            time.sleep(0.08)

    def wait_state(self, address, value, timeout=5):
        deadline = time.monotonic() + timeout
        while True:
            actual = self.memory(address, len(value))
            if actual == value:
                return
            if time.monotonic() >= deadline:
                raise AssertionError(f"At ${address:04x}, expected {value.hex()}, got {actual.hex()}")
            self.resume()
            time.sleep(0.04)


def connect(port, process):
    deadline = time.monotonic() + 8
    while process.poll() is None:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=5)
        except ConnectionRefusedError:
            if time.monotonic() >= deadline:
                break
            time.sleep(0.05)
    raise RuntimeError("VICE binary monitor did not start")


def workflow(monitor, symbols):
    monitor.wait_for("CTRL-F RUN EXPORT", last_line=True)
    token = monitor.memory(0xC834)
    assert token != b"\0", "ReadyOS must assign the app a nonzero token"
    helper_bank = monitor.memory(symbols["parser_helpers_bank"])
    assert helper_bank not in (b"\xff", monitor.memory(symbols["host_reu_bank"]))
    assert monitor.memory(symbols["edit_cached"]) == b"\1"
    assert monitor.memory(symbols["parse_cached"]) == b"\0"
    assert monitor.memory(symbols["emit_cached"]) == b"\0"
    assert monitor.memory(symbols["disk_cached"]) == b"\0"
    monitor.keyboard(b"\x17")
    monitor.wait_for("DLL LIBRARY EMPTY")
    monitor.wait_state(symbols["active_overlay"], b"\xff")
    for name, value in (("a", "0A"), ("b", "0C")):
        source = (ROOT / "examples" / f"{name}.pas").read_bytes()
        source = source.upper().replace(b"\n", b"\r")
        monitor.keyboard(b"\x87" + source + b"\x85")
        monitor.wait_for(f"UNIT {name.upper()}")
        monitor.keyboard(b"\x86")
        monitor.wait_for(f"RESULT ${value}")
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    assert monitor.memory(symbols["module_pages"], 2) == bytes(2)
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    monitor.keyboard(b"\x86")
    monitor.wait_state(symbols["module_pages"], b"\x60\0")
    monitor.keyboard(b"\x89")
    monitor.wait_for("NAME (STOP CANCELS):")
    assert monitor.memory(symbols["disk_cached"]) == b"\1"
    monitor.keyboard(b"\x03")
    monitor.wait_state(symbols["source_action"], b"\0")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    assert monitor.memory(0xC834) == b"\0", "Ctrl-B must return through the shim"
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.wait_for("CTRL-F RUN EXPORT", last_line=True)
    assert monitor.memory(0xC834) == token
    assert monitor.memory(symbols["parser_helpers_bank"]) == helper_bank
    assert monitor.memory(symbols["parse_cached"]) == b"\1"
    assert monitor.memory(symbols["emit_cached"]) == b"\1"
    assert monitor.memory(symbols["disk_cached"]) == b"\1"
    assert monitor.memory(symbols["module_pages"], 2) == bytes(2)
    assert monitor.memory(symbols["source"], len(source) + 1) == source + b"\0"
    monitor.wait_state(symbols["active_overlay"], b"\xff")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    assert monitor.memory(symbols["edit_cached"]) == b"\1"
    monitor.keyboard(b"\x03")
    monitor.keyboard(b"\x17")
    monitor.wait_for(" B PARKED")
    assert ">A PARKED" in monitor.screen()
    assert monitor.memory(symbols["module_pages"], 2) == bytes(2)
    monitor.keyboard(b"\x04")
    monitor.wait_for("SOURCE UNTITLED (EDITED)")
    monitor.keyboard(b"\x8c")
    monitor.wait_for("UNIT B")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0C")
    assert all(monitor.memory(symbols["module_pages"], 2))
    disk_action(monitor, symbols, 0x89, b"D.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.keyboard(b"\x04")
    monitor.wait_for("SOURCE D.PAS")

    # Pad a real typed fixture across the first source-page boundary, then
    # delete a character past that boundary using the editor's normal key.
    for name in ("math", "sum"):
        source = (ROOT / "examples" / f"{name}.pas").read_bytes()
        source = source.upper().replace(b"\n", b"\r")
        monitor.keyboard(b"\x87" + source)
        monitor.wait_state(symbols["edit_length"], len(source).to_bytes(2, "little"))
        if name == "sum":
            pad = b" " * (256 - len(source))
            monitor.keyboard(pad + b"X\x14")
            monitor.wait_state(symbols["edit_length"], b"\0\1")
            assert monitor.memory(symbols["source"] + 256) == b"\0"
        monitor.keyboard(b"\x85")
        monitor.wait_for(f"UNIT {name.upper()}")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $9071")

    source = (ROOT / "examples/counter.pas").read_bytes()
    source = source.upper().replace(b"\n", b"\r")
    monitor.keyboard(b"\x87" + source[:240])
    monitor.wait_state(symbols["edit_length"], (240).to_bytes(2, "little"))
    monitor.keyboard(source[240:] + b"\x85")
    monitor.wait_for("UNIT COUNTER")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0002")
    assert monitor.memory(symbols["active_providers"]) == b"\x0a"
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0004")
    assert monitor.memory(symbols["near_counter"], 2) == b"\x02\0"

    source = (ROOT / "examples/variables.pas").read_bytes().replace(b"unit Vars;", b"unit Sum;")
    source = source.replace(b"total", b"balance").replace(b"Value", b"Total")
    source = source.replace(b"  Total := balance", b"  balance := balance + 1;\n  Total := balance")
    source = source.upper().replace(b"\n", b"\r")
    monitor.keyboard(b"\x87" + source[:120])
    monitor.wait_state(symbols["edit_length"], (120).to_bytes(2, "little"))
    monitor.keyboard(source[120:])
    monitor.wait_state(symbols["edit_length"], len(source).to_bytes(2, "little"))
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["current_slot"], b"\x03")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0101")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0302")

    # Confirm the directory and a cross-page heap word survive the launcher.
    for path, name, value in (("heapalloc", "HEAPDEMO", "0101"),
                              ("heapwrite", "STORE", "1234"),
                              ("heapread", "FETCH", "1234")):
        source = (ROOT / "examples" / f"{path}.pas").read_bytes()
        source = source.upper().replace(b"\n", b"\r")
        monitor.keyboard(b"\x87" + source + b"\x85")
        monitor.wait_for(f"UNIT {name}")
        monitor.keyboard(b"\x86")
        monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_run"]]))
        monitor.wait_state(symbols["last_error"], b"\0")
        monitor.wait_for(f"RESULT ${value}")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $1234")
    assert monitor.memory(symbols["heap_counts"]) == b"\x03"

    # Upgrade the selected Fetch DLL because all eight unit slots are occupied.
    slot = monitor.memory(symbols["current_slot"])[0]
    source = (ROOT / "examples/wide.pas").read_bytes()
    source = source.upper().replace(b"UNIT WIDE;", b"UNIT FETCH;").replace(b"\n", b"\r")
    monitor.keyboard(b"\x87" + source[:240])
    monitor.wait_state(symbols["edit_length"], (240).to_bytes(2, "little"))
    monitor.keyboard(source[240:] + b"\x85")
    monitor.wait_state(symbols["module_extensions"] + slot, b"\x01")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    assert monitor.memory(0xC834) == b"\0"
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.wait_state(symbols["module_pages"] + slot, b"\0")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0316")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\x88")
    monitor.wait_for("SELECTED APP UNLOADED FROM REU")
    monitor.keyboard(b"\r")
    monitor.wait_for("F6 RELEASE RAM")
    assert monitor.memory(symbols["parser_helpers_bank"]) == helper_bank
    assert monitor.memory(symbols["edit_cached"]) == b"\1"
    assert monitor.memory(symbols["parse_cached"]) == b"\0"
    assert monitor.memory(symbols["emit_cached"]) == b"\0"
    assert monitor.memory(symbols["disk_cached"]) == b"\0"
    monitor.keyboard(b"\x17")
    monitor.wait_for("DLL LIBRARY EMPTY")
    source = (ROOT / "examples/a.pas").read_bytes().upper().replace(b"\n", b"\r")
    monitor.keyboard(source + b"\x85")
    monitor.wait_for("PUBLISHED")
    monitor.wait_for("UNIT A", last_line=True)
    assert monitor.memory(symbols["parse_cached"]) == b"\1"
    assert monitor.memory(symbols["emit_cached"]) == b"\1"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0A", last_line=True)


def disk_command(*args):
    result = subprocess.run([os.environ.get("C1541", "c1541"), *map(str, args)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if result.returncode:
        raise RuntimeError(result.stdout)


def shared_extensions_resume(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    units = wide_tail_units(full=True)
    for slot in range(8):
        source = units[f"w{slot}"].upper().encode("ascii").replace(b"\n", b"\r")
        monitor.keyboard(b"\x87\x05")
        monitor.wait_for("CURSORS MOVE")
        for offset in range(0, len(source), 200):
            chunk = source[offset:offset + 200]
            monitor.keyboard(chunk)
            end = offset + len(chunk)
            monitor.wait_state(symbols["edit_length"], end.to_bytes(2, "little"))
        monitor.keyboard(b"\x03\x85")
        monitor.wait_for(f"UNIT W{slot}", last_line=True)
    assert monitor.memory(symbols["parser_helpers_bank"]) != b"\xff"
    extensions = bytes([1, 3, 5, 7] + [symbols["overflow_extension"]] * 4)
    assert monitor.memory(symbols["module_extensions"], 8) == extensions
    assert monitor.memory(symbols["module_compact_size"], 8) == bytes(8)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $06A8", last_line=True)
    disk_action(monitor, symbols, symbols["key_save_dll"], b"OVERFLOW.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"OVERFLOW.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_extensions"], 8) == extensions
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $06A8", last_line=True)

    # Reserve the earlier borrowed pairs to reach app-high RAM with eight slots.
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED", last_line=True)
    first = symbols["fixed_execution_pages"]
    high = symbols["banked_run_flags_end"] - symbols["high_run_pairs"]
    flags = symbols["execution_page_flags"] + first
    monitor.write_memory(flags, b"\xff" * (high - first))
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $06A8", last_line=True)
    page = symbols["app_high_ram"] >> 8
    assert monitor.memory(symbols["module_pages"], 2) == bytes([page, page + 2])
    assert monitor.memory(symbols["flow_fetch_end"]) == bytes([symbols["end_parser_cache_descriptors"]])
    monitor.write_memory(flags, bytes(high - first))
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    assert monitor.memory(symbols["module_pages"], 8) == bytes(8)
    assert monitor.memory(symbols["module_extensions"], 8) == extensions
    port = monitor.memory(1)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $06A8", last_line=True)
    assert all(monitor.memory(symbols["module_pages"], 8))
    shadow_page = symbols["compiler_high_ram"] >> 8
    helper_page = symbols["parse_helpers_ram"] >> 8
    helper_pairs = symbols["parse_helpers_pairs"]
    expected = [helper_page + 2*index for index in range(helper_pairs)]
    expected.extend(shadow_page + 2*index for index in range(5 - helper_pairs))
    assert monitor.memory(symbols["module_pages"] + 3, 5) == bytes(expected)
    assert monitor.memory(1) == port
    monitor.keyboard(b"\x87UNIT W7;\rINTERFACE FUNCTION VALUE: WORD;\rIMPLEMENTATION\r\x85")
    monitor.wait_for("ERROR $02 0013", last_line=True)
    assert monitor.memory(symbols["module_pages"] + 3, 5) == bytes(5)
    assert monitor.memory(symbols["flow_fetch_end"]) == bytes([symbols["flow_parser_cache_descriptor"]])
    assert monitor.memory(1) == port
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $06A8", last_line=True)


def disk_action(monitor, symbols, key, name, expected):
    monitor.keyboard(bytes([key]))
    # Both save commands share the same disk channel and completion path.
    action = symbols["key_save_dll"] if key == symbols["key_save_compact"] else key
    monitor.wait_state(symbols["source_action"], bytes([action]))
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_disk"]]))
    monitor.wait_for("NAME (STOP CANCELS):")
    monitor.keyboard(name + b"\r")
    monitor.wait_state(symbols["source_action"], b"\0", timeout=25)
    monitor.wait_for(expected, timeout=25)


EDITOR_FIND_SOURCE = (
    b"unit FindTest;\rinterface function Read: byte;\rimplementation\r"
    b"var sample: string[24] = 'AbAbA abcdefghijklmnop';\rvar value: byte;\r"
    b"function Read: byte;\rbegin\r"
).ljust(254, b" ") + b"value := 10;\r"
EDITOR_FIND_SOURCE = EDITOR_FIND_SOURCE.ljust(2302, b" ") + b"vAlUe := 11;\r  Read := value\rend;\rend.\r"


def editor_find_workflow(monitor, symbols):
    def leave_at(offset):
        monitor.wait_state(symbols["edit_cursor"], offset.to_bytes(2, "little"))
        monitor.wait_for(f"{offset:04X}", last_line=True)

    monitor.wait_for("CTRL-Y RELOAD SOURCE")
    limit = symbols["source_limit"]
    original = EDITOR_FIND_SOURCE.ljust(limit, b" ")
    disk_action(monitor, symbols, 0x89, b"EDITOR.PAS", "SOURCE LOADED")
    # The oversized replacement fills candidate staging before failing.
    disk_action(monitor, symbols, 0x89, b"LONG.PAS", "ERROR $03")
    assert monitor.memory(symbols["source"], limit + 1) == original + b"\0"
    monitor.keyboard(b"\x05\x13\x0e")      # Edit, HOME, Find Next before any query
    monitor.wait_for("FIND", last_line=True)
    monitor.keyboard(b"X\x14VALUE :=\r")   # Delete an input byte before committing
    first = 254                            # First match crosses the source page boundary
    second = EDITOR_FIND_SOURCE.lower().index(b"value :=", first + 1)
    leave_at(first)
    monitor.keyboard(b"\x0e")
    leave_at(second)
    monitor.keyboard(b"\x06IGNORE\x03")  # RUN/STOP cancels only the prompt
    leave_at(second)
    monitor.keyboard(b"\x0e")
    leave_at(first)                        # Wrap to the first occurrence

    monitor.keyboard(b"\x06ABA\r")
    overlap = EDITOR_FIND_SOURCE.index(b"AbAbA")
    leave_at(overlap)
    monitor.keyboard(b"\x0e")
    leave_at(overlap + 2)
    monitor.keyboard(b"\x06ABCDEFGHIJKLMNOPQ\r")
    leave_at(EDITOR_FIND_SOURCE.index(b"abcdefghijklmnop"))
    monitor.wait_state(symbols["editor_find_length"], b"\x10")
    monitor.keyboard(b"\x93\x06MISSING\r")
    monitor.wait_for(f"{limit:04X}    NOT FOUND", last_line=True)
    monitor.wait_state(symbols["edit_cursor"], limit.to_bytes(2, "little"))
    top = int.from_bytes(monitor.memory(symbols["top_offset"], 2), "little")
    assert top > 0
    for start in range(limit, top, -32):
        count = min(32, start - top)
        monitor.keyboard(b"\x9d" * count)
        monitor.wait_state(symbols["edit_cursor"], (start - count).to_bytes(2, "little"))
    monitor.keyboard(b"\x14")
    leave_at(top - 1)
    assert int.from_bytes(monitor.memory(symbols["top_offset"], 2), "little") < top
    assert monitor.memory(symbols["source"], limit) == original[:top - 1] + original[top:] + b"\0"
    monitor.keyboard(b" ")
    leave_at(top)
    assert monitor.memory(symbols["source"], limit + 1) == original + b"\0"

    monitor.keyboard(b"\x06VALUE :=\r")
    leave_at(first)
    # Insertion at capacity must be ignored. The following delete shifts
    # the source, including the terminator, across every populated page.
    monitor.keyboard(b"X\x14")
    monitor.wait_state(symbols["edit_length"], (limit - 1).to_bytes(2, "little"))
    shortened = original[:first - 1] + original[first:]
    assert monitor.memory(symbols["source"], limit) == shortened + b"\0"
    monitor.keyboard(b"\x1d\x1d")
    leave_at(255)
    monitor.keyboard(b"X")
    monitor.wait_state(symbols["edit_length"], limit.to_bytes(2, "little"))
    inserted = shortened[:255] + b"X" + shortened[255:]
    assert monitor.memory(symbols["source"], limit + 1) == inserted + b"\0"
    monitor.keyboard(b"\x14\x9d\x9d ")
    leave_at(first)
    assert monitor.memory(symbols["source"], limit + 1) == original + b"\0"
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT", last_line=True)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0B", last_line=True)
    monitor.keyboard(b"\x0e")
    leave_at(second)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x03\x86")
        monitor.wait_for("RESULT $0B", last_line=True)
        monitor.wait_state(symbols["source_parked"], b"\x01")
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        monitor.keyboard(b"\x05\x0e")
        leave_at(first)

    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    monitor.wait_state(symbols["edit_length"], limit.to_bytes(2, "little"))
    assert monitor.memory(symbols["source"], limit + 1) == original + b"\0"
    monitor.keyboard(b"\x03")
    disk_action(monitor, symbols, 0x8A, b"EDITOR.OUT", "SOURCE SAVED")
    # Reopen through the emulated drive before checking bytes in the D81.
    disk_action(monitor, symbols, 0x89, b"EDITOR.OUT", "SOURCE LOADED")
    monitor.wait_state(symbols["edit_length"], limit.to_bytes(2, "little"))
    monitor.keyboard(b"\x87\x05\x0e")       # Empty document terminates wrap
    monitor.wait_for("0000    NOT FOUND", last_line=True)



def disk_workflow(monitor, symbols):
    limit = symbols["source_limit"]

    def editor_text(address, label):
        # The uppercase VIC-II character set displays A-Z at $01-$1a.
        codes = bytes(c - 64 if 65 <= c <= 90 else c for c in label.encode("ascii"))
        monitor.wait_state(address, codes)

    def action(key, name, expected):
        disk_action(monitor, symbols, key, name, expected)

    def build_loaded(name, value):
        action(0x89, name, "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_emit"]]))
        monitor.keyboard(b"\x86")
        monitor.wait_for(f"RESULT ${value}")

    monitor.wait_for("CTRL-Y RELOAD SOURCE")
    monitor.keyboard(bytes([symbols["key_update_source"]]))
    monitor.wait_for("ERROR $12 0000", last_line=True)
    monitor.keyboard(b"\x19")
    monitor.wait_for("ERROR $12")
    for name, value in ((b"A.PAS", "0A"), (b"B.PAS", "0C"),
                        (b"C.PAS", "09"), (b"D.PAS", "20")):
        build_loaded(name, value)
    monitor.keyboard(b"\x17")
    monitor.wait_for(">D RESIDENT")
    assert all(f" {unit} RESIDENT" in monitor.screen() for unit in "ABC")
    monitor.keyboard(b"\x12\x17")
    monitor.wait_for(">D PARKED")
    assert monitor.memory(symbols["current_slot"]) == b"\x03"
    assert monitor.memory(symbols["module_pages"] + 3) == b"\0"
    monitor.keyboard(b"\x8c\x04")
    monitor.wait_for("SOURCE D.PAS")
    assert monitor.memory(symbols["current_slot"]) == b"\0"
    assert "UNIT A" in monitor.screen()

    # Edit D in place, then rebuild it with the other libraries still live.
    source = monitor.memory(symbols["source"], 2048).split(b"\0", 1)[0]
    target = source.index(b"+ 1 end") + 3
    monitor.keyboard(b"\x05")
    editor_text(0x0798, "CURSORS MOVE  DEL ERASES  STOP RETURNS  ")
    monitor.keyboard(b"\x93")
    for start in range(len(source), target, -32):
        count = min(32, start - target)
        monitor.keyboard(b"\x9d" * count)
        monitor.wait_state(symbols["edit_cursor"], (start - count).to_bytes(2, "little"))
    monitor.keyboard(b"\x14" + b"5")
    expected = source[:target-1] + b"5" + source[target:]
    monitor.wait_state(symbols["source"], expected + b"\0")
    monitor.keyboard(b"\x85")
    editor_text(0x07c8, "BUILT")
    monitor.wait_state(symbols["edit_cursor"], target.to_bytes(2, "little"))
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    monitor.keyboard(b"\x86")
    editor_text(0x07c8, "RESULT $24")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    monitor.wait_state(symbols["edit_cursor"], target.to_bytes(2, "little"))
    monitor.keyboard(b"\x04")
    monitor.wait_for("SOURCE D.PAS (EDITED)")
    pages = monitor.memory(symbols["module_pages"], 8)
    monitor.keyboard(b"\x19")
    monitor.wait_for("DISCARD SOURCE EDITS (Y/N)?")
    monitor.keyboard(b"N")
    monitor.wait_state(symbols["source_action"], b"\0")
    assert monitor.memory(symbols["source"], len(expected) + 1) == expected + b"\0"
    assert monitor.memory(symbols["source_changed"]) == b"\x01"
    monitor.keyboard(b"\x19")
    monitor.wait_for("DISCARD SOURCE EDITS (Y/N)?")
    monitor.keyboard(b"Y")
    monitor.wait_state(symbols["source"], source + b"\0")
    monitor.wait_state(symbols["source_changed"], b"\0")
    assert monitor.memory(symbols["current_slot"]) == b"\x03"
    assert monitor.memory(symbols["module_pages"], 8) == pages
    # The source and the currently linked DLL are independent.
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    action(0x89, b"LINKFAIL.PAS", "SOURCE LOADED")
    link_source = monitor.memory(symbols["source"], limit + 1)
    link_offset = link_source.index(b"No_Unit")
    assert link_offset >= limit - 255
    monitor.keyboard(b"\x85")
    monitor.wait_for(f"ERROR $04 {link_offset:04X} IMPORT NO_UNIT.NO_VALUE")
    monitor.wait_for("UNIT NOT LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x03"
    assert monitor.memory(symbols["module_count"]) == b"\x04"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    assert monitor.memory(symbols["link_error_name"]) == b"\0"
    monitor.keyboard(b"\x07")
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(symbols["edit_cursor"], link_offset.to_bytes(2, "little"))
    monitor.keyboard(b"\x03")
    action(0x89, b"RENFAIL.PAS", "SOURCE LOADED")
    rename_source = monitor.memory(symbols["source"], 512)
    rename_offset = rename_source.index(b"function Other")
    assert rename_offset > 255
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $04")
    monitor.wait_state(symbols["edit_cursor"], rename_offset.to_bytes(2, "little"))
    monitor.wait_state(symbols["source_diagnostic"], b"\x01")
    assert monitor.memory(symbols["module_pages"], 8) == pages
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    monitor.wait_state(symbols["edit_cursor"], rename_offset.to_bytes(2, "little"))
    monitor.keyboard(b"\x03")
    action(0x89, b"FORWARD.PAS", "SOURCE LOADED")
    forward_source = monitor.memory(symbols["source"], 512)
    forward_offset = forward_source.index(b"forward;")
    assert forward_offset > 255
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x85")
    editor_text(0x07c0, f"{forward_offset:04X}    ERROR $02")
    monitor.wait_state(symbols["edit_cursor"], forward_offset.to_bytes(2, "little"))
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    monitor.keyboard(b"\x13\x07")
    monitor.wait_state(symbols["edit_cursor"], forward_offset.to_bytes(2, "little"))
    monitor.keyboard(b"\x03")
    action(0x89, b"ACYCLE.PAS", "SOURCE LOADED")
    cycle_source = monitor.memory(symbols["source"], 512)
    cycle_offset = cycle_source.index(b"D.Value")
    monitor.keyboard(b"\x85")
    monitor.wait_for(f"ERROR $04 {cycle_offset:04X} IMPORT D.VALUE")
    monitor.wait_for("DEPENDENCY CYCLE")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    monitor.keyboard(b"\x07")
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(symbols["edit_cursor"], cycle_offset.to_bytes(2, "little"))
    monitor.keyboard(b"\x03")
    # Introduce an error on the second source page and run the old DLL.
    invalid = expected.ljust(299, b" ") + b"?"
    monitor.keyboard(b"\x87" + invalid.upper()[:200].replace(b"\n", b"\r"))
    monitor.wait_state(symbols["edit_length"], (200).to_bytes(2, "little"))
    monitor.keyboard(invalid.upper()[200:].replace(b"\n", b"\r") + b"\x85")
    monitor.wait_for("ERROR $02 012B")
    monitor.wait_state(symbols["source_diagnostic"], b"\x01")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    monitor.keyboard(b"\x07")
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(symbols["edit_cursor"], (299).to_bytes(2, "little"))
    monitor.keyboard(b"\x13\x07")
    monitor.wait_state(symbols["edit_cursor"], (299).to_bytes(2, "little"))
    monitor.keyboard(b"\x13")
    monitor.wait_state(symbols["edit_cursor"], bytes(2))
    monitor.keyboard(b"\x85")
    editor_text(0x07c0, "012B    ERROR $02")
    monitor.wait_state(symbols["edit_cursor"], (299).to_bytes(2, "little"))
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    monitor.wait_state(symbols["source_diagnostic"], b"\x01")
    monitor.keyboard(b"\x1d\x14")
    monitor.wait_state(symbols["source_diagnostic"], b"\0")
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")
    monitor.keyboard(b"\x03")
    # Restore the disk's original D before the persistent DLL tests.
    build_loaded(b"D.PAS", "20")

    action(15, b"D.RPD", "DLL SAVED")
    action(16, b"DSHORT.RPD", "DLL SAVED")
    action(9, b"D.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_compact_size"] + 3) == bytes([33])
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED", last_line=True)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $20", last_line=True)
    action(15, b"DFULL.RPD", "DLL SAVED")
    action(9, b"DSHORT.RPD", "DLL LOADED")
    size = monitor.memory(symbols["m_size"])
    assert size == bytes([33])
    assert monitor.memory(symbols["module_compact_size"] + 3) == size

    action(0x8A, b"SAVED.PAS", "SOURCE SAVED")
    monitor.keyboard(b"\x04")
    monitor.wait_for("SOURCE SAVED.PAS")
    monitor.wait_state(symbols["source_changed"], b"\0")
    action(0x8A, b"A.PAS", "ERROR $0E")
    original = monitor.memory(symbols["source"], limit + 1)
    length = monitor.memory(symbols["edit_length"], 2)
    action(0x89, b"MISSING.PAS", "ERROR $0C")
    action(0x89, b"LONG.PAS", "ERROR $03")
    action(0x89, b"BINARY.PAS", "ERROR $0D")
    assert monitor.memory(symbols["source"], limit + 1) == original
    assert monitor.memory(symbols["edit_length"], 2) == length
    assert monitor.memory(symbols["source_filename"], 10) == b"SAVED.PAS\0"
    monitor.keyboard(b"\x89")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_disk"]]))
    monitor.keyboard(b"\x03\x04")
    monitor.wait_for("SOURCE SAVED.PAS")
    monitor.wait_state(symbols["source_action"], b"\0")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_disk"]]))
    assert monitor.memory(symbols["source"], limit + 1) == original

    monitor.keyboard(b"\x87")
    monitor.wait_for("SOURCE CLEARED")
    monitor.keyboard(b"\x04")
    monitor.wait_for("SOURCE UNTITLED")
    action(0x89, b"SAVED.PAS", "SOURCE LOADED")
    size = int.from_bytes(length, "little") + 1
    assert monitor.memory(symbols["source"], size) == original[:size]
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x19")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_disk"]]))
    monitor.wait_state(symbols["source_action"], b"\0")
    assert monitor.memory(symbols["last_error"]) == b"\0"
    assert monitor.memory(symbols["source"], size) == original[:size]

    source_ram = symbols["source"]
    for count in (255, 256, 257):
        action(0x89, b"D2.PAS", "SOURCE LOADED")
        action(0x89, f"PAGE{count}.PAS".encode(), "SOURCE LOADED")
        assert monitor.memory(symbols["edit_length"], 2) == count.to_bytes(2, "little")
        assert monitor.memory(source_ram, count + 2) == b"#" * count + b"\0 "

    build_loaded(b"FLOW.PAS", "000C")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0018")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    monitor.keyboard(b"\x03")

    build_loaded(b"BULK.PAS", "1234")

    for slot, file in enumerate((b"A.RPD", b"B.RPD", b"C.RPD")):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        action(15, file, "DLL SAVED")

    # The second D reads imports from the live A/B/C directory after release.
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    assert monitor.memory(symbols["module_pages"], 6) == bytes(6)
    build_loaded(b"D2.PAS", "21")
    assert monitor.memory(symbols["module_count"]) == b"\x06"
    assert all(monitor.memory(symbols["module_pages"], 4))
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x13\x1d")
    monitor.wait_state(0x400, b"\x15\x8e")  # UNIT with the caret on N
    monitor.keyboard(b"\x9d")
    monitor.wait_state(0x400, b"\x95\x0e")
    monitor.keyboard(b"\x13\x11")
    first_line_end = monitor.memory(symbols["source"], 80).index(13)
    monitor.wait_state(symbols["edit_cursor"], (first_line_end + 1).to_bytes(2, "little"))
    monitor.keyboard(b"\x91")
    monitor.wait_state(symbols["edit_cursor"], bytes(2))
    monitor.keyboard(b"\x1d\x11")
    monitor.wait_state(0x400, b"\x15\x0e")
    monitor.wait_state(0x428, b"\x09\x8e")  # INTERFACE with the caret on N
    monitor.keyboard(b"\x91")
    monitor.wait_state(0x400, b"\x15\x8e")
    monitor.wait_state(0x428, b"\x09\x0e")
    # Jump to EOF and exercise both directions within the final viewport.
    monitor.keyboard(b"\x93")
    monitor.wait_for(f"{limit:04X}")
    monitor.keyboard(b"\x91")
    monitor.wait_state(symbols["edit_cursor"], (limit - 40).to_bytes(2, "little"))
    monitor.keyboard(b"\x11")
    monitor.wait_state(symbols["edit_cursor"], limit.to_bytes(2, "little"))
    # Down at EOF must leave the caret in the last source row.
    monitor.keyboard(b"\x11\x91")
    monitor.wait_state(symbols["edit_cursor"], (limit - 40).to_bytes(2, "little"))
    monitor.keyboard(b"\x11")
    monitor.wait_state(symbols["edit_cursor"], limit.to_bytes(2, "little"))
    # Walk up to and across the viewport boundary. The padded rows are
    # each 40 bytes wide, so Up keeps the same column throughout.
    top = int.from_bytes(monitor.memory(symbols["top_offset"], 2), "little")
    count = (limit - top) // 40 + 1
    monitor.keyboard(b"\x91" * count)
    monitor.wait_state(symbols["edit_cursor"], (limit - count * 40).to_bytes(2, "little"))
    assert int.from_bytes(monitor.memory(symbols["top_offset"], 2), "little") < top
    monitor.keyboard(b"\x13")
    monitor.wait_state(symbols["edit_cursor"], bytes(2))
    # Reach offset 256, delete offset 255, then insert it back across the boundary.
    for offset in range(64, 257, 64):
        monitor.keyboard(b"\x1d" * 64)
        monitor.wait_state(symbols["edit_cursor"], offset.to_bytes(2, "little"))
    monitor.wait_for("0100")
    before = monitor.memory(symbols["source"], limit + 1)
    monitor.keyboard(b"X")  # full buffer cannot grow
    monitor.keyboard(b"\x14")
    monitor.wait_state(symbols["edit_length"], (limit - 1).to_bytes(2, "little"))
    assert monitor.memory(symbols["source"], limit) == before[:255] + before[256:]
    monitor.keyboard(b" ")
    monitor.wait_state(symbols["edit_length"], limit.to_bytes(2, "little"))
    assert monitor.memory(symbols["source"], limit + 1) == before
    monitor.keyboard(b"\x03")
    monitor.wait_state(symbols["edit_cursor"], (256).to_bytes(2, "little"))
    monitor.keyboard(b"\x87")
    monitor.wait_for("SOURCE CLEARED")
    action(0x8A, b"EMPTY.PAS", "ERROR $0D")
    build_loaded(b"WIDE.PAS", "0316")
    action(16, b"TOOBIG.RPD", "ERROR $03")
    action(15, b"WIDE.RPD", "DLL SAVED")
    # Read back through the drive so the final directory update reaches D81.
    action(9, b"WIDE.RPD", "DLL LOADED")
    build_loaded(b"INC.PAS", "0001")
    action(15, b"INC.RPD", "DLL SAVED")
    action(9, b"INC.RPD", "DLL LOADED")
    build_loaded(b"WIDEINC.PAS", "0317")
    action(15, b"WIDEINC.RPD", "DLL SAVED")
    action(9, b"WIDEINC.RPD", "DLL LOADED")
    build_loaded(b"WIDEPROC.PAS", "0327")
    action(15, b"WIDEPR.RPD", "DLL SAVED")
    action(9, b"WIDEPR.RPD", "DLL LOADED")
    terms = symbols["max_terms"]
    build_loaded(f"TERMS{terms}.PAS".encode(), f"{terms:02X}")
    monitor.wait_state(symbols["term_count"], bytes([terms]))
    action(0x89, f"TERMS{terms + 1}.PAS".encode(), "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $03")
    monitor.wait_state(symbols["last_error"], b"\x03")
    monitor.keyboard(b"\x86")
    monitor.wait_for(f"RESULT ${terms:02X}", last_line=True)
    monitor.keyboard(b"\x87")
    monitor.wait_for("SOURCE CLEARED")


def dll_workflow(monitor, symbols):
    def action(key, file, message):
        disk_action(monitor, symbols, key, file, message)

    monitor.wait_for("CTRL-I LOAD DLL")
    for filename in (b"SHORTTR.RPD", b"SHORTCK.RPD", b"SHORTEX.RPD", b"SHORTSZ.RPD"):
        action(9, filename, "ERROR $06")
        monitor.wait_state(symbols["last_error"], b"\x06")
    action(9, b"D.RPD", "ERROR $04 0000 IMPORT A.VALUE")
    assert monitor.memory(symbols["source_diagnostic"]) == b"\0"
    monitor.wait_for("UNIT NOT LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    # Load C first to change placement. B requires A and is retried below.
    action(9, b"C.RPD", "DLL LOADED")
    action(9, b"B.RPD", "ERROR $04")
    action(9, b"A.RPD", "DLL LOADED")
    action(9, b"B.RPD", "DLL LOADED")
    action(9, b"BADEXP.RPD", "IMPORT A.WRONG")
    monitor.wait_for("EXPORT NOT FOUND")
    action(9, b"LEGACY.RPD", "DLL LOADED")
    action(16, b"PADDED.RPD", "ERROR $03")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $20")
    # A disk object can carry arbitrary code padding. Release and restore it,
    # then save the exact canonical bytes, including that padding.
    assert monitor.memory(symbols["module_compact_size"] + 3) == b"\0"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $20")
    action(15, b"COPY.RPD", "DLL SAVED")
    for name in (b"BROKEN.RPD", b"ROLLING.RPD", b"SHORT.RPD", b"LONG.RPD", b"BADREL.RPD"):
        action(9, name, "ERROR $06")
    action(9, b"BADABI.RPD", "EXPECTED EXPORT D.VALUE")
    monitor.wait_for("ERROR $04")
    monitor.wait_for("NAME OR ORDER CHANGED")
    assert monitor.memory(symbols["link_error_name"], 8) == b"D.VALUE\0"
    assert monitor.memory(symbols["current_slot"]) == b"\x03"
    assert monitor.memory(symbols["module_count"]) == b"\x04"
    assert monitor.memory(symbols["edit_length"], 2) == bytes(2)
    action(9, b"BROKEN.RPD", "ERROR $06")
    assert monitor.memory(symbols["link_error_name"]) == b"\0"
    action(0x89, b"D2.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85\x86")
    monitor.wait_for("RESULT $21")
    action(9, b"WIDE.RPD", "DLL LOADED")
    prefix = monitor.memory(symbols["m_size"])
    assert 0 < prefix[0] <= 128
    assert monitor.memory(symbols["module_compact_size"] + 4) == prefix
    for name in (b"BADWIDE.RPD", b"SHORTWID.RPD", b"BADENTRY.RPD"):
        action(9, name, "ERROR $06")
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0316")
    action(15, b"WCANON.RPD", "DLL SAVED")
    action(9, b"PADWIDE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_compact_size"] + 4) == b"\0"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0316")
    action(15, b"WLEGACY.RPD", "DLL SAVED")
    action(9, b"INC.RPD", "DLL LOADED")
    action(9, b"INCOLD.RPD", "ERROR $06")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0001")
    action(9, b"WIDEINC.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0317")
    action(9, b"WIDEPR.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0327")
    action(9, b"PROC.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("PROCEDURE COMPLETE")


def source_update_workflow(monitor, symbols):
    save_key = bytes([symbols["key_update_source"]])

    monitor.wait_for("CTRL-K UPDATE SOURCE")
    disk_action(monitor, symbols, 0x89, b"REVISION.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85\x86")
    monitor.wait_for("RESULT $0A", last_line=True)
    pages = monitor.memory(symbols["module_pages"], 8)
    source = monitor.memory(symbols["source"], 2048).split(b"\0", 1)[0]
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x93")
    monitor.wait_state(symbols["edit_cursor"], len(source).to_bytes(2, "little"))
    monitor.keyboard(b" ")
    monitor.wait_state(symbols["source"], source + b" \0")
    monitor.keyboard(save_key)
    monitor.wait_for("SOURCE SAVED", last_line=True)
    assert "CURSORS MOVE" in monitor.screen()
    assert monitor.memory(symbols["edit_cursor"], 2) == (len(source) + 1).to_bytes(2, "little")
    assert monitor.memory(symbols["source_changed"]) == b"\0"
    assert monitor.memory(symbols["module_pages"], 8) == pages
    assert monitor.memory(symbols["current_slot"]) == b"\0"
    monitor.keyboard(b"\x9d")
    monitor.wait_state(symbols["edit_cursor"], len(source).to_bytes(2, "little"))
    monitor.keyboard(b"\x03")
    disk_action(monitor, symbols, 0x8a, b"REVISION.PAS", "ERROR $0E")

    monitor.keyboard(b" " + save_key)
    monitor.wait_for("SOURCE SAVED", last_line=True)
    monitor.wait_state(symbols["source_changed"], b"\0")
    monitor.keyboard(b"\x19")
    monitor.wait_for("SOURCE LOADED", last_line=True)
    assert monitor.memory(symbols["source"], len(source) + 3) == source + b"  \0"


def source_update_collision_workflow(monitor, symbols):
    monitor.wait_for("CTRL-K UPDATE SOURCE")
    disk_action(monitor, symbols, 0x89, b"REVISION.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x13")
    monitor.wait_state(symbols["edit_cursor"], b"\0\0")
    monitor.keyboard(b" " + bytes([symbols["key_update_source"]]))
    monitor.wait_for("ERROR $0E", last_line=True)
    assert "CURSORS MOVE" in monitor.screen()
    assert monitor.memory(symbols["edit_cursor"], 2) == b"\x01\0"
    assert monitor.memory(symbols["source_changed"]) == b"\x01"
    assert monitor.memory(symbols["source_filename"], 13) == b"REVISION.PAS\0"
    monitor.keyboard(b"\x03")
    monitor.keyboard(b"\x19")
    monitor.wait_for("DISCARD SOURCE EDITS (Y/N)?")
    monitor.keyboard(b"Y")
    monitor.wait_for("SOURCE LOADED", last_line=True)


def procedure_and_state_disk_workflow(monitor, symbols):
    monitor.wait_for("F2 LOAD SOURCE")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $05")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    disk_action(monitor, symbols, 0x89, b"PROC.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("UNIT NOOP")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x86")
    monitor.wait_for("COMPLETED")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    disk_action(monitor, symbols, 15, b"PROC.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PROC.RPD", "DLL LOADED")
    disk_action(monitor, symbols, 0x89, b"CALLMANY.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("UNIT CALLMANY")
    disk_action(monitor, symbols, 15, b"MANY.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"MANY.RPD", "DLL LOADED")
    disk_action(monitor, symbols, 0x89, b"INIT.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85\x86")
    monitor.wait_for("RESULT $1201")
    disk_action(monitor, symbols, 15, b"INIT.RPD", "DLL SAVED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $1202")
    disk_action(monitor, symbols, 9, b"INIT.RPD", "DLL LOADED")
    count = symbols["near_vars"] + 2 * (symbols["initial_far"] - symbols["initial_near"])
    monitor.wait_state(count, b"\x00")
    monitor.keyboard(b"\x86")
    monitor.wait_state(count, b"\x01")
    assert monitor.memory(symbols["module_count"]) == b"\x03"
    for source, dll, label in (
        (b"SHARED.PAS", b"SHARED.RPD", "SHARED"),
        (b"SHAREUSE.PAS", b"USE.RPD", "SHAREUSE"),
    ):
        disk_action(monitor, symbols, 0x89, source, "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_for(f"UNIT {label}")
        disk_action(monitor, symbols, 15, dll, "DLL SAVED")
        disk_action(monitor, symbols, 9, dll, "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0100")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        monitor.keyboard(b"\x86")
        monitor.wait_for("RESULT $0200")
    disk_action(monitor, symbols, 12, b"A.RPD", "DLL LOADED")
    disk_action(monitor, symbols, 0x89, b"PACKED.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("UNIT PACKED")
    disk_action(monitor, symbols, 15, b"PACKED.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PACKED.RPD", "DLL LOADED")
    disk_action(monitor, symbols, 0x89, b"WIDEINIT.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("UNIT WIDE")
    disk_action(monitor, symbols, 15, b"WIDEINIT.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"WIDEINIT.RPD", "DLL LOADED")


def state_reload_workflow(monitor, symbols):
    monitor.wait_for("F2 LOAD SOURCE")
    disk_action(monitor, symbols, 9, b"INIT.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $1201")
    disk_action(monitor, symbols, 9, b"WIDEINIT.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0316")
    disk_action(monitor, symbols, 9, b"USE.RPD", "ERROR $04")
    disk_action(monitor, symbols, 9, b"SHARED.RPD", "DLL LOADED")
    disk_action(monitor, symbols, 9, b"USE.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0100")
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0200")
    disk_action(monitor, symbols, 9, b"MANY.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("PROCEDURE COMPLETE")
    disk_action(monitor, symbols, 9, b"PACKED.RPD", "ERROR $04")
    disk_action(monitor, symbols, 12, b"PACKED.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $DC")


def save_expanded_imports(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    save_import_objects(monitor, symbols, (
        (b"FIRST_01.PAS", b"FIRST_01.RPD", "FIRST_01"),
        (b"SECOND.PAS", b"SECOND.RPD", "SECOND"),
        (b"THIRD.PAS", b"THIRD.RPD", "THIRD"),
        (b"CLIENT.PAS", b"CLIENT.RPD", "CLIENT"),
        (b"COMPACT.PAS", b"COMPACT.RPD", "CLIENT"),
        (b"SPARSE.PAS", b"SPARSE.RPD", "CLIENT"),
        (b"CLIENT2.PAS", b"CLIENT2.RPD", "CLIENT"),
        (b"COMPACT2.PAS", b"COMPACT2.RPD", "CLIENT"),
        (b"SPARSE2.PAS", b"SPARSE2.RPD", "CLIENT"),
    ))


def save_import_objects(monitor, symbols, objects):
    for source, object_name, unit_name in objects:
        disk_action(monitor, symbols, 0x89, source, "SOURCE LOADED")
        old_slot = monitor.memory(symbols["current_slot"])
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_emit"]]))
        assert monitor.memory(symbols["last_error"]) == b"\0", (source, monitor.screen())
        monitor.wait_for(f"UNIT {unit_name}")
        if source == b"CLIENT2.PAS":
            assert monitor.memory(symbols["current_slot"]) == old_slot
        disk_action(monitor, symbols, 15, object_name, "DLL SAVED")
        disk_action(monitor, symbols, 9, object_name, "DLL LOADED")


def reload_sparse_initializers(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    disk_action(monitor, symbols, 12, b"SPARSEBAD.RPD", "ERROR $06")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"SPARSE.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $13")
    disk_action(monitor, symbols, 12, b"SPARSE2.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $1C")
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $25")


def reload_expanded_imports(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    disk_action(monitor, symbols, 12, b"COMPACTBAD.RPD", "ERROR $06")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"COMPACT.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $09")
    disk_action(monitor, symbols, 12, b"CLIENT.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $12")
    disk_action(monitor, symbols, 12, b"COMPACT2.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $1B")
    disk_action(monitor, symbols, 12, b"CLIENT2.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x04"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $24")


def save_many_imports(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    save_import_objects(monitor, symbols, (
        (b"FIRST.PAS", b"FIRST.RPD", "FIRST"),
        (b"SECOND.PAS", b"SECOND.RPD", "SECOND"),
        (b"THIRD.PAS", b"THIRD.RPD", "THIRD"),
        (b"FOURTH.PAS", b"FOURTH.RPD", "FOURTH"),
        (b"MANYIMP.PAS", b"MANYIMP.RPD", "CLIENT"),
        (b"MANYIMP2.PAS", b"MANYIMP2.RPD", "CLIENT"),
        (b"SUBTRACT.PAS", b"SUBTRACT.RPD", "SUBTRACT"),
        (b"WIDESUB.PAS", b"WIDESUB.RPD", "WIDESUB"),
        (b"WIDEMUL.PAS", b"WIDEMUL.RPD", "WIDEMUL"),
        (b"SMALLMUL.PAS", b"SMALLMUL.RPD", "WIDEMUL"),
        (b"WIDEDIV.PAS", b"WIDEDIV.RPD", "WIDEMUL"),
        (b"SMALLDIV.PAS", b"SMALLDIV.RPD", "WIDEMUL"),
    ))


def reload_many_imports(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    disk_action(monitor, symbols, 12, b"MANYIMP.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x05"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $07")
    disk_action(monitor, symbols, 12, b"MANYIMP2.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x05"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $07")
    disk_action(monitor, symbols, 9, b"WIDESUB.RPD", "ERROR $04")
    disk_action(monitor, symbols, 12, b"WIDESUB.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x07"
    disk_action(monitor, symbols, 9, b"SUBOLD.RPD", "ERROR $06")
    assert monitor.memory(symbols["module_count"]) == b"\x07"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0101")
    disk_action(monitor, symbols, 12, b"WIDEMUL.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0202")
    disk_action(monitor, symbols, 9, b"SMALLMUL.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $003F")
    disk_action(monitor, symbols, 12, b"WIDEDIV.RPD", "DLL LOADED")
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0055")
    disk_action(monitor, symbols, 9, b"SMALLDIV.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0012")


def library_borrowed_pages_workflow(monitor, symbols):
    monitor.wait_for("CTRL-L LOAD LIBRARY")
    wide = (ROOT / "examples/wide.pas").read_bytes().upper().replace(b"\n", b"\r")
    for slot in range(4):
        name = f"DONOR{slot}".encode()
        source = wide.replace(b"UNIT WIDE;", b"UNIT " + name + b";")
        monitor.keyboard(b"\x87\x05")
        monitor.wait_for("CURSORS MOVE")
        for offset in range(0, len(source), 200):
            chunk = source[offset:offset + 200]
            monitor.keyboard(chunk)
            monitor.wait_state(symbols["edit_length"], (offset + len(chunk)).to_bytes(2, "little"))
        monitor.keyboard(b"\x03\x85")
        monitor.wait_for(f"UNIT {name.decode()}", last_line=True)
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    pages = symbols["module_pages"]
    high_window_page = (symbols["run_dll_end"] >> 8) - 2
    upper_page = symbols["parse_helpers_ram"] >> 8
    for slot, page in enumerate((high_window_page, high_window_page - 2,
                                 high_window_page - 4, upper_page)):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        monitor.keyboard(b"\x86")
        monitor.wait_state(pages + slot, bytes([page]))
        monitor.wait_for("RESULT $0316", last_line=True)
    for slot in range(3):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    disk_action(monitor, symbols, 0x89, b"CHECKD.PAS", "SOURCE LOADED")
    assert monitor.memory(pages + 3) == bytes([upper_page])
    disk_action(monitor, symbols, 12, b"DEP3.RPD", "DLL LOADED")
    assert monitor.memory(pages) == bytes([high_window_page])
    assert monitor.memory(pages + 3) == bytes([upper_page])
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $12", last_line=True)
    for slot in (0, 1, 2, 3):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0316", last_line=True)


def library_reload_workflow(monitor, symbols):
    def action(key, name, result):
        disk_action(monitor, symbols, key, name, result)

    monitor.wait_for("CTRL-L LOAD LIBRARY")
    action(0x89, b"CHECKD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    action(12, b"DEP0.RPD", "DLL LOADED")
    source_name = b"CHECKD.PAS\0"
    assert monitor.memory(symbols["source_filename"], len(source_name)) == source_name
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_disk"]]))
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
    monitor.keyboard(b"\x03")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    assert sum(bool(page) for page in monitor.memory(symbols["module_extensions"], 8)) == 3
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $18")
    # Every level must publish its own fingerprint after restoring a parent,
    # including the levels that staged extended objects.
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_state(symbols["runnable_slots"], b"\x80")
    assert monitor.memory(symbols["last_error"]) == b"\0"
    assert all(monitor.memory(symbols["module_pages"], 8))
    # Each restored parent must also reproduce every serialized byte.
    action(15, b"DEP0COPY.RPD", "DLL SAVED")
    action(12, b"D.RPD", "ERROR $03")
    monitor.wait_for("FILE D.RPD")
    action(12, b"FULLDEP.RPD", "ERROR $03")
    monitor.wait_for("FILE FULLDEP.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    action(12, b"DEP0.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $18", last_line=True)
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x07"
    action(12, b"D.RPD", "ERROR $03")
    monitor.wait_state(symbols["library_filename_offset"], b"\0")
    action(12, b"FULLDEP.RPD", "ERROR $0C")
    monitor.wait_for("FILE NO_FILE.RPD")
    action(12, b"DEP0.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $18", last_line=True)


def library_rollback_workflow(monitor, symbols):
    def action(key, name, result):
        disk_action(monitor, symbols, key, name, result)

    monitor.wait_for("CTRL-L LOAD LIBRARY")
    action(12, b"BADREL.RPD", "ERROR $06")
    monitor.wait_for("FILE BADREL.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"RESERVED.RPD", "ERROR $04")
    monitor.wait_for("FILE RESERVED.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"CYCLE.RPD", "IMPORT CYCLE.VALUE")
    monitor.wait_for("DEPENDENCY CYCLE")
    assert monitor.memory(symbols["source_diagnostic"]) == b"\0"
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"LOOP1.RPD", "IMPORT LOOP1.VALUE")
    monitor.wait_for("DEPENDENCY CYCLE")
    monitor.wait_for("FILE LOOP2.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"BADNAME.RPD", "IMPORT ?BAD.VALUE")
    monitor.wait_for("INVALID DEPENDENCY FILENAME")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"WRONG.RPD", "ERROR $04")
    monitor.wait_for("FILE ALIAS.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"BADCHAIN.RPD", "ERROR $0C")
    monitor.wait_for("FILE MISSING.RPD")
    action(12, b"OUTER.RPD", "ERROR $0C")
    monitor.wait_state(symbols["library_filename_offset"], b"\x40")
    monitor.wait_for("FILE MISSING.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    assert monitor.memory(symbols["current_slot"]) == b"\xff"
    assert monitor.memory(symbols["module_pages"], 8) == bytes(8)
    assert monitor.memory(symbols["module_extensions"], 8) == bytes(8)
    count = symbols["execution_pages"]
    assert monitor.memory(symbols["execution_page_flags"], count) == bytes(count)
    action(12, b"BADTYPE.RPD", "IMPORT A.VALUE")
    monitor.wait_for("SIGNATURE MISMATCH")
    monitor.wait_for("FILE BADTYPE.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"BADPROV.RPD", "IMPORT STATE.READ")
    monitor.wait_for("SIGNATURE MISMATCH")
    monitor.wait_for("FILE BADPROV.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    assert monitor.memory(symbols["active_providers"]) == b"\0"
    for key in (9, 12):
        action(key, b"OLDPROC.RPD", "IMPORT NO_FILE.RUN")
        monitor.wait_for("SIGNATURE MISMATCH")
        assert monitor.memory(symbols["module_count"]) == b"\0"
    monitor.wait_for("FILE OLDPROC.RPD")
    monitor.wait_state(symbols["library_filename_offset"], b"\0")
    action(12, b"BROKENROOT.RPD", "ERROR $06")
    monitor.wait_for("FILE BROKEN.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    action(12, b"D.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x04"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $20")
    action(12, b"USE.RPD", "DLL LOADED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0100")
    count = symbols["execution_pages"]
    occupied = monitor.memory(symbols["execution_page_flags"], count)
    action(12, b"BADCHAIN.RPD", "ERROR $0C")
    monitor.wait_for("FILE MISSING.RPD")
    assert monitor.memory(symbols["module_count"]) == b"\x06"
    assert monitor.memory(symbols["current_slot"]) == b"\x05"
    assert monitor.memory(symbols["execution_page_flags"], count) == occupied
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0200")
    action(12, b"USE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x06"
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0300")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        monitor.keyboard(b"\x86")
        monitor.wait_for("RESULT $0400")

    # The shared owner remains referenced even when every code page is parked.
    monitor.keyboard(b"\x8b")
    monitor.wait_for("LINKED RAM RELEASED")
    for slot in range(5):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.keyboard(b"\x15")
    monitor.wait_for("ERROR $11")
    monitor.wait_state(symbols["current_slot"], b"\x04")

    # Unload the unrelated root. Rollback must remove a new child that
    # reuses this hole while preserving the two pre-existing higher slots.
    for slot in (5, 0, 1, 2, 3):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    monitor.wait_state(symbols["current_slot"], b"\x04")
    monitor.wait_state(symbols["module_slots"], b"\x37")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x17")
    monitor.wait_for(" SHAREUSE PARKED")
    listing = monitor.screen()
    assert ">SHARED PARKED" in listing
    assert " D PARKED" not in listing
    action(12, b"BADCHAIN.RPD", "ERROR $0C")
    monitor.wait_state(symbols["module_slots"], b"\x37")
    assert monitor.memory(symbols["module_extensions"] + 3) == b"\0"
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\x05")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0500" if "readyos_token" in symbols else "RESULT $0400")
    action(12, b"D.RPD", "DLL LOADED")
    monitor.wait_state(symbols["module_slots"], b"\x3f")
    assert monitor.memory(symbols["current_slot"]) == b"\x03"
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $20")

    # Release a provider while D remains linked and run D to fetch it again.
    pages = monitor.memory(symbols["module_pages"], 8)
    assert pages[0] and pages[3]
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\x04")
    for slot in (5, 0):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.keyboard(b"\x12")
    monitor.wait_for("DLL RAM RELEASED")
    assert monitor.memory(symbols["module_pages"], 8) == b"\0" + pages[1:]
    for slot in (1, 2, 3):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    monitor.keyboard(b"\x86")
    monitor.wait_state(symbols["module_pages"], pages)
    monitor.wait_for("RESULT $20")


def library_replacement_workflow(monitor, symbols):
    def action(key, name, expected):
        disk_action(monitor, symbols, key, name, expected)

    monitor.wait_for("CTRL-L LOAD LIBRARY")
    action(12, b"D.RPD", "DLL LOADED")
    action(0x89, b"CHECKD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85\x86")
    monitor.wait_for("RESULT $40")
    pages = monitor.memory(symbols["module_pages"], 8)
    fingerprints = [monitor.memory(symbols[name], 5) for name in ("module_sum", "module_sum_hi")]
    action(9, b"RENBAD.RPD", "EXPECTED EXPORT D.VALUE")
    monitor.wait_for("NAME OR ORDER CHANGED")
    assert monitor.memory(symbols["module_pages"], 8) == pages
    for filename, message, reason, error_file in (
        (b"RENBAD.RPD", "EXPECTED EXPORT D.VALUE", "NAME OR ORDER CHANGED", "RENBAD.RPD"),
        (b"TYPEBAD.RPD", "IMPORT EXTRA.VALUE", "SIGNATURE MISMATCH", "TYPEBAD.RPD"),
        (b"LIVECYCLE.RPD", "IMPORT B.VALUE", "DEPENDENCY CYCLE", "LIVECYCLE.RPD"),
        (b"CHILDCYCLE.RPD", "IMPORT B.VALUE", "DEPENDENCY CYCLE", "BACKEDGE.RPD"),
        (b"LIVESELF.RPD", "IMPORT A.VALUE", "IMPORTS ITS OWN UNIT", "LIVESELF.RPD"),
    ):
        action(12, filename, message)
        monitor.wait_for(reason)
        monitor.wait_for("FILE " + error_file, last_line=True)
        assert monitor.memory(symbols["source_diagnostic"]) == b"\0"
        assert monitor.memory(symbols["module_count"]) == b"\x05"
        assert monitor.memory(symbols["current_slot"]) == b"\x04"
        assert monitor.memory(symbols["module_pages"], 8) == pages
        for name, fingerprint in zip(("module_sum", "module_sum_hi"), fingerprints):
            assert monitor.memory(symbols[name], 5) == fingerprint
    monitor.keyboard(b"\x8b")
    monitor.wait_state(symbols["module_pages"], bytes(8))
    monitor.keyboard(b"\x86")
    monitor.wait_state(symbols["runnable_slots"], b"\x10")
    monitor.wait_for("RESULT $40")
    action(12, b"NEWROOT.RPD", "DLL LOADED")
    monitor.wait_state(symbols["current_slot"], b"\x03")
    assert monitor.memory(symbols["module_count"]) == b"\x06"
    assert monitor.memory(symbols["module_pages"] + 4) == pages[4:5]
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\x04")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $18")


def run_monitor(disk, image, symbols, workflow, *, reu_kib=16384, vice_args=(), log_directory=None):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    args = [os.environ.get("VICE", "x64sc"), "-default", "-console", "-warp",
            "+sound", "-reu", "-reusize", str(reu_kib), "-drive8type", "1581",
            "-drive8truedrive", "-binarymonitor", "-binarymonitoraddress",
            f"ip4://127.0.0.1:{port}"]
    args.extend(vice_args)
    if image is None:
        args.extend(["-8", str(disk)])
    elif image == disk:
        args.extend(["-autostart", str(image)])
    else:
        args.extend(["-8", str(disk), "-autostartprgmode", "1", "-autostart", str(image)])
    boot = image.suffix[1:] if image is not None else (
        "readyos-basic" if "readyos_token" in symbols else "standalone-basic"
    )
    log_directory = ROOT / "build" if log_directory is None else log_directory
    log_path = log_directory / f"{workflow.__name__}-{boot}.log"
    with log_path.open("w") as log, subprocess.Popen(
            args, stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            with connect(port, process) as connection:
                monitor = Monitor(connection)
                with monitor.stream:
                    workflow(monitor, symbols)
        finally:
            if process.poll() is None:
                process.terminate()


def symbols_for(image):
    return {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", image.with_suffix(".sym").read_text())}


def with_object_checksum(payload):
    total = rolling = 0
    for value in payload:
        total = (total + value) & 0xff
        rolling = (rolling + total) & 0xff
    return bytes(payload) + bytes([total, rolling])


def main():
    disk = ROOT / "build/runtimepascal-readyos.d81"
    symbols = symbols_for(disk)
    limit = symbols["source_limit"]
    if not os.environ.get("RP_DISK_ONLY"):
        run_monitor(disk, disk, symbols, workflow)
        print("VICE ReadyOS D81: boot, edit, build, run, release, resume and workspace reclaim passed")
        with tempfile.TemporaryDirectory(prefix="rp-overflow-") as directory:
            scratch = Path(directory) / disk.name
            shutil.copyfile(disk, scratch)
            run_monitor(scratch, scratch, symbols, shared_extensions_resume, reu_kib=1024)
        print("VICE ReadyOS D81: eight full extensions survived disk reload and launcher resume")
    with tempfile.TemporaryDirectory(prefix="rp-source-") as directory:
        stage = Path(directory)
        examples = {name: (ROOT / f"examples/{name}.pas").read_bytes()
                    for name in ("a", "b", "c", "d", "d2")}
        examples["a"] = examples["a"].replace(b"\n", b"\r\n")
        # Exercise the maximum source length and normalized LF in a disk read.
        examples["d2"] = examples["d2"].ljust(limit)
        increment_source = (b"unit Incr; interface function Value: word; implementation "
                            b"var n: reu word; function Value: word; "
                            b"begin n := n + 1; Value := n end; end.")
        wide_increment = (ROOT / "examples/wide.pas").read_bytes()
        wide_increment = wide_increment.replace(b"var n: word;", b"var n: word; var r: reu word;")
        wide_increment = wide_increment.replace(b"  Tail := 16", b"  r := r + 1;\n  Tail := 16 + r")
        wide_increment = wide_increment.replace(b": word", b": integer").replace(b": reu word", b": reu integer")
        wide_increment = wide_increment.replace(b"a: integer; b: integer", b"a, b: integer")
        wide_increment = wide_increment.replace(
            b"var n: integer; var r: reu integer;",
            b"var n: integer; var r: reu integer;\nfunction Step: integer; forward;",
        ).replace(b"16 + r", b"16 + Step()")
        wide_increment = wide_increment.removesuffix(b"end.\n") + (
            b"function Step: integer; begin Step := r end;\nend.\n"
        )
        wide_procedure = wide_increment.replace(
            b"implementation", b"procedure Noop;\nimplementation", 1).replace(b"Tail := 16", b"Tail := 32")
        wide_procedure = wide_procedure.removesuffix(b"end.\n") + b"procedure Noop; begin end; end."
        wide_subtraction = (ROOT / "examples/wide.pas").read_bytes().replace(b"unit Wide;", b"unit WideSub;")
        wide_subtraction = wide_subtraction.replace(b"Sum(256, 2) + Tail()", b"Sum(256, (2)) - (Tail())")
        wide_subtraction = wide_subtraction.replace(b"a + b + a + b + a + b", b"a - b + a - b + a - b")
        wide_subtraction = wide_subtraction.replace(b"Tail := 16", b"Tail := (Subtract.Value() - 0) + 250")
        wide_multiply = wide_subtraction.replace(b"unit WideSub;", b"unit WideMul;")
        wide_multiply = wide_multiply.replace(b"Sum(256, (2)) - (Tail())", b"2 * (Sum(256, (2)) - Tail())")
        small_multiply = (
            b"unit WideMul; interface function Value: word; function Sum(a: word; b: word): word; "
            b"function Tail: word; implementation function Value: word; begin Value := (7 * 1) * Tail() end; "
            b"function Sum(a: word; b: word): word; begin Sum := a + b end; "
            b"function Tail: word; begin Tail := 9 end; end."
        )
        wide_division = wide_multiply.replace(b"2 * (Sum(256, (2)) - Tail())", b"(Sum(256, (2)) - Tail()) div 3")
        small_division = small_multiply.replace(b"(7 * 1) * Tail()", b"257 div (Tail() + 7) + 5 mod 3")
        procedure = b"unit Noop; interface procedure Run; implementation procedure Run; begin end; end."
        initialized = (b"unit Init; interface function Value: word; implementation "
                       b"var Count: word; var Seed, Spare: reu word = $1200; "
                       b"function Value: word; begin Count := Count + 1; Value := Seed + Count end; end.")
        packed_source = (b"unit Packed; interface function Value: byte; implementation "
                         b"function Value: byte; begin Value := " +
                         b" + ".join([b"A.Value()"] * 22) + b" end; end.")
        imported_sources = expanded_import_fixtures()
        expanded_files = {f"{name}.pas": imported_sources[name].encode("ascii")
                          for name in ("first", "second", "third", "client")}
        expanded_files["client2.pas"] = imported_sources["wide"].encode("ascii")
        expanded_files["compact.pas"] = imported_sources["compact"].encode("ascii")
        expanded_files["compact2.pas"] = imported_sources["compact_wide"].encode("ascii")
        expanded_files["sparse.pas"] = imported_sources["sparse"].encode("ascii")
        expanded_files["sparse2.pas"] = imported_sources["sparse_wide"].encode("ascii")
        expanded_files["first_01.pas"] = expanded_files.pop("first.pas")
        expanded_files = {name: source.replace(b"First", b"First_01")
                          for name, source in expanded_files.items()}
        for hosted in (True, False):
            scratch = stage / "source.d81"
            shutil.copyfile(disk, scratch)
            files = {f"{name}.pas": text for name, text in examples.items()}
            files.update({"long.pas": b" " * (limit + 1), "binary.pas": b"UNIT\0",
                          "inc.pas": increment_source, "wideinc.pas": wide_increment,
                          "wideproc.pas": wide_procedure, "proc.pas": procedure,
                          "packed.pas": packed_source, "init.pas": initialized,
                          "wideinit.pas": (ROOT / "examples/wide.pas").read_bytes().replace(
                              b"var n: word;", b"var n: word = 9;")})
            files.update(expanded_files)
            files.update({f"page{count}.pas": b"#" * count for count in (255, 256, 257)})
            files["linkfail.pas"] = b" " * (limit - 255) + examples["d"].replace(b"A.Value()", b"No_Unit.No_Value()")
            files["renfail.pas"] = b" " * 256 + examples["d"].replace(b"function Value", b"function Other").replace(
                b"begin Value :=", b"begin Other :=")
            files["forward.pas"] = b" " * 256 + examples["d"].replace(
                b"implementation", b"implementation\nprocedure Step; forward;", 1
            )
            for count in (symbols["max_terms"], symbols["max_terms"] + 1):
                files[f"terms{count}.pas"] = examples["d"].replace(
                    b"A.Value() + B.Value() + C.Value() + 1", b" + ".join([b"1"] * count))
            files["acycle.pas"] = b" " * 256 + examples["a"].replace(b":= 10", b":= C.Value() + D.Value()")
            files["editor.pas"] = EDITOR_FIND_SOURCE.ljust(limit, b" ")
            for name, data in files.items():
                if name.removesuffix(".pas") in examples:
                    disk_command(scratch, "-delete", name)
                source = stage / name
                source.write_bytes(data)
                disk_command(scratch, "-write", source, name + ",s")
            image = scratch if hosted else ROOT / "build/runtimepascal.prg"
            target_symbols = symbols if hosted else symbols_for(image)
            run_monitor(scratch, image, target_symbols, disk_workflow)
            run_monitor(scratch, image, target_symbols, editor_find_workflow)
            saved_editor = stage / "editor.out"
            disk_command(scratch, "-read", "editor.out,s", saved_editor)
            assert saved_editor.read_bytes() == files["editor.pas"]
            revision = stage / "revision.pas"
            revision.write_bytes(examples["a"].replace(b"\r\n", b"\r"))
            disk_command(scratch, "-write", revision, "revision.pas,s")
            run_monitor(scratch, image, target_symbols, source_update_workflow)
            updated = stage / "updated.pas"
            disk_command(scratch, "-read", "revision.pas,s", updated)
            assert updated.read_bytes() == revision.read_bytes() + b"  "
            for recovery_name in ("+rp.new", "+rp.bak"):
                disk_command(scratch, "-write", revision, recovery_name + ",s")
                run_monitor(scratch, image, target_symbols, source_update_collision_workflow)
                disk_command(scratch, "-read", recovery_name + ",s", updated)
                assert updated.read_bytes() == revision.read_bytes()
                disk_command(scratch, "-read", "revision.pas,s", updated)
                assert updated.read_bytes() == revision.read_bytes() + b"  "
                disk_command(scratch, "-delete", recovery_name + ",s")
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), procedure_and_state_disk_workflow)
            saved = stage / "saved"
            disk_command(scratch, "-read", "init.rpd,s", saved)
            init = saved.read_bytes()
            assert len(init) == 514 and init[256:259] == b"RP\x1b"
            assert init[0x1f2:0x1f4] == b"\x00\x12"
            assert init[0x1f4:0x1f6] == b"\0\0"
            disk_command(scratch, "-read", "wideinit.rpd,s", saved)
            wide_init = saved.read_bytes()
            assert len(wide_init) == 770 and wide_init[256:259] == b"RP\x1c"
            assert wide_init[0x1e0:0x1e2] == b"\x09\x00"
            disk_command(scratch, "-read", "proc.rpd,s", saved)
            procedure_file = saved.read_bytes()
            assert len(procedure_file) == 514 and procedure_file[256:260] == b"RP\x0b\x03"
            disk_command(scratch, "-read", "many.rpd,s", saved)
            many = saved.read_bytes()
            assert len(many) == 514 and many[256:261] == b"RP\x0d\x67\x21"
            disk_command(scratch, "-read", "packed.rpd,s", saved)
            packed = saved.read_bytes()
            assert len(packed) == 770 and packed[256:259] == b"RP\x0e" and packed[260] == 64
            disk_command(scratch, "-read", "saved.pas,s", saved)
            assert saved.read_bytes() == examples["d"].replace(b"\n", b"\r")
            disk_command(scratch, "-read", "a.pas,s", saved)
            assert saved.read_bytes() == examples["a"]
            for name in ("a", "b", "c", "d"):
                disk_command(scratch, "-read", name + ".rpd,s", saved)
                binary = saved.read_bytes()
                assert len(binary) == 514 and binary[256:259] == b"RP\x07"
                assert binary[binary[259]:256] == bytes(256 - binary[259])
            disk_command(scratch, "-read", "dshort.rpd,s", saved)
            compact = saved.read_bytes()
            assert compact == binary[256:512] + b"\xff" + binary[:binary[259]] + binary[-2:]
            disk_command(scratch, "-read", "dfull.rpd,s", saved)
            assert saved.read_bytes() == binary
            for name, payload in (
                ("shorttr", compact[:-1]),
                ("shortck", compact[:-1] + bytes([compact[-1] ^ 1])),
                ("shortex", compact + b"\0"),
                ("shortsz", compact[:3] + b"\x81" + compact[4:]),
            ):
                saved.write_bytes(payload)
                disk_command(scratch, "-write", saved, name + ".rpd,s")
            legacy = bytearray(binary[:512])
            legacy[258] = 6
            legacy[255] = 0xa5
            damaged = bytearray(binary)
            damaged[1] ^= 1
            rolling = bytearray(binary)
            # Preserve the plain sum and invalidate the rolling sum using
            # only canonical padding bytes.
            rolling[254:256] = b"\x01\xff"
            bad_reloc = bytearray(binary[:512])
            bad_reloc[0x1c0] = 0
            bad_abi = bytearray(binary[:512])
            bad_abi[0x110] = ord("x")
            disk_command(scratch, "-read", "wide.rpd,s", saved)
            wide = saved.read_bytes()
            assert len(wide) == 770 and wide[256:259] == b"RP\x08"
            assert wide == with_object_checksum(wide[:-2])
            assert wide[512 + wide[259]:768] == bytes(256 - wide[259])
            padded_wide = bytearray(wide[:-2])
            padded_wide[-1] = 0xa5
            padded_wide = with_object_checksum(padded_wide)
            bad_wide = bytearray(wide[:-2])
            bad_wide[0x200] ^= 1
            bad_entry = bytearray(wide[:-2])
            bad_entry[0x10f] = 1       # first export must begin at offset zero
            disk_command(scratch, "-read", "inc.rpd,s", saved)
            increment = saved.read_bytes()
            assert len(increment) == 514 and increment[256:259] == b"RP\x09"
            assert increment[0x1c1] == 0x87
            bad_increment = bytearray(increment[:-2])
            bad_increment[258] = 7
            # The wider source exercises both the new relocation and v10 serialization.
            disk_command(scratch, "-read", "wideinc.rpd,s", saved)
            extended_increment = saved.read_bytes()
            assert len(extended_increment) == 770 and extended_increment[256:259] == b"RP\x0a"
            disk_command(scratch, "-read", "widepr.rpd,s", saved)
            proc_wide = saved.read_bytes()
            assert len(proc_wide) == 770 and proc_wide[256:259] == b"RP\x0c"
            # Reuse generated import tables to exercise disk failures before publish.
            cycle = bytearray(binary[:512])
            cycle[0x106:0x10e] = b"cycle\0\0\0"
            cycle[0x138:0x140] = b"cycle\0\0\0"
            loop1 = bytearray(cycle)
            loop1[0x106:0x10e] = b"loop1\0\0\0"
            loop1[0x138:0x140] = b"loop2\0\0\0"
            loop2 = bytearray(loop1)
            loop2[0x106:0x10e] = b"loop2\0\0\0"
            loop2[0x138:0x140] = b"loop1\0\0\0"
            bad_name = bytearray(cycle)
            bad_name[0x138:0x140] = b"/bad\0\0\0\0"
            wrong = bytearray(binary[:512])
            wrong[0x138:0x140] = b"alias\0\0\0"
            bad_chain = bytearray(binary[:512])
            bad_chain[0x138:0x140] = b"wide\0\0\0\0"
            bad_chain[0x148] = 2       # Wide.Value returns word.
            bad_chain[0x149:0x151] = b"missing\0"
            inner = bytearray(bad_chain)
            inner[0x106:0x10e] = b"inner\0\0\0"
            outer = bytearray(binary[:512])
            outer[0x138:0x140] = b"inner\0\0\0"
            broken_root = bytearray(binary[:512])
            broken_root[0x138:0x140] = b"broken\0\0"
            bad_type = bytearray(binary[:512])
            bad_type[0x138 + 16] = 2
            bad_type[0x149:0x151] = b"no_file\0"
            bad_provider = bytearray(bad_type)
            bad_provider[0x138:0x149] = b"state\0\0\0read\0\0\0\0\x01"
            old_procedure_call = bytearray(binary[:512])
            old_procedure_call[0x138:0x149] = b"no_file\0run\0\0\0\0\0\x03"
            bad_export = bytearray(binary[:512])
            bad_export[0x140:0x148] = b"wrong\0\0\0"
            for filename, contents in (
                ("cycle.rpd", with_object_checksum(cycle)),
                ("loop1.rpd", with_object_checksum(loop1)),
                ("loop2.rpd", with_object_checksum(loop2)),
                ("badname.rpd", with_object_checksum(bad_name)),
                ("wrong.rpd", with_object_checksum(wrong)),
                ("alias.rpd", wide),
                ("badchain.rpd", with_object_checksum(bad_chain)),
                ("inner.rpd", with_object_checksum(inner)),
                ("outer.rpd", with_object_checksum(outer)),
                ("brokenroot.rpd", with_object_checksum(broken_root)),
                ("badtype.rpd", with_object_checksum(bad_type)),
                ("badprov.rpd", with_object_checksum(bad_provider)),
                ("oldproc.rpd", with_object_checksum(old_procedure_call)),
                ("badexp.rpd", with_object_checksum(bad_export)),
                ("incold.rpd", with_object_checksum(bad_increment)),
                ("badwide.rpd", bytes(bad_wide) + wide[-2:]),
                ("padwide.rpd", padded_wide),
                ("shortwid.rpd", wide[:512] + wide[-2:]),
                ("badentry.rpd", with_object_checksum(bad_entry)),
                ("legacy.rpd", with_object_checksum(legacy)),
                ("broken.rpd", damaged),
                ("rolling.rpd", rolling),
                ("short.rpd", binary[:-1]),
                ("long.rpd", binary + b"\0"),
                ("badrel.rpd", with_object_checksum(bad_reloc)),
                ("badabi.rpd", with_object_checksum(bad_abi)),
            ):
                saved.write_bytes(contents)
                disk_command(scratch, "-write", saved, filename + ",s")
            disk_command(scratch, "-read", "b.rpd,s", saved)
            chain_link = saved.read_bytes()[:-2]
            disk_command(scratch, "-read", "a.rpd,s", saved)
            chain_leaf = saved.read_bytes()[:-2]
            extra = bytearray(chain_leaf)
            extra[0x106:0x10e] = b"extra\0\0\0"
            new_root = bytearray(chain_link)
            new_root[0x106:0x10e] = b"d\0\0\0\0\0\0\0"
            new_root[0x138:0x140] = b"extra\0\0\0"
            type_bad = bytearray(new_root)
            type_bad[0x148] = 2
            rename_bad = bytearray(new_root)
            rename_bad[0x110] = ord("x")
            rename_bad[0x138:0x140] = b"no_file\0"
            reserved = bytearray(rename_bad)
            reserved[0x106:0x10e] = b"state\0\0\0"
            full_dep = bytearray(new_root)
            full_dep[0x106:0x10e] = b"dep7\0\0\0\0"
            full_dep[0x138:0x140] = b"no_file\0"
            live_cycle = bytearray(binary[:512])
            live_cycle[0x106:0x10e] = b"a\0\0\0\0\0\0\0"
            live_cycle[0x138:0x140] = b"extra\0\0\0"
            live_cycle[0x149:0x151] = b"b\0\0\0\0\0\0\0"
            live_cycle[0x15a:0x162] = b"no_file\0"
            child_cycle = bytearray(chain_link)
            child_cycle[0x106:0x10e] = live_cycle[0x106:0x10e]
            child_cycle[0x138:0x140] = b"backedge"
            backedge = bytearray(live_cycle)
            backedge[0x106:0x10e] = b"backedge"
            backedge[0x138:0x140] = b"b\0\0\0\0\0\0\0"
            backedge[0x149:0x151] = b"no_file\0"
            live_self = bytearray(live_cycle)
            live_self[0x138:0x140] = live_self[0x106:0x10e]
            for filename, contents in (("extra", extra), ("newroot", new_root),
                                       ("typebad", type_bad), ("renbad", rename_bad),
                                       ("reserved", reserved), ("fulldep", full_dep),
                                       ("livecycle", live_cycle), ("childcycle", child_cycle),
                                       ("backedge", backedge), ("liveself", live_self)):
                saved.write_bytes(with_object_checksum(contents))
                disk_command(scratch, "-write", saved, filename + ".rpd,s")
            for depth in range(8):
                chain = bytearray(chain_link if depth < 7 else chain_leaf)
                chain[0x106:0x10e] = f"dep{depth}".encode().ljust(8, b"\0")
                if depth < 7:
                    chain[0x138:0x140] = f"dep{depth+1}".encode().ljust(8, b"\0")
                if depth in (0, 3, 5):
                    # An extended parent jumps to the original body on its second page.
                    # Its saved frame must survive a child with a different page count.
                    chain.extend(chain[:256])
                    chain[:256] = bytes(256)
                    chain[:3] = b"\x4c\x00\x01"
                    chain[258] = 8
                    relocations = chain[260] * 2
                    chain[0x1c2:0x1c2 + relocations] = chain[0x1c0:0x1c0 + relocations]
                    chain[0x1c0:0x1c2] = b"\x01\x84"
                    for offset in range(0x1c3, 0x1c2 + relocations, 2):
                        chain[offset] |= 0x40
                    chain[260] += 1
                elif depth == 1:
                    chain[258] = 6
                saved.write_bytes(with_object_checksum(chain))
                disk_command(scratch, "-write", saved, f"dep{depth}.rpd,s")
            for name in ("a.pas", "b.pas", "c.pas", "d.pas", "wide.pas", "inc.pas", "wideinc.pas", "wideproc.pas", "proc.pas", "packed.pas", "callmany.pas", "shared.pas", "shareuse.pas", "saved.pas"):
                disk_command(scratch, "-delete", name)
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), dll_workflow)
            disk_command(scratch, "-read", "copy.rpd,s", saved)
            assert saved.read_bytes() == with_object_checksum(legacy)
            disk_command(scratch, "-read", "wcanon.rpd,s", saved)
            assert saved.read_bytes() == wide
            disk_command(scratch, "-read", "wlegacy.rpd,s", saved)
            assert saved.read_bytes() == padded_wide
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), state_reload_workflow)
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), library_rollback_workflow)
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), library_replacement_workflow)
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), library_borrowed_pages_workflow)
            run_monitor(scratch, image, symbols if hosted else symbols_for(image), library_reload_workflow)
            disk_command(scratch, "-read", "dep0copy.rpd,s", saved)
            copied = saved.read_bytes()
            disk_command(scratch, "-read", "dep0.rpd,s", saved)
            assert copied == saved.read_bytes()
            target_symbols = symbols if hosted else symbols_for(image)
            run_monitor(scratch, image, target_symbols, save_expanded_imports)
            disk_command(scratch, "-read", "first_01.rpd,s", saved)
            assert saved.read_bytes()[0x106:0x10e] == b"first_01"
            for filename, version, size in (
                ("client.rpd", 15, 514), ("client2.rpd", 16, 770),
                ("compact.rpd", 17, 514), ("compact2.rpd", 18, 770),
            ):
                disk_command(scratch, "-read", filename + ",s", saved)
                expanded = saved.read_bytes()
                assert len(expanded) == size and expanded[258] == version and expanded[261] == 10
            malformed = bytearray(expanded[:-2])
            assert malformed[0x138] == 3
            malformed[0x151] = 3   # first import references a nonexistent unit ID
            saved.write_bytes(with_object_checksum(malformed))
            disk_command(scratch, "-write", saved, "compactbad.rpd,s")
            for filename, version, size in (("sparse.rpd", 29, 514), ("sparse2.rpd", 30, 770)):
                disk_command(scratch, "-read", filename + ",s", saved)
                sparse = saved.read_bytes()
                assert len(sparse) == size and sparse[258] == version
                assert sparse[0x1f9:0x200] == bytes([0, 8, 0, 18, 2, 0, 2])
            malformed = bytearray(sparse[:-2])
            malformed[0x1fc] = 0
            saved.write_bytes(with_object_checksum(malformed))
            disk_command(scratch, "-write", saved, "sparsebad.rpd,s")
            run_monitor(scratch, image, target_symbols, reload_expanded_imports)
            run_monitor(scratch, image, target_symbols, reload_sparse_initializers)
            many_sources = many_import_fixtures()
            for name, fixture in (("first", "first"), ("second", "second"), ("third", "third"),
                                  ("fourth", "fourth"), ("manyimp", "client"), ("manyimp2", "wide")):
                if name in ("second", "third"):
                    disk_command(scratch, "-delete", name + ".pas")
                    disk_command(scratch, "-delete", name + ".rpd")
                saved.write_text(many_sources[fixture], encoding="ascii")
                disk_command(scratch, "-write", saved, name + ".pas,s")
            saved.write_bytes(wide_subtraction)
            disk_command(scratch, "-write", saved, "widesub.pas,s")
            saved.write_bytes(wide_multiply)
            disk_command(scratch, "-write", saved, "widemul.pas,s")
            saved.write_bytes(small_multiply)
            disk_command(scratch, "-write", saved, "smallmul.pas,s")
            for filename, content in (("widediv", wide_division), ("smalldiv", small_division)):
                saved.write_bytes(content)
                disk_command(scratch, "-write", saved, filename + ".pas,s")
            run_monitor(scratch, image, target_symbols, save_many_imports)
            for name, version, size in (("manyimp", 19, 514), ("manyimp2", 20, 770)):
                disk_command(scratch, "-read", name + ".rpd,s", saved)
                payload = saved.read_bytes()
                assert len(payload) == size and payload[258] == version and payload[261] == 13
            disk_command(scratch, "-read", "subtract.rpd,s", saved)
            payload = saved.read_bytes()
            assert len(payload) == 514 and payload[258] == 21 and payload[0x138] == 0
            disk_command(scratch, "-read", "widesub.rpd,s", saved)
            downgraded = bytearray(saved.read_bytes()[:-2])
            assert len(downgraded) == 768 and downgraded[258] == 22 and downgraded[261] == 1
            downgraded[258] = 20       # Same layout, but SBC abs was added in v21.
            saved.write_bytes(with_object_checksum(downgraded))
            disk_command(scratch, "-write", saved, "subold.rpd,s")
            disk_command(scratch, "-read", "widemul.rpd,s", saved)
            payload = saved.read_bytes()
            assert len(payload) == 770 and payload[258] == 24 and payload[261] == 1
            disk_command(scratch, "-read", "smallmul.rpd,s", saved)
            payload = saved.read_bytes()
            assert len(payload) == 514 and payload[258] == 23 and payload[261] == 0
            for filename, version, size in (("widediv", 26, 770), ("smalldiv", 25, 514)):
                disk_command(scratch, "-read", filename + ".rpd,s", saved)
                payload = saved.read_bytes()
                assert len(payload) == size and payload[258] == version
            run_monitor(scratch, image, target_symbols, reload_many_imports)
            print(f"VICE {'ReadyOS' if hosted else 'standalone'} source, DLL and shared-state disk round trips passed")


if __name__ == "__main__":
    main()
