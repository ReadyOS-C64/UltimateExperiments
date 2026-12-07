"""Rehearse the physical acceptance run against the distributed D81."""
import shutil
import tempfile
from pathlib import Path

from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for, with_object_checksum
from vice import assembly_wide_relocation_source, statement_capacity_source, unit


def build(monitor, symbols, filename):
    disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
    assert monitor.memory(symbols["last_error"]) == b"\0", filename
    assert monitor.memory(symbols["source_filename"], len(filename) + 1) == filename + b"\0"
    monitor.keyboard(b"\x85")
    if "indexed_gateway_emit_bytes" not in symbols:
        monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_emit"]]))
    # Emit becomes active before the candidate object has been finalized.
    monitor.wait_state(symbols["term_paging"], b"\0", timeout=25)
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(symbols["last_error"]) == b"\0"


def run(monitor, value):
    monitor.keyboard(b"\x86")
    monitor.wait_for(f"RESULT ${value}", last_line=True)


def release(monitor, symbols):
    monitor.keyboard(b"\x8b")
    monitor.wait_state(symbols["module_pages"], bytes(8))
    monitor.wait_for("LINKED RAM RELEASED")


def run_export(monitor, symbols, name, expected=None, *, arguments=()):
    monitor.keyboard(bytes([symbols["key_run_export"]]))
    monitor.wait_for("EXPORT (STOP CANCELS):", last_line=True)
    monitor.keyboard(name)
    for index, argument in enumerate(arguments):
        monitor.wait_state(symbols["disk_char"], bytes([2 * index]))
        monitor.wait_for("ARG HEX (STOP CANCELS):", last_line=True)
        monitor.keyboard(argument)
    monitor.wait_state(symbols["source_action"], b"\0")
    if expected is not None:
        monitor.wait_for(expected, last_line=True)


def acceptance_build(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["emit_cached"]) == b"\x00"
    for unit in ("A", "B", "C", "D"):
        build(monitor, symbols, f"{unit}.PAS".encode())
    run(monitor, "20")
    assert monitor.memory(symbols["emit_cached"]) == b"\x01"
    build(monitor, symbols, b"CHECKD.PAS")
    run(monitor, "40")
    caller_page = symbols["module_pages"] + 4
    fingerprint = tuple(monitor.memory(symbols[key] + 4) for key in ("module_sum", "module_sum_hi"))
    for source, direct, via_caller in ((b"D2.PAS", "21", "42"),
                                       (b"D.PAS", "20", "40"),
                                       (b"D2.PAS", "21", "42")):
        previous_page = monitor.memory(caller_page)[0]
        build(monitor, symbols, source)
        if symbols["var_names"] >> 8 <= previous_page < symbols["placement_ram"] >> 8:
            assert monitor.memory(caller_page) == b"\0"
        else:
            assert monitor.memory(caller_page) == bytes([previous_page])
        run(monitor, direct)
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], b"\x04")
        run(monitor, via_caller)
        assert monitor.memory(caller_page) != b"\0"
        assert tuple(monitor.memory(symbols[key] + 4) for key in ("module_sum", "module_sum_hi")) == fingerprint
    release(monitor, symbols)
    run(monitor, "42")
    for slot, unit in ((4, "CHECKD"), (0, "A"), (1, "B"), (2, "C"), (3, "D")):
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        key = symbols["key_save_dll" if unit == "D" else "key_save_compact"]
        disk_action(monitor, symbols, key, f"{unit}.RPD".encode(), "DLL SAVED")
        if unit != "D":
            monitor.keyboard(b"\x8c")
    # Read through the drive again so its final directory update reaches D81.
    disk_action(monitor, symbols, 9, b"D.RPD", "DLL LOADED")
    build(monitor, symbols, b"SEEDED.PAS")
    run(monitor, "0015")
    run(monitor, "0016")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"SEED.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"SEED.RPD", "DLL LOADED")
    build(monitor, symbols, b"WORDPAGE.PAS")
    run(monitor, "0101")
    arena = symbols["edit_arena_active"]
    port = monitor.memory(1)
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    assert monitor.memory(arena) == b"\0"
    monitor.keyboard(b"\x13 ")
    monitor.wait_state(arena, b"\1")
    monitor.wait_state(symbols["source"], b" ")
    assert monitor.memory(1)[0] == (port[0] & 0xfe)
    # Simulate a larger editor workspace using the rest of its CPU loan.
    code_size = symbols["editor_arena_size"]
    scratch = symbols["array_upper_ram"] + code_size
    monitor.write_memory(scratch, b"\xa5" * (symbols["array_arena_bytes"] - code_size))
    run(monitor, "0202")
    assert monitor.memory(arena) == b"\0"
    assert monitor.memory(1) == port
    monitor.keyboard(b"\x14")
    monitor.wait_state(arena, b"\1")
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT", last_line=True)
    assert monitor.memory(arena) == b"\0"
    run(monitor, "0101")
    if "readyos_token" in symbols:
        monitor.keyboard(b" ")
        monitor.wait_state(arena, b"\1")
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        assert monitor.memory(arena) == b"\0"
        run(monitor, "0202")
    else:
        monitor.keyboard(b"\x03")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"WORDPAGE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"WORDPAGE.RPD", "DLL LOADED")
    build(monitor, symbols, b"PAGEINIT.PAS")
    run(monitor, "CAFF")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PAGEINIT.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PAGEINIT.RPD", "DLL LOADED")


def acceptance_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"CHECKD.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x05"
    names = monitor.memory(symbols["module_names"], 40)
    sizes = monitor.memory(symbols["module_compact_size"], 5)
    cache_sizes = {names[slot * 8:(slot + 1) * 8].rstrip(b"\0"): size
                   for slot, size in enumerate(sizes)}
    assert set(cache_sizes) == {b"a", b"b", b"c", b"d", b"checkd"}, cache_sizes
    assert cache_sizes[b"d"] == 33
    assert all(0 < size <= 128 for size in cache_sizes.values()), cache_sizes
    release(monitor, symbols)
    run(monitor, "42")
    build(monitor, symbols, b"FLOW.PAS")
    run(monitor, "000C")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0018")
    if "readyos_token" in symbols:
        disk_action(monitor, symbols, 12, b"CHECKD.RPD", "DLL LOADED")
        run(monitor, "42")
    build(monitor, symbols, b"BULK.PAS")
    release(monitor, symbols)
    run(monitor, "1234")
    assert monitor.memory(symbols["active_overlay"]) == bytes([symbols["phase_run"]])
    slot = monitor.memory(symbols["current_slot"])[0]
    bankless = ("parser_helpers_bank" in symbols
                and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff")
    word = symbols["buffer_ram"] + (slot * symbols["buffer_bytes"] if bankless else 0) + 255
    assert monitor.memory(word, 2) == b"\x34\x12"
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    assert monitor.memory(symbols["active_overlay"]) == bytes([symbols["phase_edit"]])
    buffer_providers = symbols["provider_buffer"] | symbols["provider_buffer_transfer"]
    assert monitor.memory(symbols["active_providers"])[0] & buffer_providers == 0
    assert monitor.memory(word, 2) == b"\x34\x12"
    caret = monitor.memory(symbols["edit_cursor"], 2)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $1234", last_line=True)
    assert monitor.memory(symbols["active_overlay"]) == bytes([symbols["phase_edit"]])
    assert monitor.memory(symbols["edit_cursor"], 2) == caret
    monitor.keyboard(b"\x03")
    build(monitor, symbols, b"LOOPJUMP.PAS")
    release(monitor, symbols)
    run(monitor, "0021")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    port = monitor.memory(1)
    build(monitor, symbols, b"CHARS.PAS")
    assert monitor.memory(1) == port
    release(monitor, symbols)
    run(monitor, "21")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    build(monitor, symbols, b"LOGIC.PAS")
    release(monitor, symbols)
    run(monitor, "0047")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    build(monitor, symbols, b"ARRAYMEM.PAS")
    run(monitor, "0001")
    assert monitor.memory(1) == port
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0002")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    build(monitor, symbols, b"INDEXED.PAS")
    run(monitor, "0001")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    caret = monitor.memory(symbols["edit_cursor"], 2)
    run(monitor, "0002")
    assert monitor.memory(symbols["edit_cursor"], 2) == caret
    monitor.keyboard(b"\x03")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0003")
    assert monitor.memory(1) == port
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    build(monitor, symbols, b"BYTEIDX.PAS")
    run(monitor, "001F")
    release(monitor, symbols)
    run(monitor, "0020")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    disk_action(monitor, symbols, 12, b"WORDPAGE.RPD", "DLL LOADED")
    run(monitor, "0101")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0202")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    disk_action(monitor, symbols, 12, b"PAGEINIT.RPD", "DLL LOADED")
    run(monitor, "CAFF")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "CB00")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    disk_action(monitor, symbols, 12, b"SEED.RPD", "DLL LOADED")
    run(monitor, "0015")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0016")
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    build(monitor, symbols, b"ACTIONS.PAS")
    release(monitor, symbols)
    slot = monitor.memory(symbols["current_slot"])
    run_export(monitor, symbols, b"\x03")
    run_export(monitor, symbols, b"MISSING\r", "ERROR $13 0000")
    run_export(monitor, symbols, b"ADD\r", arguments=(b"\x03",))
    run_export(monitor, symbols, b"ADD\r", "ERROR $08 0000", arguments=(b"G\r",))
    run_export(monitor, symbols, b"ADD\r", "ERROR $08 0000", arguments=(b"10000\r",))
    assert monitor.memory(symbols["module_pages"], 8) == bytes(8)
    assert monitor.memory(symbols["current_slot"]) == slot
    run_export(monitor, symbols, b"READ\r", "RESULT $0000")
    assert monitor.memory(symbols["run_export_index"]) == b"\1"
    run_export(monitor, symbols, b"ADD\r", "PROCEDURE COMPLETE", arguments=(b"0100\r",))
    run_export(monitor, symbols, b"READ\r", "RESULT $0100")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $08 0000", last_line=True)
    assert monitor.memory(symbols["run_export_index"]) == b"\0"
    monitor.keyboard(b"\x15")
    monitor.wait_for("DLL UNLOADED")
    build(monitor, symbols, b"WIDE.PAS")
    release(monitor, symbols)
    run_export(monitor, symbols, b"TAIL\r", "RESULT $0010")
    assert monitor.memory(symbols["run_export_index"]) == b"\2"
    run_export(monitor, symbols, b"SUM\r", "RESULT $389D",
               arguments=(b"1234\r", b"AB\r"))
    run(monitor, "0316")
    slot = monitor.memory(symbols["current_slot"])[0]
    page = symbols["module_pages"] + slot
    run_page = bytes([(symbols["run_dll_end"] >> 8) - 2])
    assert monitor.memory(page) == run_page
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    assert monitor.memory(page) == run_page
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $0316", last_line=True)
    assert monitor.memory(page) == run_page
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT", last_line=True)
    assert monitor.memory(page) != run_page
    monitor.keyboard(b"\x03")
    if "readyos_token" not in symbols:
        monitor.keyboard(b"\x88")
        monitor.wait_for("READY.", last_line=True)
        monitor.keyboard(b"RUN\r")
        monitor.wait_state(symbols["module_count"], b"\0")
        monitor.wait_for("CTRL-L LOAD LIBRARY")
        disk_action(monitor, symbols, 12, b"CHECKD.RPD", "DLL LOADED")
        run(monitor, "42")


def enter(monitor, symbols, *, ready_timeout=None):
    program = b"PREBOOT" if "readyos_token" in symbols else b"RPSTAND"
    if ready_timeout is None:
        # True-drive startup admits stock before the first shell prompt.
        if "stock_rpocor_page" in symbols:
            ready_timeout = 90
        elif "stock_cache_enabled" in symbols and "readyos_token" in symbols:
            ready_timeout = 60
        else:
            ready_timeout = 25
    monitor.wait_for("READY.")
    monitor.keyboard(b'LOAD"' + program + b'",8\r')
    monitor.wait_for("LOADING")
    monitor.wait_for("READY.")
    monitor.keyboard(b"RUN\r")
    monitor.wait_for("CTRL-L LOAD LIBRARY", timeout=ready_timeout)


def array_parameters_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ARRMATH.PAS")
    run_export(monitor, symbols, b"BUMP\r", "ERROR $08 0000")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ARRMATH.RPD", "DLL SAVED")
    build(monitor, symbols, b"ARRCALL.PAS")
    run(monitor, "000C")
    run(monitor, "000E")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ARRCALL.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ARRCALL.RPD", "DLL LOADED")
    build(monitor, symbols, b"BOUND.PAS")
    assert monitor.memory(symbols["statement_count"]) == bytes([symbols["max_statements"]])
    disk_action(monitor, symbols, 0x89, b"BOUNDX.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], b"\x03")
    assert monitor.memory(symbols["module_count"]) == b"\x03"
    release(monitor, symbols)
    monitor.keyboard(b"\x86")
    monitor.wait_for("PROCEDURE COMPLETE", last_line=True)
    assert monitor.memory(symbols["near_vars"] + 2*symbols["state_width"], 2) == b"\x07\0"
    build(monitor, symbols, b"COUNTED.PAS")
    run(monitor, "000D")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"COUNTED.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"COUNTED.RPD", "DLL LOADED")
    monitor.wait_for("UNIT COUNTED", last_line=True)
    build(monitor, symbols, b"CASEDEMO.PAS")
    run(monitor, "0016")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"CASEDEMO.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"CASEDEMO.RPD", "DLL LOADED")
    monitor.wait_for("UNIT CASEDEMO", last_line=True)
    build(monitor, symbols, b"FLAGDEMO.PAS")
    run(monitor, "0001")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0002")
    run(monitor, "0002")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"FLAGDEMO.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"FLAGDEMO.RPD", "DLL LOADED")
    monitor.wait_for("UNIT FLAGDEMO", last_line=True)
    build(monitor, symbols, b"GUARD.PAS")
    run_export(monitor, symbols, b"ALLOW\r", "RESULT $00", arguments=(b"0000\r",))
    disk_action(monitor, symbols, symbols["key_save_dll"], b"GUARD.RPD", "DLL SAVED")
    build(monitor, symbols, b"GATEUSE.PAS")
    run(monitor, "0066")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"GATEUSE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"GATEUSE.RPD", "DLL LOADED")
    monitor.wait_for("UNIT GATEUSE", last_line=True)


def array_parameters_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"ARRCALL.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "000C")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "000E")
    disk_action(monitor, symbols, 12, b"COUNTED.RPD", "DLL LOADED")
    monitor.wait_for("UNIT COUNTED", last_line=True)
    run(monitor, "000D")
    disk_action(monitor, symbols, 12, b"CASEDEMO.RPD", "DLL LOADED")
    monitor.wait_for("UNIT CASEDEMO", last_line=True)
    run(monitor, "0016")
    disk_action(monitor, symbols, 12, b"FLAGDEMO.RPD", "DLL LOADED")
    monitor.wait_for("UNIT FLAGDEMO", last_line=True)
    run(monitor, "0001")
    release(monitor, symbols)
    run(monitor, "0002")
    disk_action(monitor, symbols, 12, b"GATEUSE.RPD", "DLL LOADED")
    monitor.wait_for("UNIT GATEUSE", last_line=True)
    run(monitor, "0065")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0066")


STRING_DEMOS = (
    ("TEXTDEMO", "0105", "0005"),
    ("COPYDEMO", "0103", "0002"),
    ("STRCMP", "0103", "0004"),
    ("JOINDEMO", "0103", "0004"),
)


def check_string_library(monitor, symbols):
    expected = ("panel", "paneluse", *(demo[0].lower() for demo in STRING_DEMOS),
                "strops", "usestr")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    assert monitor.memory(symbols["module_slots"]) == b"\xff"
    assert monitor.memory(symbols["module_names"], 64) == b"".join(
        name.encode().ljust(8, b"\0") for name in expected)
    assert monitor.memory(symbols["current_slot"]) == b"\x07"


def invalid_string_reference_source():
    return (ROOT / "examples/usestr.pas").read_bytes().replace(
        b"var item: string[8] = 'AB';", b"var item: array[8] of byte;"
    ).replace(b"\n", b"\r")


def incompatible_string_provider_source():
    return (b"unit StrOps;\rinterface\r"
            b"function Paint(code: word; var text: array of byte): word;\r"
            b"implementation\r"
            b"function Paint(code: word; var text: array of byte): word;\r"
            b"begin Paint := 9 end;\rend.\r")


def boolean_state_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PANEL.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PANEL.RPD", "DLL SAVED")
    build(monitor, symbols, b"PANELUSE.PAS")
    run(monitor, "0010")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0001")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PANELUSE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PANELUSE.RPD", "DLL LOADED")
    monitor.wait_for("UNIT PANELUSE", last_line=True)
    for name, initial, edited in STRING_DEMOS:
        build(monitor, symbols, f"{name}.PAS".encode())
        run(monitor, initial)
        release(monitor, symbols)
        if "readyos_token" in symbols:
            monitor.keyboard(b"\x02")
            monitor.wait_for("READY OS")
            monitor.keyboard(b"\r")
            monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, edited)
        dll = f"{name}.RPD".encode()
        disk_action(monitor, symbols, symbols["key_save_dll"], dll, "DLL SAVED")
        disk_action(monitor, symbols, 9, dll, "DLL LOADED")
        monitor.wait_for(f"UNIT {name}", last_line=True)
    build(monitor, symbols, b"STROPS.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"STROPS.RPD", "DLL SAVED")
    build(monitor, symbols, b"USESTR.PAS")
    run(monitor, "0102")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0002")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"USESTR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"USESTR.RPD", "DLL LOADED")
    check_string_library(monitor, symbols)


def boolean_state_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"PANELUSE.RPD", "DLL LOADED")
    monitor.wait_for("UNIT PANELUSE", last_line=True)
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "0010")
    release(monitor, symbols)
    run(monitor, "0001")
    for name, initial, edited in STRING_DEMOS:
        disk_action(monitor, symbols, 12, f"{name}.RPD".encode(), "DLL LOADED")
        monitor.wait_for(f"UNIT {name}", last_line=True)
        run(monitor, initial)
        release(monitor, symbols)
        run(monitor, edited)
    disk_action(monitor, symbols, 12, b"USESTR.RPD", "DLL LOADED")
    check_string_library(monitor, symbols)
    run(monitor, "0102")
    release(monitor, symbols)
    run(monitor, "0002")
    disk_action(monitor, symbols, 0x89, b"BADREF.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02", last_line=True)
    operand = invalid_string_reference_source().index(b"Relay(item)") + len(b"Relay(")
    expected_offset = operand.to_bytes(2, "little")
    assert monitor.memory(symbols["error_at"], 2) == expected_offset
    assert monitor.memory(symbols["edit_cursor"], 2) == expected_offset
    check_string_library(monitor, symbols)
    run(monitor, "0002")
    monitor.keyboard(b"\x03")
    disk_action(monitor, symbols, 0x89, b"BADABI.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("EXPECTED EXPORT STROPS.PAINT")
    monitor.wait_for("SIGNATURE MISMATCH")
    assert monitor.memory(symbols["last_error"]) == b"\x04"
    declaration = incompatible_string_provider_source().index(b"function Paint")
    expected_offset = declaration.to_bytes(2, "little")
    assert monitor.memory(symbols["error_at"], 2) == expected_offset
    check_string_library(monitor, symbols)
    monitor.keyboard(bytes([symbols["key_edit_error"]]))
    monitor.wait_for("CURSORS MOVE")
    assert monitor.memory(symbols["edit_cursor"], 2) == expected_offset
    run(monitor, "0002")


def string_reference_copy_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"MAILBOX.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_string_reference_copy"],
                       symbols["object_string_reference_copy"] + 1)
    disk_action(monitor, symbols, symbols["key_save_dll"], b"MAILBOX.RPD", "DLL SAVED")
    build(monitor, symbols, b"SENDMAIL.PAS")
    run(monitor, "010A")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "010A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"SENDMAIL.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"SENDMAIL.RPD", "DLL LOADED")


def string_reference_copy_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"SENDMAIL.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    release(monitor, symbols)
    run(monitor, "010A")


def string_reference_compare_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"MATCHSTR.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_string_reference_compare"],
                       symbols["object_string_reference_compare"] + 1)
    disk_action(monitor, symbols, symbols["key_save_dll"], b"MATCHSTR.RPD", "DLL SAVED")
    build(monitor, symbols, b"TRYMATCH.PAS")
    run(monitor, "0101")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0002")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"TRYMATCH.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"TRYMATCH.RPD", "DLL LOADED")


def string_reference_compare_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"TRYMATCH.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "0101")
    release(monitor, symbols)
    run(monitor, "0002")


def string_reference_concat_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"WRAPSTR.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version == symbols["object_string_reference_concat"] + 1
    disk_action(monitor, symbols, symbols["key_save_dll"], b"WRAPSTR.RPD", "DLL SAVED")
    build(monitor, symbols, b"TRYWRAP.PAS")
    run(monitor, "0106")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "010E")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $16")
    assert monitor.memory(symbols["last_error"]) == bytes([symbols["err_array_range"]])
    disk_action(monitor, symbols, symbols["key_save_dll"], b"TRYWRAP.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"TRYWRAP.RPD", "DLL LOADED")


def string_reference_concat_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"TRYWRAP.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "0106")
    release(monitor, symbols)
    run(monitor, "010E")


def typed_pointer_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRREAD.PAS")
    assert monitor.memory(symbols["magic"] + 2) == bytes([symbols["object_typed_pointer"]])
    run(monitor, "1235")
    original_page = monitor.memory(symbols["module_pages"])
    assert original_page != b"\0"
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    build(monitor, symbols, b"A.PAS")
    assert monitor.memory(symbols["module_pages"] + 1) == original_page
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    run(monitor, "1236")
    assert monitor.memory(symbols["module_pages"]) not in (b"\0", original_page)
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRREAD.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PTRREAD.RPD", "DLL LOADED")


def typed_pointer_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"PTRREAD.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, "1235")
    release(monitor, symbols)
    run(monitor, "1236")


def typed_pointer_write_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRPUT.PAS")
    assert monitor.memory(symbols["magic"] + 2) == bytes([symbols["object_pointer_write"]])
    run(monitor, "1336")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "1438")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRPUT.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PTRPUT.RPD", "DLL LOADED")


def typed_pointer_write_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"PTRPUT.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, "1336")
    release(monitor, symbols)
    run(monitor, "1438")


def typed_pointer_compare_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRCHECK.PAS")
    run(monitor, "1235")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "1236")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRCHECK.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PTRCHECK.RPD", "DLL LOADED")


def typed_pointer_compare_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"PTRCHECK.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, "1235")
    release(monitor, symbols)
    run(monitor, "1236")


def array_element_pointer_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRARRAY.PAS")
    assert monitor.memory(symbols["magic"] + 2) == bytes([symbols["object_array_pointer"]])
    run(monitor, "1235")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    build(monitor, symbols, b"A.PAS")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    run(monitor, "1236")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRARRAY.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PTRARRAY.RPD", "DLL LOADED")
    build(monitor, symbols, b"PTRFIELD.PAS")
    run(monitor, "0100")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0200")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRFIELD.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"PTRFIELD.RPD", "DLL LOADED")


def array_element_pointer_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"PTRARRAY.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, "1235")
    release(monitor, symbols)
    run(monitor, "1236")
    disk_action(monitor, symbols, 12, b"PTRFIELD.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x02"
    run(monitor, "0100")
    release(monitor, symbols)
    run(monitor, "0200")


def named_type_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"TYPEDEMO.PAS")
    build(monitor, symbols, b"TYPEUSE.PAS")
    run(monitor, "0003")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0005")
    for slot, filename in ((1, b"TYPEUSE.RPD"), (0, b"TYPEDEMO.RPD")):
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        disk_action(monitor, symbols, symbols["key_save_dll"], filename, "DLL SAVED")
        if slot:
            monitor.keyboard(b"\x8c")
    disk_action(monitor, symbols, 9, b"TYPEUSE.RPD", "DLL LOADED")


def named_type_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"TYPEUSE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "0003")
    release(monitor, symbols)
    run(monitor, "0005")


def named_array_type_save(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"ARRMATH.RPD", "DLL LOADED")
    build(monitor, symbols, b"ALIASARR.PAS")
    run(monitor, "000C")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "000E")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ALIASARR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ALIASARR.RPD", "DLL LOADED")


def named_array_type_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 12, b"ALIASARR.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "000C")
    release(monitor, symbols)
    run(monitor, "000E")


def record_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RECORDS.PAS")
    run(monitor, "0110")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0210")
    build(monitor, symbols, b"RECCALL.PAS")
    run(monitor, "0311")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\x00")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RECORDS.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"RECORDS.RPD", "DLL LOADED")


def record_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"RECORDS.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, "0110")
    release(monitor, symbols)
    run(monitor, "0210")


def record_initializer_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RECINIT.PAS")
    run(monitor, "2569")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "256A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RECINIT.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"RECINIT.RPD", "DLL LOADED")
    run(monitor, "2569")


def record_initializer_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"RECINIT.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, "2569")
    release(monitor, symbols)
    run(monitor, "256A")


def stateful_dll_save(monitor, symbols, unit, first, second, version):
    enter(monitor, symbols)
    build(monitor, symbols, unit + b".PAS")
    assert monitor.memory(symbols["magic"] + 2) == bytes([version])
    run(monitor, first)
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, second)
    disk_action(monitor, symbols, symbols["key_save_dll"], unit + b".RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, unit + b".RPD", "DLL LOADED")
    run(monitor, first)


def stateful_dll_reload(monitor, symbols, unit, first, second):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, unit + b".RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x01"
    run(monitor, first)
    release(monitor, symbols)
    run(monitor, second)


def record_array_save(monitor, symbols):
    stateful_dll_save(monitor, symbols, b"RECORDAR", "1235", "1236", symbols["object_strided_record"] + 1)


def record_array_reload(monitor, symbols):
    stateful_dll_reload(monitor, symbols, b"RECORDAR", "1235", "1236")


def row_initializer_save(monitor, symbols):
    stateful_dll_save(monitor, symbols, b"ROWSEED", "2669", "266A", symbols["object_strided_record"] + 1)


def row_initializer_reload(monitor, symbols):
    stateful_dll_reload(monitor, symbols, b"ROWSEED", "2669", "266A")


def row_pointer_save(monitor, symbols):
    stateful_dll_save(monitor, symbols, b"PTRROW", "1335", "1336", symbols["object_strided_pointer"] + 1)


def row_pointer_reload(monitor, symbols):
    stateful_dll_reload(monitor, symbols, b"PTRROW", "1335", "1336")


def pointer_alias_save(monitor, symbols):
    stateful_dll_save(monitor, symbols, b"PTRALIAS", "1235", "1236", symbols["object_pointer_write"])


def pointer_alias_reload(monitor, symbols):
    stateful_dll_reload(monitor, symbols, b"PTRALIAS", "1235", "1236")


def pointer_argument_save(monitor, symbols):
    enter(monitor, symbols)
    for name in (b"PTRSINK", b"PTRRELAY", b"PTRARG"):
        build(monitor, symbols, name + b".PAS")
        version = monitor.memory(symbols["magic"] + 2)[0]
        assert version in (symbols["object_pointer_argument"], symbols["object_pointer_argument"] + 1)
        disk_action(monitor, symbols, symbols["key_save_dll"], name + b".RPD", "DLL SAVED")
    run(monitor, "0103")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"PTRARG.RPD", "DLL LOADED")
    run(monitor, "0103")


def pointer_argument_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, symbols["key_load_library"], b"PTRARG.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == b"\x03"
    assert monitor.memory(symbols["module_count"]) == b"\x04"
    run(monitor, "0103")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "0103")


def buffer_state_resume(monitor, symbols):
    enter(monitor, symbols)
    hosted = "readyos_token" in symbols
    build(monitor, symbols, b"BUFOWNER.PAS")
    build(monitor, symbols, b"BUFOTHER.PAS")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    run_export(monitor, symbols, b"PUT\r", "RESULT $1234", arguments=(b"1234\r",))
    page = bytes([symbols["buffer_ram"] >> 8])
    monitor.wait_state(symbols["buffer_owner"], page)
    monitor.wait_state(symbols["buffer_dirty"], b"\x01")
    if hosted:
        assert monitor.memory(symbols["parser_helpers_bank"]) != b"\xff"
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        monitor.wait_state(symbols["buffer_owner"], page)
        monitor.wait_state(symbols["buffer_dirty"], b"\x01")
    release(monitor, symbols)
    run(monitor, "1234")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\x01")
    run(monitor, "0000")
    other_owner = monitor.memory(symbols["buffer_owner"])
    assert other_owner != page
    run_export(monitor, symbols, b"PUT\r", "RESULT $2468", arguments=(b"2468\r",))
    build(monitor, symbols, b"EDGEBUF.PAS")
    length = symbols["source_limit"].to_bytes(2, "little")
    monitor.wait_state(symbols["edit_length"], length)
    monitor.wait_state(symbols["source_parked"], b"\x01")
    run(monitor, "789A")
    if hosted:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        monitor.wait_state(symbols["edit_length"], length)
        monitor.wait_state(symbols["source_parked"], b"\x01")
        monitor.wait_state(symbols["buffer_owner"], other_owner)
        monitor.wait_state(symbols["buffer_dirty"], b"\x01")
        run(monitor, "789A")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    run(monitor, "1234")
    monitor.wait_state(symbols["buffer_dirty"], b"\0")


def buffer_state_fixtures(disk, folder, source_limit):
    for unit in ("BufOwner", "BufOther"):
        fixture = Path(folder) / (unit.lower() + ".pas")
        fixture.write_text(
            f"unit {unit}; interface function Value: word; function Put(x: word): word; "
            "implementation function Value: word; begin Value := Buf.Read(255) end; "
            "function Put(x: word): word; begin Put := Buf.Write(255, x) end; end.",
            encoding="ascii",
        )
        disk_command(disk, "-write", fixture, fixture.name + ",s")
    fixture = Path(folder) / "edgebuf.pas"
    source = (b"unit EdgeBuf; interface function Value: word; implementation "
              b"function Value: word; begin Value := $789a end; end.")
    fixture.write_bytes(source.rjust(source_limit))
    disk_command(disk, "-write", fixture, fixture.name + ",s")


def early_exit_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"EXITS.PAS")
    build(monitor, symbols, b"EXITUSE.PAS")
    run(monitor, "2237")
    for slot, filename in ((1, b"EXITUSE.RPD"), (0, b"EXITS.RPD")):
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        disk_action(monitor, symbols, symbols["key_save_dll"], filename, "DLL SAVED")
        monitor.keyboard(b"\x8c")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    build(monitor, symbols, b"EXITUSE.PAS")
    run(monitor, "223A")


def early_exit_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"EXITUSE.RPD", "DLL LOADED")
    run(monitor, "2237")
    release(monitor, symbols)
    run(monitor, "223A")


def local_frame_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"LOCALS.PAS")
    run(monitor, "320B")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"LOCALS.RPD", "DLL SAVED")
    build(monitor, symbols, b"LOCALUSE.PAS")
    run(monitor, "3416")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"LOCALUSE.RPD", "DLL SAVED")
    # Reopen through the drive so the last directory update reaches the image.
    disk_action(monitor, symbols, symbols["key_load_dll"], b"LOCALUSE.RPD", "DLL LOADED")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "3416")


def local_frame_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"LOCALUSE.RPD", "DLL LOADED")
    run(monitor, "3416")
    release(monitor, symbols)
    run(monitor, "3416")


def frame_pointer_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRSINK.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRSINK.RPD", "DLL SAVED")
    build(monitor, symbols, b"FRAMEPTR.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_routine_locals"], symbols["object_routine_locals"] + 1)
    run(monitor, "1234")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"FRAMEPTR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"FRAMEPTR.RPD", "DLL LOADED")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "1234")


def frame_pointer_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"FRAMEPTR.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "1234")
    release(monitor, symbols)
    run(monitor, "1234")
    build(monitor, symbols, b"NESTPTR.PAS")
    run(monitor, "0406")
    release(monitor, symbols)
    run(monitor, "0203")


def character_string_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"CHRFMT.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_string_character"], symbols["object_string_character"] + 1)
    disk_action(monitor, symbols, symbols["key_save_dll"], b"CHRFMT.RPD", "DLL SAVED")
    build(monitor, symbols, b"CHRRUN.PAS")
    run(monitor, "1234")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"CHRRUN.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"CHRRUN.RPD", "DLL LOADED")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    run(monitor, "1234")


def character_string_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"CHRRUN.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "1234")
    release(monitor, symbols)
    run(monitor, "1234")


def paged_terms_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"TERMFULL.PAS")
    monitor.wait_state(symbols["edit_length"], symbols["source_limit"].to_bytes(2, "little"))
    monitor.wait_state(symbols["source_parked"], b"\x01")
    assert monitor.memory(symbols["body_end"], 3) == bytes([2, 130, 169])
    run(monitor, "010B")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"TERMPAGE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"TERMPAGE.RPD", "DLL LOADED")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        monitor.wait_state(symbols["source_paging_hint"], b"\x80")
        monitor.keyboard(b"\x85")
        if "indexed_gateway_emit_bytes" not in symbols:
            monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_emit"]]))
        monitor.wait_for("PUBLISHED")
        assert monitor.memory(symbols["last_error"]) == b"\0"
        monitor.wait_state(symbols["edit_length"], symbols["source_limit"].to_bytes(2, "little"))
    run(monitor, "010B")


def paged_terms_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"TERMPAGE.RPD", "DLL LOADED")
    run(monitor, "010B")
    release(monitor, symbols)
    run(monitor, "010B")


def full_term_source(disk, folder, source_limit):
    source = (ROOT / "examples/termpage.pas").read_bytes().replace(b"\n", b"\r")
    head, tail = source.rsplit(b"\rfunction Value: word;", 1)
    tail = b"\rfunction Value: word;" + tail
    fixture = Path(folder) / "termfull.pas"
    fixture.write_bytes(head.ljust(source_limit - len(tail), b" ") + tail)
    disk_command(disk, "-write", fixture, fixture.name + ",s")


def paged_statements_save(monitor, symbols):
    enter(monitor, symbols)
    hint = symbols["source_paging_hint"]
    assert monitor.memory(hint) == b"\0"
    build(monitor, symbols, b"STMTPAGE.PAS")
    assert monitor.memory(hint) == b"\x80"
    assert monitor.memory(symbols["body_stmt_end"], 4) == bytes([1, 160, 21, 20])
    run(monitor, "002B")

    source = monitor.memory(symbols["source"], 2048).split(b"\0", 1)[0]
    caret = source.lower().index(b"second := n + 3") + len(b"second := n + 3")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    # Move the whole source through the archive used by the first build.
    monitor.keyboard(b"\x13 ")
    monitor.wait_state(symbols["edit_length"], (len(source) + 1).to_bytes(2, "little"))
    assert monitor.memory(symbols["source"], len(source) + 2) == b" " + source + b"\0"
    assert monitor.memory(symbols["dma_reu"], 2) == symbols["body_archive_reu"].to_bytes(2, "little")
    monitor.keyboard(b"\x14")
    monitor.wait_state(symbols["edit_length"], len(source).to_bytes(2, "little"))
    assert monitor.memory(symbols["source"], len(source) + 1) == source + b"\0"
    monitor.keyboard(b"\x93")
    for start in range(len(source), caret, -32):
        count = min(32, start - caret)
        monitor.keyboard(b"\x9d" * count)
        monitor.wait_state(symbols["edit_cursor"], (start - count).to_bytes(2, "little"))
    monitor.keyboard(b"\x14" + b"4")
    monitor.wait_state(symbols["source"] + caret - 1, b"4")
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT")
    assert monitor.memory(hint) == b"\x80"
    assert monitor.memory(symbols["term_paging"]) == b"\0"
    run(monitor, "002C")
    monitor.keyboard(b"\x14?" + b"\x85")
    monitor.wait_for("ERROR $02", last_line=True)
    assert monitor.memory(hint) == b"\x80"
    assert monitor.memory(symbols["term_paging"]) == b"\0"
    run(monitor, "002C")
    # The error moved the caret to the invalid character.
    monitor.keyboard(b"\x1d\x14" + b"3")
    monitor.wait_state(symbols["source"] + caret - 1, b"3")
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT")
    monitor.keyboard(b"\x03")
    disk_action(monitor, symbols, 0x8a, b"STMTEDIT.PAS", "SOURCE SAVED")
    assert monitor.memory(hint) == b"\x80"

    disk_action(monitor, symbols, symbols["key_save_dll"], b"STMTPAGE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"STMTPAGE.RPD", "DLL LOADED")
    release(monitor, symbols)
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        assert monitor.memory(hint) == b"\x80"
        monitor.keyboard(b"\x85")
        monitor.wait_for("PUBLISHED")
    run(monitor, "002B")
    disk_action(monitor, symbols, 0x89, b"NOFILE.PAS", "ERROR")
    assert monitor.memory(hint) == b"\x80"
    disk_action(monitor, symbols, 0x89, b"A.PAS", "SOURCE LOADED")
    assert monitor.memory(hint) == b"\0"
    build(monitor, symbols, b"STMTPAGE.PAS")
    assert monitor.memory(hint) == b"\x80"
    monitor.keyboard(b"\x87")
    monitor.wait_state(hint, b"\0")
    run(monitor, "002B")


def paged_statements_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"STMTPAGE.RPD", "DLL LOADED")
    run(monitor, "002B")
    release(monitor, symbols)
    run(monitor, "002B")


def poison_assembly_snapshots(monitor, symbols):
    release(monitor, symbols)
    stage, end = symbols["asm_abi_snapshot_ram"], symbols["host_high_stage"]
    monitor.write_memory(stage, bytes(end-stage))
    stage = symbols.get("asm_reference_snapshot_ram")
    if stage is None:
        stage = symbols["asm_record_snapshot_ram"]
    end = symbols["placement_ram"]
    monitor.write_memory(stage, bytes(end-stage))
    stage = symbols["asm_header_snapshot_ram"]
    end = symbols["asm_macro_map_snapshot_ram"] + 256
    monitor.write_memory(stage, bytes(end-stage))


def bankless_disk_seed_resume(monitor, symbols):
    enter(monitor, symbols)
    monitor.wait_state(symbols["parser_helpers_bank"], b"\xff")
    build(monitor, symbols, b"FLOW.PAS")
    run(monitor, "000C")
    for _ in range(2):
        # The CPU shadow is scratch. The packed tool seeds must come
        # from REU before the launcher snapshots this region.
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        assert monitor.memory(symbols["disk_cached"]) == b"\0"
        run(monitor, "0018")
        build(monitor, symbols, b"NATIVE.PAS")
        run(monitor, "2A")
        build(monitor, symbols, b"ASMADDR.PAS")
        run(monitor, "2A")
        build(monitor, symbols, b"ASMBRANCH.PAS")
        run(monitor, "2A")
        build(monitor, symbols, b"ASMFRAME.PAS")
        run_export(monitor, symbols, b"FLAG\r", "RESULT $01")
        build(monitor, symbols, b"ARRMATH.PAS")
        build(monitor, symbols, b"WRAPSTR.PAS")
        build(monitor, symbols, b"OWNAGG.PAS")
        run(monitor, "FF05")
        build(monitor, symbols, b"FLOW.PAS")
        run(monitor, "000C")


def assembly_extended_source_resume(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["parser_helpers_bank"]) != b"\xff"
    disk_action(monitor, symbols, 0x89, b"LONGASM.PAS", "SOURCE LOADED")
    base = symbols["source"]
    original = monitor.memory(base, symbols["source_limit"] + 1)
    shadow = symbols["asm_header_snapshot_ram"] - base
    assert b"LDA #42" in original[shadow:shadow + 256]
    assert monitor.memory(symbols["source_parked"]) == b"\0"
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    assert monitor.memory(symbols["source_parked"]) == b"\0"
    assert monitor.memory(base, len(original)) == original
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT", last_line=True)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $2A", last_line=True)


def assembly_extended_source_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-source-resume-") as folder:
        work = Path(folder)
        working_disk = work / disk.name
        shutil.copyfile(disk, working_disk)
        source = b"ASSEMBLY UNIT LONGASM;\rINTERFACE FUNCTION VALUE: BYTE;\r"
        source += b"IMPLEMENTATION\rFUNCTION VALUE: BYTE;\r;"
        source = source.ljust(symbols["asm_header_snapshot_ram"] - symbols["source"] + 16, b" ")
        source += b"\rLDA #42\r.ENDROUTINE\rEND."
        source = source.ljust(symbols["source_limit"], b" ")
        fixture = work / "longasm.pas"
        fixture.write_bytes(source)
        disk_command(working_disk, "-write", fixture, "longasm.pas,s")
        run_monitor(working_disk, None, symbols, assembly_extended_source_resume, reu_kib=reu_kib)


def assembly_editor_source_workflow(monitor, symbols):
    enter(monitor, symbols)
    prefix = (
        b"ASSEMBLY UNIT EDITASM;\rINTERFACE FUNCTION VALUE: BYTE;\r"
        b"IMPLEMENTATION\rFUNCTION VALUE: BYTE;\r.MCALL OUTER\rRTS\r"
        b".MACRO OUTER\r.MCALL INNER\r.ENDMACRO\r.MACRO INNER\r;"
    )
    definition = 254
    original = prefix.ljust(definition - 1, b" ") + b"\rLDA #42\r.ENDMACRO\r.ENDROUTINE\rEND."
    changed = original[:definition+2] + b"Q" + original[definition+3:]
    invocation = original.index(b".MCALL OUTER")
    source_base = symbols["source"]
    cursor = symbols["edit_cursor"]
    length = symbols["edit_length"]

    assert monitor.memory(symbols["source_filename"]) == b"\0"
    assert monitor.memory(length, 2) == b"\0\0"
    monitor.keyboard(b"\x05")
    monitor.wait_for("CURSORS MOVE")
    for start in range(0, len(original), 20):
        chunk = original[start:start+20]
        monitor.keyboard(chunk)
        monitor.wait_state(length, (start + len(chunk)).to_bytes(2, "little"))
    assert monitor.memory(source_base, len(original) + 1) == original + b"\0"
    monitor.keyboard(b"\x85")
    monitor.wait_for("BUILT", last_line=True)
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $2A", last_line=True)
    monitor.keyboard(b"\x03")
    run_export(monitor, symbols, b"VALUE\r", "RESULT $2A")
    disk_action(monitor, symbols, 0x8a, b"EDITASM.PAS", "SOURCE SAVED")
    assert monitor.memory(symbols["source_filename"], 12) == b"EDITASM.PAS\0"

    monitor.keyboard(b"\x05\x13\x06LDA #42\r")
    monitor.wait_state(cursor, definition.to_bytes(2, "little"))
    monitor.keyboard(b"\x1d\x1d\x1d\x14Q\x85")
    monitor.wait_for("ERROR $02", last_line=True)
    monitor.wait_state(cursor, invocation.to_bytes(2, "little"))
    assert monitor.memory(symbols["error_at"], 2) == definition.to_bytes(2, "little")
    assert monitor.memory(symbols["source_error_offset"], 2) == invocation.to_bytes(2, "little")
    monitor.keyboard(b"\x86")
    monitor.wait_for("RESULT $2A", last_line=True)
    assert monitor.memory(cursor, 2) == invocation.to_bytes(2, "little")

    monitor.keyboard(b"\x03\x85")
    monitor.wait_for(f"ERROR $02 {definition:04X}", last_line=True)
    monitor.keyboard(bytes([symbols["key_edit_error"]]))
    monitor.wait_for("CURSORS MOVE")
    monitor.wait_state(cursor, invocation.to_bytes(2, "little"))
    monitor.keyboard(b"\x03")
    for response, expected in ((b"N", changed), (b"Y", original)):
        monitor.keyboard(bytes([symbols["key_reload_source"]]))
        monitor.wait_for("DISCARD SOURCE EDITS (Y/N)?")
        monitor.keyboard(response)
        monitor.wait_state(symbols["source_action"], b"\0")
        assert monitor.memory(source_base, len(expected) + 1) == expected + b"\0"
    assert monitor.memory(symbols["source_changed"]) == b"\0"
    assert monitor.memory(symbols["module_count"]) == b"\1"
    run(monitor, "2A")
    build(monitor, symbols, b"A.PAS")
    run(monitor, "0A")
    build(monitor, symbols, b"EDITASM.PAS")
    run(monitor, "2A")
    build(monitor, symbols, b"ASMAGG.PAS")
    run_export(monitor, symbols, b"CHANGE\r", "ERROR $08 0000")
    run_export(monitor, symbols, b"ADD\r", "ERROR $08 0000")


def assembly_editor_source_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-editor-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_editor_source_workflow, reu_kib=reu_kib)


def assembly_canonical_save(monitor, symbols):
    enter(monitor, symbols)
    for source, binary in ((b"EQUIVP.PAS", b"EQUIVP.RPD"), (b"EQUIVA.PAS", b"EQUIVA.RPD"),
                           (b"ASMADDR.PAS", b"ADDRPRE.RPD")):
        build(monitor, symbols, source)
        disk_action(monitor, symbols, symbols["key_save_dll"], binary, "DLL SAVED")
        run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ADDRPOST.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ADDRPOST.RPD", "DLL LOADED")


def assembly_canonical_legacy(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, 9, b"EQUIVOLD.RPD", "DLL LOADED")
    run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"EQUIVCOPY.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"EQUIVCOPY.RPD", "DLL LOADED")


def assembly_canonical_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-canonical-") as folder:
        work = Path(folder)
        working_disk = work / disk.name
        fixture = work / "fixture"
        shutil.copyfile(disk, working_disk)

        def put(name, data):
            fixture.write_bytes(data)
            disk_command(working_disk, "-write", fixture, name + ",s")

        def get(name):
            disk_command(working_disk, "-read", name + ",s", fixture)
            return fixture.read_bytes()

        put("equivp.pas", unit("Equiv", "42").encode("ascii").replace(b"\n", b"\r"))
        put("equiva.pas", (
            b"assembly unit Equiv;\rinterface function Value: byte;\rimplementation\r"
            b"function Value: byte;\rlda #42\r.endroutine\rend."
        ))
        run_monitor(working_disk, None, symbols, assembly_canonical_save, reu_kib=reu_kib)
        compiled = get("equivp.rpd")
        assert compiled == get("equiva.rpd")
        assert len(compiled) == 514 and compiled[256:259] == b"RP\x07"
        assert compiled[:3] == b"\xa9\x2a\x60"
        before = get("addrpre.rpd")
        assert before == get("addrpost.rpd")
        assert before[14] == 0 and before[256:259] == b"RP\x4b"
        for name in ("equivp.pas", "equiva.pas", "asmaddr.pas"):
            disk_command(working_disk, "-delete", name + ",s")
        legacy = bytearray(compiled[:-2])
        legacy[258] = 6
        legacy[255] = 0xa5
        legacy = with_object_checksum(legacy)
        put("equivold.rpd", legacy)
        run_monitor(working_disk, None, symbols, assembly_canonical_legacy, reu_kib=reu_kib)
        assert legacy == get("equivcopy.rpd")


def assembly_disk_build(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"NATIVE.PAS")
    run(monitor, "2A")
    build(monitor, symbols, b"ASMUSE.PAS")
    run(monitor, "2B")
    for provider, direct, through_caller in (
        (b"NATPAS.PAS", "2D", "2E"),
        (b"NATIVE.PAS", "2A", "2B"),
    ):
        build(monitor, symbols, provider)
        run(monitor, direct)
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], b"\x01")
        run(monitor, through_caller)
    disk_action(monitor, symbols, 0x89, b"NATIVE.PAS", "SOURCE LOADED")
    source = monitor.memory(symbols["source"], 256).split(b"\0", 1)[0]
    digit = source.index(b"#$29") + len(b"#$29")

    def edit_at_digit():
        monitor.keyboard(b"\x05")
        monitor.wait_for("CURSORS MOVE")
        monitor.keyboard(b"\x93")
        cursor = len(source)
        while cursor > digit:
            count = min(25, cursor - digit)
            monitor.keyboard(b"\x9d" * count)
            cursor -= count
            monitor.wait_state(symbols["edit_cursor"], cursor.to_bytes(2, "little"))

    edit_at_digit()
    monitor.keyboard(b"\x14A\x85")
    monitor.wait_for("BUILT", last_line=True)
    monitor.keyboard(b"\x03\x8c")
    monitor.wait_state(symbols["current_slot"], b"\1")
    run(monitor, "2C")

    edit_at_digit()
    monitor.keyboard(b"\x14\x14100\x85")
    monitor.wait_for("ERROR $02", last_line=True)
    assert monitor.memory(symbols["source_diagnostic"]) == b"\1"
    monitor.keyboard(b"\x03")
    release(monitor, symbols)
    run(monitor, "2C")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"NATIVE.RPD", "DLL SAVED")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\1")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ASMUSE.RPD", "DLL SAVED")
    # Force the 1581 to flush its directory update before restarting VICE.
    disk_action(monitor, symbols, 9, b"ASMUSE.RPD", "DLL LOADED")


def assembly_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"ASMUSE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "2C")
    release(monitor, symbols)
    run(monitor, "2C")


def assembly_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-live-replace-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_disk_build, reu_kib=reu_kib)
        for filename in ("native", "natpas", "asmuse"):
            disk_command(working_disk, "-delete", filename + ".pas,s")
        run_monitor(working_disk, None, symbols, assembly_disk_reload, reu_kib=reu_kib)


def assembly_relocation_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ASMADDR.PAS")
    run(monitor, "2A")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"IMAGE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"IMAGEF.RPD", "DLL SAVED")
    build(monitor, symbols, b"ASMWIDE.PAS")
    run(monitor, "31")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"WIDEASM.RPD", "DLL SAVED")
    build(monitor, symbols, b"ASMBRANCH.PAS")
    run(monitor, "2A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"BRANCH.RPD", "DLL SAVED")
    build(monitor, symbols, b"ADDRUSE.PAS")
    run(monitor, "2B")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ADDRUSE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ADDRUSE.RPD", "DLL LOADED")


def assembly_relocation_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"ADDRUSE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\3"
    run(monitor, "2B")
    release(monitor, symbols)
    run(monitor, "2B")
    disk_action(monitor, symbols, 9, b"WIDEASM.RPD", "DLL LOADED")
    run(monitor, "31")
    count = monitor.memory(symbols["module_count"])
    slots = monitor.memory(symbols["module_slots"])
    for filename in ("OLDREL", "BADWORD", "BADHIGH", "OVERLAP", "BADWIDTH", "BADKIND", "BADPAGE"):
        disk_action(monitor, symbols, 9, (filename + ".RPD").encode(), "ERROR $06")
        assert monitor.memory(symbols["last_error"]) == b"\6"
        assert monitor.memory(symbols["module_count"]) == count
        assert monitor.memory(symbols["module_slots"]) == slots
    run(monitor, "31")
    disk_action(monitor, symbols, 9, b"BRANCH.RPD", "DLL LOADED")
    run(monitor, "2A")
    disk_action(monitor, symbols, 9, b"IMAGEF.RPD", "DLL LOADED")
    run(monitor, "2A")


def assembly_state_packaged(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ASMSTATE.PAS")
    run_export(monitor, symbols, b"VALUE\r", "RESULT $0101")
    run_export(monitor, symbols, b"REMOTEV\r", "RESULT $FE06")
    release(monitor, symbols)
    run_export(monitor, symbols, b"VALUE\r", "RESULT $0102")
    run_export(monitor, symbols, b"REMOTEV\r", "RESULT $FE07")
    if "parser_helpers_bank" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run_export(monitor, symbols, b"REMOTEV\r", "RESULT $FE07")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"ASMSTATE.RPD", "DLL SAVED")
    build(monitor, symbols, b"ASMSTATE.PAS")
    run_export(monitor, symbols, b"REMOTEV\r", "RESULT $FE05")
    run_export(monitor, symbols, b"VALUE\r", "RESULT $0101")
    # Re-publishing the canonical disk object applies its declared initializers.
    disk_action(monitor, symbols, 9, b"ASMSTATE.RPD", "DLL LOADED")
    run_export(monitor, symbols, b"REMOTEV\r", "RESULT $FE05")
    build(monitor, symbols, b"ASMXVAR.PAS")
    run(monitor, "0102")


def assembly_reference_disk_save(monitor, symbols):
    enter(monitor, symbols)
    for name in (b"PTRSINK.PAS", b"ARRMATH.PAS", b"WRAPSTR.PAS", b"ASMREFS.PAS", b"REFUSE.PAS"):
        build(monitor, symbols, name)
    run(monitor, "0113")
    release(monitor, symbols)
    run(monitor, "011D")


def assembly_checked_disk_save(monitor, symbols):
    enter(monitor, symbols)
    for source, obj in (
        (b"ASMPTR.PAS", b"ASMPTR.RPD"),
        (b"ASMAGG.PAS", b"ASMAGG.RPD"),
        (b"REFOPS.PAS", b"REFOPS.RPD"),
    ):
        build(monitor, symbols, source)
        disk_action(monitor, symbols, symbols["key_save_dll"], obj, "DLL SAVED")
    run(monitor, "1200")
    run_export(monitor, symbols, b"LETTER\r", "RESULT $5A")
    disk_action(monitor, symbols, 9, b"REFOPS.RPD", "DLL LOADED")


def assembly_checked_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"REFOPS.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\3"
    run(monitor, "1200")
    release(monitor, symbols)
    run_export(monitor, symbols, b"LETTER\r", "RESULT $5A")


def assembly_reference_disk_roundtrip(disk, symbols, reu_kib):
    run_monitor(disk, None, symbols, assembly_reference_disk_save, reu_kib=reu_kib)
    run_monitor(disk, None, symbols, assembly_checked_disk_save, reu_kib=reu_kib)
    for source in ("asmptr.pas", "asmagg.pas", "refops.pas"):
        disk_command(disk, "-delete", source + ",s")
    run_monitor(disk, None, symbols, assembly_checked_disk_reload, reu_kib=reu_kib)


def assembly_record_packaged(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRSINK.PAS")
    build(monitor, symbols, b"OWNREC.PAS")
    run(monitor, "3500")
    run_export(monitor, symbols, b"SHADE\r", "RESULT $29")
    release(monitor, symbols)
    run(monitor, "3501")
    run_export(monitor, symbols, b"SHADE\r", "RESULT $29")
    if "parser_helpers_bank" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "3502")
    build(monitor, symbols, b"OWNREC.PAS")
    run(monitor, "3500")


def assembly_owned_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRSINK.PAS")
    build(monitor, symbols, b"ASMBUF.PAS")
    run(monitor, "BEEF")
    build(monitor, symbols, b"OWNPOINT.PAS")
    run(monitor, "1301")
    run_export(monitor, symbols, b"ISNIL\r", "RESULT $07")
    build(monitor, symbols, b"OWNCELLS.PAS")
    run(monitor, "3456")
    run_export(monitor, symbols, b"INVALID\r", "ERROR $16 0000")
    run_export(monitor, symbols, b"PEEK\r", "RESULT $3456")
    for src, dll in (
        (b"ARRMATH.PAS", b"ARRMATH.RPD"),
        (b"WRAPSTR.PAS", b"WRAPSTR.RPD"),
        (b"OWNAGG.PAS", b"OWNAGG.RPD"),
    ):
        build(monitor, symbols, src)
        disk_action(monitor, symbols, symbols["key_save_dll"], dll, "DLL SAVED")
    run(monitor, "FF05")
    run_export(monitor, symbols, b"TEXTLEN\r", "RESULT $0006")
    release(monitor, symbols)
    run(monitor, "FF0B")
    run_export(monitor, symbols, b"TEXTLEN\r", "RESULT $000E")
    # Flush the directory and verify re-publication reapplies initial values.
    disk_action(monitor, symbols, 9, b"OWNAGG.RPD", "DLL LOADED")
    run(monitor, "FF05")


def assembly_owned_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"OWNAGG.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\3"
    run(monitor, "FF05")
    release(monitor, symbols)
    run_export(monitor, symbols, b"TEXTLEN\r", "RESULT $0006")


def assembly_owned_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-owned-disk-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_owned_disk_save, reu_kib=reu_kib)
        for name in ("ownagg.pas", "arrmath.pas", "wrapstr.pas"):
            disk_command(working_disk, "-delete", name + ",s")
        run_monitor(working_disk, None, symbols, assembly_owned_disk_reload, reu_kib=reu_kib)


def assembly_stack_pointer_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRSINK.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRSINK.RPD", "DLL SAVED")
    build(monitor, symbols, b"STACKPTR.PAS")
    run(monitor, "1300")
    run_export(monitor, symbols, b"FAULT\r", "ERROR $16 0000")
    run_export(monitor, symbols, b"READ\r", "RESULT $3456")
    release(monitor, symbols)
    run_export(monitor, symbols, b"READ\r", "RESULT $3456")
    if ("parser_helpers_bank" in symbols
            and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run_export(monitor, symbols, b"READ\r", "RESULT $3456")
        build(monitor, symbols, b"STACKPTR.PAS")
        run(monitor, "1300")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"STACKPTR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"STACKPTR.RPD", "DLL LOADED")
    run(monitor, "1300")


def assembly_stack_pointer_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"STACKPTR.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "1300")
    release(monitor, symbols)
    run_export(monitor, symbols, b"READ\r", "RESULT $3456")


def assembly_stack_pointer_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-stack-pointer-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_stack_pointer_disk_save, reu_kib=reu_kib)
        for name in ("stackptr.pas", "ptrsink.pas"):
            disk_command(working_disk, "-delete", name + ",s")
        run_monitor(working_disk, None, symbols, assembly_stack_pointer_disk_reload, reu_kib=reu_kib)


def assembly_record_array_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"PTRSINK.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"PTRSINK.RPD", "DLL SAVED")
    build(monitor, symbols, b"OWNROWS.PAS")
    run(monitor, "2300")
    run_export(monitor, symbols, b"FAULT\r", "ERROR $16 0000")
    run_export(monitor, symbols, b"READ\r", "RESULT $0100")
    if ("parser_helpers_bank" in symbols
            and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run_export(monitor, symbols, b"READ\r", "RESULT $0100")
        build(monitor, symbols, b"OWNROWS.PAS")
        run(monitor, "2300")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"OWNROWS.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"OWNROWS.RPD", "DLL LOADED")
    run(monitor, "2300")


def assembly_record_array_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"OWNROWS.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "2300")
    release(monitor, symbols)
    run_export(monitor, symbols, b"READ\r", "RESULT $0100")


def assembly_record_array_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-record-array-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_record_array_disk_save, reu_kib=reu_kib)
        for name in ("ownrows.pas", "ptrsink.pas"):
            disk_command(working_disk, "-delete", name + ",s")
        run_monitor(working_disk, None, symbols, assembly_record_array_disk_reload, reu_kib=reu_kib)


def assembly_macro_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ABIMATH.PAS")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"MATH.RPD", "DLL SAVED")
    build(monitor, symbols, b"ASMMAC.PAS")
    run(monitor, "002A")
    build(monitor, symbols, b"ASMCTL.PAS")
    run(monitor, "2A")
    if ("parser_helpers_bank" in symbols
            and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "2A")
        build(monitor, symbols, b"ASMCTL.PAS")
        run(monitor, "2A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ASMCTL.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ASMCTL.RPD", "DLL LOADED")
    build(monitor, symbols, b"ASMMAC.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ASMMAC.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ASMMAC.RPD", "DLL LOADED")
    run(monitor, "002A")


def assembly_macro_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"ASMMAC.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")
    disk_action(monitor, symbols, 9, b"ASMCTL.RPD", "DLL LOADED")
    run(monitor, "2A")


def assembly_macro_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-macro-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_macro_disk_save, reu_kib=reu_kib)
        for name in ("asmmac.pas", "asmctl.pas", "abimath.pas"):
            disk_command(working_disk, "-delete", name + ",s")
        run_monitor(working_disk, None, symbols, assembly_macro_disk_reload, reu_kib=reu_kib)


def assembly_macro_library_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ASMLIB.PAS")
    run(monitor, "2A")
    build(monitor, symbols, b"ASMLIB2.PAS")
    run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")
    if ("parser_helpers_bank" in symbols
            and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"ASMLIB2.PAS")
        run(monitor, "2A")

    library = (ROOT / "examples/sample.mac").read_bytes().replace(b"\n", b"\r")
    opcode = library.index(b"adc")
    source_base = symbols["source"]

    def update_library(query, skip, replacement):
        offset = library.index(query)
        disk_action(monitor, symbols, 0x89, b"SAMPLE.MAC", "SOURCE LOADED")
        monitor.keyboard(b"\x05\x13\x06")
        monitor.wait_for("FIND", last_line=True)
        monitor.keyboard(query.upper() + b"\r")
        monitor.wait_state(symbols["edit_cursor"], offset.to_bytes(2, "little"))
        width = len(replacement)
        monitor.keyboard(b"\x1d" * (skip + width) + b"\x14" * width + replacement)
        monitor.wait_state(source_base + offset + skip, replacement)
        monitor.keyboard(b"\x03")
        monitor.keyboard(bytes([symbols["key_update_source"]]))
        monitor.wait_for("SOURCE SAVED", last_line=True)
        monitor.wait_state(symbols["source_changed"], b"\0")

    def fingerprint():
        return tuple(monitor.memory(symbols[key]) for key in ("module_sum", "module_sum_hi"))

    valid = fingerprint()
    update_library(b".repeat ", len(b".repeat "), b" 3")
    build(monitor, symbols, b"ASMLIB.PAS")
    run(monitor, "21")
    build(monitor, symbols, b"ASMLIB2.PAS")
    run(monitor, "21")
    updated = fingerprint()
    assert updated != valid
    assert monitor.memory(symbols["module_count"]) == b"\1"
    assert monitor.memory(symbols["module_providers"]) == b"\0"

    def failed_build(filename, error, caret_text, definition=None):
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
        source = monitor.memory(source_base, 512).split(b"\0", 1)[0]
        caret = source.index(caret_text)
        offset = caret if definition is None else definition
        channels = monitor.memory(0x98)
        monitor.keyboard(b"\x85")
        monitor.wait_for(f"ERROR ${error:02X} {offset:04X}", last_line=True)
        assert monitor.memory(symbols["last_error"]) == bytes([error])
        assert monitor.memory(symbols["source_error_offset"], 2) == caret.to_bytes(2, "little")
        assert monitor.memory(0x98) == channels
        assert fingerprint() == updated
        return caret

    update_library(b"adc", 0, b"???")
    caret = failed_build(b"ASMLIB2.PAS", symbols["err_syntax"], b".mcall AddMany", 0x4000 + opcode)
    monitor.keyboard(bytes([symbols["key_edit_error"]]))
    monitor.wait_state(symbols["edit_cursor"], caret.to_bytes(2, "little"))
    monitor.wait_for("CURSORS MOVE")
    monitor.keyboard(b"\x03")
    run(monitor, "21")
    first_definition = library.index(b".macro")
    for filename, error, import_text, definition in (
        (b"MLNONE.PAS", "err_source_io", b".mlib missing.mac", None),
        (b"MLBIN.PAS", "err_source_text", b".mlib binary.mac", None),
        (b"MLWIDE.PAS", "err_limit", b".mlib wide.mac", None),
        (b"MLCYCLE.PAS", "err_syntax", b".mlib cycle.mac", 0x4000),
        (b"MLOPEN.PAS", "err_syntax", b".mlib open.mac", 0x4000 + len(b".macro Unclosed\r")),
        (b"MLDUP.PAS", "err_syntax", b".mlib second.mac", 0x4300 + first_definition),
        (b"MLMANY.PAS", "err_limit", b".mlib missing.mac", None),
    ):
        failed_build(filename, symbols[error], import_text, definition)
    release(monitor, symbols)
    run(monitor, "21")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"MACLIB.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"MACLIB.RPD", "DLL LOADED")


def assembly_macro_library_reload(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, 12, b"MACLIB.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\1"
    run(monitor, "21")
    release(monitor, symbols)
    run(monitor, "21")


def assembly_macro_library_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-macro-library-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        sample = (ROOT / "examples/asmlib.pas").read_bytes().replace(b"\n", b"\r")
        source = sample.replace(b"    lda #6\r", b"    .mlib aux.mac\r    .mcall Start\r")
        library = (ROOT / "examples/sample.mac").read_bytes().replace(b"\n", b"\r")
        aux = b".macro Start\r    lda #6\r.endmacro\r;"
        fixtures = {
            "asmlib2.pas": source,
            "aux.mac": aux.ljust(768, b" "),
            "second.mac": library,
            "binary.mac": b"\x80",
            "wide.mac": aux.ljust(769, b" "),
            "cycle.mac": b".mlib cycle.mac\r",
            "open.mac": b".macro Unclosed\r",
        }
        for name, includes in (
            ("mlnone", b"missing.mac"),
            ("mlbin", b"binary.mac"),
            ("mlwide", b"wide.mac"),
            ("mlcycle", b"cycle.mac"),
            ("mlopen", b"open.mac"),
            ("mldup", b"sample.mac\r    .mlib second.mac"),
            ("mlmany", b"sample.mac\r    .mlib aux.mac\r    .mlib missing.mac"),
        ):
            fixtures[name + ".pas"] = sample.replace(b"sample.mac", includes)
        staged = Path(folder) / "fixture"
        for filename, content in fixtures.items():
            staged.write_bytes(content)
            disk_command(working_disk, "-write", staged, filename + ",s")
        run_monitor(working_disk, None, symbols, assembly_macro_library_save, reu_kib=reu_kib)
        for filename in ("asmlib.pas", "sample.mac", *fixtures):
            disk_command(working_disk, "-delete", filename + ",s")
        run_monitor(working_disk, None, symbols, assembly_macro_library_reload, reu_kib=reu_kib)


def assembly_dispatch_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ASMDSP.PAS")
    run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")
    if ("parser_helpers_bank" in symbols and
            monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"ASMDSP.PAS")
        run(monitor, "2A")
    assert monitor.memory(symbols["module_providers"]) == b"\0"
    disk_action(monitor, symbols, symbols["key_save_compact"], b"DISPATCH.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"DISPATCH.RPD", "DLL LOADED")

def assembly_dispatch_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"DISPATCH.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")

def assembly_dispatch_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-dispatch-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_dispatch_disk_save, reu_kib=reu_kib)
        disk_command(working_disk, "-delete", "asmdsp.pas,s")
        run_monitor(working_disk, None, symbols, assembly_dispatch_disk_reload, reu_kib=reu_kib)


def assembly_named_data_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"DATATAB.PAS")
    assert monitor.memory(symbols["module_providers"]) == b"\0"
    run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")
    if ("parser_helpers_bank" in symbols
            and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"DATATAB.PAS")
        run(monitor, "2A")
    fingerprint = tuple(monitor.memory(symbols[field]) for field in ("module_sum", "module_sum_hi"))
    disk_action(monitor, symbols, 0x89, b"BADDEAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02")
    offset = bad_named_data_source().index(b".byte 256") + len(b".byte 256")
    assert monitor.memory(symbols["source_error_offset"], 2) == offset.to_bytes(2, "little")
    assert tuple(monitor.memory(symbols[field]) for field in ("module_sum", "module_sum_hi")) == fingerprint
    run(monitor, "2A")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"DATATAB.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"DATATAB.RPD", "DLL LOADED")


def assembly_named_data_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"DATATAB.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "2A")
    release(monitor, symbols)
    run(monitor, "2A")


def bad_named_data_source():
    source = (ROOT / "examples" / "datatab.pas").read_bytes()
    return source.replace(b".word &Discard", b".byte 256", 1).replace(b"\n", b"\r")


def assembly_named_data_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-data-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        fixture = Path(folder) / "baddead.pas"
        fixture.write_bytes(bad_named_data_source())
        disk_command(working_disk, "-write", fixture, "baddead.pas,s")
        run_monitor(working_disk, None, symbols, assembly_named_data_disk_save, reu_kib=reu_kib)
        disk_command(working_disk, "-delete", "datatab.pas,s")
        run_monitor(working_disk, None, symbols, assembly_named_data_disk_reload, reu_kib=reu_kib)


def assembly_initializer_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"TRIMINIT.PAS")
    run(monitor, "1234")
    for field, value in (("initial_count", 3), ("array_init_offset", 255), ("array_init_length", 4)):
        assert monitor.memory(symbols[field]) == bytes([value])
    if ("parser_helpers_bank" in symbols
            and monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"):
        poison_assembly_snapshots(monitor, symbols)
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        build(monitor, symbols, b"TRIMINIT.PAS")
        run(monitor, "1234")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"TRIMINIT.RPD", "DLL SAVED")
    build(monitor, symbols, b"TRIMUSE.PAS")
    run(monitor, "BF00")
    disk_action(monitor, symbols, symbols["key_save_compact"], b"TRIMUSE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"TRIMUSE.RPD", "DLL LOADED")


def assembly_initializer_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    disk_action(monitor, symbols, 12, b"TRIMUSE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\3"
    run(monitor, "BF00")
    release(monitor, symbols)
    run(monitor, "BF00")


def assembly_initializer_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-initializers-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_initializer_disk_save, reu_kib=reu_kib)
        for name in ("triminit.pas", "trimuse.pas"):
            disk_command(working_disk, "-delete", name + ",s")
        run_monitor(working_disk, None, symbols, assembly_initializer_disk_reload, reu_kib=reu_kib)


def assembly_abi_disk_save(monitor, symbols):
    enter(monitor, symbols)
    for source, module, result, key in (
        (b"ABIMATH.PAS", b"MATH.RPD", None, "key_save_compact"),
        (b"ASMCALL.PAS", b"BRIDGE.RPD", "FFEC", "key_save_dll"),
        (b"ABICALL.PAS", b"CALLER.RPD", "FFED", "key_save_compact"),
    ):
        build(monitor, symbols, source)
        if result is not None:
            run(monitor, result)
        disk_action(monitor, symbols, symbols[key], module, "DLL SAVED")
        if key == "key_save_compact":
            full_name = module.replace(b".RPD", b"FULL.RPD")
            disk_action(monitor, symbols, symbols["key_save_dll"], full_name, "DLL SAVED")
    disk_action(monitor, symbols, 9, b"CALLER.RPD", "DLL LOADED")
    build(monitor, symbols, b"SPACER.PAS")
    build(monitor, symbols, b"MACYCLE.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"MACYCLE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"MACYCLE.RPD", "DLL LOADED")


def assembly_abi_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")
    fingerprint = tuple(monitor.memory(symbols[field]) for field in ("module_sum", "module_sum_hi"))
    for number, code in enumerate((12, 4, 6, 6, 4)):
        root = f"FAIL{number}.RPD".encode()
        disk_action(monitor, symbols, 12, root, f"ERROR ${code:02X}")
        assert monitor.memory(symbols["last_error"]) == bytes([code])
        if number in (0, 2, 3, 4):
            monitor.wait_for(f"FILE MATH{number}.RPD")
        if number == 1:
            monitor.wait_for("IMPORT MATH1.ADD")
        if number == 4:
            monitor.wait_for("DEPENDENCY CYCLE")
        assert monitor.memory(symbols["module_count"]) == b"\1"
        assert monitor.memory(symbols["module_slots"]) == b"\1"
        assert monitor.memory(symbols["current_slot"]) == b"\0"
        assert tuple(monitor.memory(symbols[field]) for field in
                     ("module_sum", "module_sum_hi")) == fingerprint
        run(monitor, "0A")
    disk_action(monitor, symbols, 12, b"CALLER.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\4"
    run(monitor, "FFED")
    release(monitor, symbols)
    run(monitor, "FFED")


def assembly_abi_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-mixed-dll-closure-") as folder:
        working_disk = Path(folder) / disk.name
        fixture = Path(folder) / "fixture"
        shutil.copyfile(disk, working_disk)

        def put(filename, payload):
            fixture.write_bytes(payload)
            disk_command(working_disk, "-write", fixture, filename + ",s")

        def canonical(filename):
            disk_command(working_disk, "-read", filename + ",s", fixture)
            payload = fixture.read_bytes()
            assert payload == with_object_checksum(payload[:-2])
            return payload[:-2]

        def unit_key(payload, old, new):
            meta = payload[0x100:0x200]
            key = old.encode().ljust(8, b"\0")
            assert meta.count(key) == 1
            replaced = meta.replace(key, new.encode().ljust(8, b"\0"))
            return payload[:0x100] + replaced + payload[0x200:]

        math_source = (ROOT / "examples/abimath.pas").read_text()
        for name, source in (
            ("spacer.pas", unit("Spacer", "1").replace(": byte", ": word")),
            ("macycle.pas", math_source.replace("a + b", "a + b + Spacer.Value()")),
        ):
            put(name, source.replace("\n", "\r").encode("ascii"))
        run_monitor(working_disk, None, symbols, assembly_abi_disk_save, reu_kib=reu_kib)
        for name in ("abimath.pas", "asmcall.pas", "abicall.pas", "spacer.pas", "macycle.pas"):
            disk_command(working_disk, "-delete", name + ",s")

        caller = canonical("callerfull.rpd")
        bridge = canonical("bridge.rpd")
        math = canonical("mathfull.rpd")
        cycle = canonical("macycle.rpd")
        for number in range(5):
            child = f"brdg{number}"
            provider = f"math{number}"
            put(f"fail{number}.rpd", with_object_checksum(unit_key(caller, "bridge", child)))
            changed = unit_key(bridge, "bridge", child)
            put(f"{child}.rpd", with_object_checksum(unit_key(changed, "math", provider)))
            if number == 0:
                continue
            candidate = bytearray(unit_key(cycle if number == 4 else math, "math", provider))
            if number == 1:
                candidate[0x118] = (candidate[0x118] & ~3) | symbols["type_byte"]
            elif number == 3:
                candidate[0x10e] = symbols["max_exports"] + 1
            elif number == 4:
                candidate = unit_key(candidate, "spacer", "caller")
            checked = bytearray(with_object_checksum(candidate))
            if number == 2:
                checked[-1] ^= 1
            put(f"{provider}.rpd", checked)
        run_monitor(working_disk, None, symbols, assembly_abi_disk_reload, reu_kib=reu_kib)


def assembly_near_disk_save(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"ASMNEAR.PAS")
    run(monitor, "1134")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ASMNEAR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, 9, b"ASMNEAR.RPD", "DLL LOADED")


def assembly_near_disk_reload(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"A.PAS")  # Move the near state's slot in the fresh session.
    disk_action(monitor, symbols, 9, b"ASMNEAR.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "1134")
    for source in (b"NEAROLD.RPD", b"NEARSLOT.RPD", b"NEARHI.RPD"):
        disk_action(monitor, symbols, 9, source, "ERROR $06")
        assert monitor.memory(symbols["last_error"]) == b"\6"
        assert monitor.memory(symbols["module_count"]) == b"\2"
    release(monitor, symbols)
    run(monitor, "1034")


def assembly_near_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-near-") as folder:
        working_disk = Path(folder) / disk.name
        fixture = Path(folder) / "fixture.rpd"
        shutil.copyfile(disk, working_disk)
        run_monitor(working_disk, None, symbols, assembly_near_disk_save, reu_kib=reu_kib)
        disk_command(working_disk, "-delete", "asmnear.pas,s")
        disk_command(working_disk, "-read", "asmnear.rpd,s", fixture)
        canonical = fixture.read_bytes()
        assert len(canonical) == 514
        assert canonical[0x100:0x103] == b"RP" + bytes([symbols["object_raw_near"]])
        assert canonical == with_object_checksum(canonical[:-2])
        assert canonical[2:5] == bytes([0x2c, 2, 0])  # BIT abs, owned byte slot, zero high byte.
        for name, offset, value in (
            ("nearold", 0x102, symbols["object_image_relocation"]),
            ("nearslot", 3, symbols["state_width"]),
            ("nearhi", 4, 1),
        ):
            malformed = bytearray(canonical[:-2])
            malformed[offset] = value
            fixture.write_bytes(with_object_checksum(malformed))
            disk_command(working_disk, "-write", fixture, name + ".rpd,s")
        run_monitor(working_disk, None, symbols, assembly_near_disk_reload, reu_kib=reu_kib)


def assembly_relocation_disk_roundtrip(disk, symbols, reu_kib):
    with tempfile.TemporaryDirectory(prefix="rp-assembly-relocation-") as folder:
        working_disk = Path(folder) / disk.name
        shutil.copyfile(disk, working_disk)
        assembly_relocation_disk_cases(working_disk, Path(folder), symbols, reu_kib)


def assembly_relocation_disk_cases(disk, stage, symbols, reu_kib):
    ifile = stage / "fixture"
    for name, source in (
        ("asmwide.pas", assembly_wide_relocation_source()),
        ("addruse.pas", unit("AddrUse", "Image.Value() + 1")),
    ):
        ifile.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", ifile, name + ",s")
    run_monitor(disk, None, symbols, assembly_relocation_disk_save, reu_kib=reu_kib)
    for name in ("asmaddr.pas", "asmwide.pas", "addruse.pas", "asmbranch.pas"):
        disk_command(disk, "-delete", name + ",s")
    disk_command(disk, "-read", "imagef.rpd,s", ifile)
    small = ifile.read_bytes()
    assert len(small) == 514 and small[0x100:0x103] == b"RP\x4b"
    assert small == with_object_checksum(small[:-2])
    assert small[1:5] == bytes([6, 0, 30, 0])
    assert small[0x139:0x13d] == bytes([1, 0x8c, 3, 0x8c])
    assert small[0x13f:0x141] == bytes([14, 0x8d])
    disk_command(disk, "-read", "wideasm.rpd,s", ifile)
    wide = ifile.read_bytes()
    assert len(wide) == 770 and wide[0x100:0x103] == b"RP\x4c"
    assert wide == with_object_checksum(wide[:-2])
    assert wide[0xff] == 17 and wide[0x200] == 1
    cases = (
        ("oldrel", small, 0x102, 73),             # legacy version, valid layout
        ("badword", small, 2, 2),                # image target outside both pages
        ("badhigh", small, 14, 1),               # nonexistent image page in byte fixup
        ("overlap", small, 0x13b, 2),            # second fixup overlaps the first
        ("badwidth", small, 0x143, small[0x103]-4),  # word crosses the terminal RTS
        ("badkind", small, 0x13a, 0x8e),         # undefined relocation kind
        ("badpage", wide, 0x200, 2),             # high byte of a split word operand
    )
    for name, source, offset, byte in cases:
        malformed = bytearray(source[:-2])
        malformed[offset] = byte
        ifile.write_bytes(with_object_checksum(malformed))
        disk_command(disk, "-write", ifile, name + ".rpd,s")
    run_monitor(disk, None, symbols, assembly_relocation_disk_reload, reu_kib=reu_kib)


def assembly_package(disk, symbols, reu_kib):
    assembly_disk_roundtrip(disk, symbols, reu_kib)
    assembly_relocation_disk_roundtrip(disk, symbols, reu_kib)
    assembly_near_disk_roundtrip(disk, symbols, reu_kib)
    assembly_macro_disk_roundtrip(disk, symbols, reu_kib)
    assembly_macro_library_roundtrip(disk, symbols, reu_kib)
    assembly_dispatch_disk_roundtrip(disk, symbols, reu_kib)
    if reu_kib > 128:
        assembly_extended_source_roundtrip(disk, symbols, reu_kib)
    assembly_editor_source_roundtrip(disk, symbols, reu_kib)
    assembly_canonical_roundtrip(disk, symbols, reu_kib)
    assembly_named_data_disk_roundtrip(disk, symbols, reu_kib)
    assembly_initializer_disk_roundtrip(disk, symbols, reu_kib)
    assembly_abi_disk_roundtrip(disk, symbols, reu_kib)
    run_monitor(disk, None, symbols, assembly_state_packaged, reu_kib=reu_kib)
    assembly_reference_disk_roundtrip(disk, symbols, reu_kib)
    assembly_owned_disk_roundtrip(disk, symbols, reu_kib)
    assembly_stack_pointer_disk_roundtrip(disk, symbols, reu_kib)
    assembly_record_array_disk_roundtrip(disk, symbols, reu_kib)
    run_monitor(disk, None, symbols, assembly_record_packaged, reu_kib=reu_kib)


def main():
    base = ROOT / "build/runtimepascal-readyos.d81"
    with tempfile.TemporaryDirectory(prefix="rp-acceptance-") as folder:
        for target, reu_kib, image in (
            ("standalone", 128, ROOT / "build/runtimepascal.prg"),
            ("ReadyOS", 1024, base),
        ):
            disk = Path(folder) / f"{target}.d81"
            shutil.copyfile(base, disk)
            symbols = symbols_for(image)
            for stage in (acceptance_build, acceptance_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            shutil.copyfile(base, disk)
            assembly_package(disk, symbols, reu_kib)
            for name, overflow in (("bound", False), ("boundx", True)):
                fixture = Path(folder) / f"{name}.pas"
                fixture.write_bytes(statement_capacity_source(overflow).encode("ascii"))
                disk_command(disk, "-write", fixture, fixture.name + ",s")
            invalid_reference = Path(folder) / "badref.pas"
            invalid_reference.write_bytes(invalid_string_reference_source())
            disk_command(disk, "-write", invalid_reference, "badref.pas,s")
            buffer_state_fixtures(disk, folder, symbols["source_limit"])
            run_monitor(disk, None, symbols, buffer_state_resume, reu_kib=reu_kib)
            incompatible_provider = Path(folder) / "badabi.pas"
            incompatible_provider.write_bytes(incompatible_string_provider_source())
            disk_command(disk, "-write", incompatible_provider, "badabi.pas,s")
            for stage in (array_parameters_save, array_parameters_reload, boolean_state_save, boolean_state_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (string_reference_copy_save, string_reference_copy_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (string_reference_compare_save, string_reference_compare_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (string_reference_concat_save, string_reference_concat_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (typed_pointer_save, typed_pointer_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (typed_pointer_write_save, typed_pointer_write_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (typed_pointer_compare_save, typed_pointer_compare_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (array_element_pointer_save, array_element_pointer_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (named_type_save, named_type_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (named_array_type_save, named_array_type_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (record_save, record_reload, record_initializer_save, record_initializer_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (record_array_save, record_array_reload, row_initializer_save, row_initializer_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (row_pointer_save, row_pointer_reload, pointer_alias_save, pointer_alias_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (pointer_argument_save, pointer_argument_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (early_exit_save, early_exit_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (local_frame_save, local_frame_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            shutil.copyfile(base, disk)
            for stage in (frame_pointer_save, frame_pointer_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (character_string_save, character_string_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            full_term_source(disk, folder, symbols["source_limit"])
            for stage in (paged_terms_save, paged_terms_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            for stage in (paged_statements_save, paged_statements_reload):
                run_monitor(disk, None, symbols, stage, reu_kib=reu_kib)
            print(f"VICE {target}, {reu_kib} KiB REU: packaged disk acceptance passed")
        disk = Path(folder) / "ReadyOS-bankless.d81"
        shutil.copyfile(base, disk)
        symbols = symbols_for(base)
        run_monitor(disk, None, symbols, bankless_disk_seed_resume, reu_kib=128)
        print("VICE 128 KiB ReadyOS: packed assembler and Disk survived two launcher resumes")
        assembly_package(disk, symbols, 128)
        print("VICE bankless ReadyOS, 128 KiB REU: packaged disk acceptance passed")


if __name__ == "__main__":
    main()
