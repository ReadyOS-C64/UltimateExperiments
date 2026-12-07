"""Replay the mixed-language report workshop from live build to the Heap handoff."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for


SOURCES = (
    "SESSION", "SESSION2", "TAGFMT", "TAGFMT2", "TAGBAD", "REPORT", "REPORT2",
    "SESSION3", "INSPECT", "INSPECT2",
)
UNITS = ("GRID", "ROWREAD", "VIEWGRID", "NATIVE", "ASMUSE", "SESSION", "TAGFMT", "REPORT")
PROFILES = {
    "standalone": ("standalone", 128),
    "bankless": ("readyos", 128),
    "backed": ("readyos", 1024),
}


def select(monitor, symbols, name):
    current = symbols["current_slot"]
    names = symbols["module_names"]
    count = monitor.memory(symbols["module_count"])[0]
    for _ in range(count):
        slot = monitor.memory(current)[0]
        unit = monitor.memory(names + slot * 8, 8).rstrip(b"\0").upper()
        if unit == name.encode("ascii"):
            return
        monitor.keyboard(b"\x8c")
        monitor.wait_state(current, bytes([(slot + 1) % count]))
    raise AssertionError(f"Expected registered unit {name}")


def export(monitor, symbols, name, expected, *arguments):
    entry = (name + "\r").encode("ascii")
    values = tuple((argument + "\r").encode("ascii") for argument in arguments)
    run_export(monitor, symbols, entry, expected, arguments=values)


def source(monitor, symbols, name):
    build(monitor, symbols, (name + ".PAS").encode("ascii"))


def save(monitor, symbols, name):
    filename = (name + ".RPD").encode("ascii")
    disk_action(monitor, symbols, symbols["key_save_dll"], filename, "DLL SAVED")


def report_workshop_live(monitor, symbols):
    enter(monitor, symbols)
    for name in UNITS:
        source(monitor, symbols, name)
    run(monitor, "1255")
    export(monitor, symbols, "TAG", "RESULT $044B")

    source(monitor, symbols, "GRID2")
    select(monitor, symbols, "REPORT")
    run(monitor, "2055")
    export(monitor, symbols, "TAG", "RESULT $0648")

    source(monitor, symbols, "TAGFMT2")
    select(monitor, symbols, "REPORT")
    export(monitor, symbols, "TAG", "RESULT $0449")

    disk_action(monitor, symbols, 0x89, b"TAGBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $04")
    assert monitor.memory(symbols["last_error"]) == b"\x04"
    select(monitor, symbols, "REPORT")
    export(monitor, symbols, "TAG", "RESULT $0449")

    source(monitor, symbols, "SESSION2")
    source(monitor, symbols, "REPORT2")
    export(monitor, symbols, "SAVED", "RESULT $0000", "0")
    export(monitor, symbols, "SAVE", "PROCEDURE COMPLETE")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")
    export(monitor, symbols, "SAVED", "RESULT $0449", "1")

    select(monitor, symbols, "VIEWGRID")
    export(monitor, symbols, "CHANGE", "PROCEDURE COMPLETE")
    select(monitor, symbols, "REPORT")
    run(monitor, "202E")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")
    release(monitor, symbols)
    run(monitor, "202E")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")

    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        export(monitor, symbols, "SAVED", "RESULT $2055", "0")

    source(monitor, symbols, "REPORT2")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")
    source(monitor, symbols, "SESSION2")
    select(monitor, symbols, "REPORT")
    export(monitor, symbols, "SAVED", "RESULT $0000", "0")
    run(monitor, "202E")

    source(monitor, symbols, "GRID2")
    select(monitor, symbols, "REPORT")
    export(monitor, symbols, "SAVE", "PROCEDURE COMPLETE")
    select(monitor, symbols, "VIEWGRID")
    export(monitor, symbols, "CHANGE", "PROCEDURE COMPLETE")
    select(monitor, symbols, "REPORT")
    run(monitor, "202E")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")

    for name in UNITS:
        select(monitor, symbols, name)
        save(monitor, symbols, name)

    report_workshop_record(monitor, symbols)


def report_workshop_record(monitor, symbols):
    source(monitor, symbols, "GRID2")
    source(monitor, symbols, "SESSION3")
    select(monitor, symbols, "REPORT")
    export(monitor, symbols, "SAVED", "RESULT $0000", "0")
    export(monitor, symbols, "SAVE", "PROCEDURE COMPLETE")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_for("DLL UNLOADED")

    for name in ("INSPECT", "INSPECT2"):
        source(monitor, symbols, name)
        run(monitor, "2055")
        export(monitor, symbols, "READ", "RESULT $0449", "1")
        export(monitor, symbols, "READ", "RESULT $2056", "2")
        run(monitor, "2055")

    disk_action(monitor, symbols, 0x89, b"LOOKBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02", last_line=False)
    assert monitor.memory(symbols["last_error"]) == b"\x02"
    release(monitor, symbols)
    run(monitor, "2055")
    save(monitor, symbols, "INSPECT")

    select(monitor, symbols, "SESSION")
    save(monitor, symbols, "SESSION3")
    select(monitor, symbols, "INSPECT")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_for("DLL UNLOADED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"REPORT.RPD", "DLL LOADED")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")


def report_workshop_cold(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_dll"], b"REPORT.RPD", "UNIT NOT LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    disk_action(monitor, symbols, symbols["key_load_library"], b"REPORT.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == bytes([len(UNITS)])
    run(monitor, "2055")
    export(monitor, symbols, "TAG", "RESULT $0449")
    export(monitor, symbols, "SAVED", "RESULT $0000", "0")
    export(monitor, symbols, "SAVED", "RESULT $0000", "1")
    export(monitor, symbols, "SAVE", "PROCEDURE COMPLETE")
    export(monitor, symbols, "SAVED", "RESULT $2055", "0")


def report_record_cold(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"INSPECT.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x07"
    run(monitor, "0000")
    select(monitor, symbols, "SESSION")
    run_export(monitor, symbols, b"REMEMBER\r", "PROCEDURE COMPLETE", arguments=(b"2055\r", b"0449\r"))
    select(monitor, symbols, "INSPECT")
    run(monitor, "2055")
    export(monitor, symbols, "READ", "RESULT $0449", "1")
    release(monitor, symbols)
    export(monitor, symbols, "READ", "RESULT $2056", "2")
    run(monitor, "2055")

    source(monitor, symbols, "RECVIEW")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    run(monitor, "2055")
    export(monitor, symbols, "TAG", "RESULT $0449")
    export(monitor, symbols, "TRIAL", "RESULT $2056")
    release(monitor, symbols)
    run(monitor, "2055")

    select(monitor, symbols, "SESSION")
    run_export(monitor, symbols, b"REMEMBER\r", "PROCEDURE COMPLETE", arguments=(b"20FF\r", b"0449\r"))
    select(monitor, symbols, "RECVIEW")
    run(monitor, "20FF")
    export(monitor, symbols, "TRIAL", "RESULT $2100")

    select(monitor, symbols, "INSPECT")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_for("ERROR $11 0000", last_line=True)

    select(monitor, symbols, "RECVIEW")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_state(symbols["module_count"], b"\x07")
    monitor.wait_for("DLL UNLOADED")
    select(monitor, symbols, "SESSION")
    run_export(monitor, symbols, b"REMEMBER\r", "PROCEDURE COMPLETE", arguments=(b"202E\r", b"0449\r"))
    source(monitor, symbols, "PRESET")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    run(monitor, "20FF")
    select(monitor, symbols, "INSPECT")
    run(monitor, "202E")
    select(monitor, symbols, "PRESET")
    export(monitor, symbols, "RESTORE", "PROCEDURE COMPLETE")
    select(monitor, symbols, "INSPECT")
    run(monitor, "20FF")
    export(monitor, symbols, "READ", "RESULT $0449", "1")
    release(monitor, symbols)
    export(monitor, symbols, "READ", "RESULT $2100", "2")
    run(monitor, "20FF")
    select(monitor, symbols, "PRESET")
    save(monitor, symbols, "PRESET-F")
    monitor.wait_for("DLL SAVED", last_line=True)
    disk_action(monitor, symbols, symbols["key_save_compact"], b"PRESET.RPD", "DLL SAVED")
    monitor.wait_for("DLL SAVED", last_line=True)
    disk_action(monitor, symbols, symbols["key_load_dll"], b"PRESET.RPD", "DLL LOADED")
    run(monitor, "20FF")


def report_preset_cold(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"PRESET.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x07"
    run(monitor, "20FF")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"INSPECT.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    run(monitor, "0000")
    export(monitor, symbols, "READ", "RESULT $0000", "1")
    select(monitor, symbols, "PRESET")
    export(monitor, symbols, "RESTORE", "PROCEDURE COMPLETE")
    select(monitor, symbols, "INSPECT")
    run(monitor, "20FF")
    export(monitor, symbols, "READ", "RESULT $0449", "1")

    select(monitor, symbols, "PRESET")
    slot = monitor.memory(symbols["current_slot"])
    disk_action(monitor, symbols, symbols["key_load_dll"], b"BADPRE.RPD", "ERROR $06")
    assert monitor.memory(symbols["last_error"]) == b"\x06"
    assert monitor.memory(symbols["current_slot"]) == slot
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    run(monitor, "20FF")
    select(monitor, symbols, "INSPECT")
    run(monitor, "20FF")

    replace_preset(monitor, symbols)
    tune_grid(monitor, symbols)
    transfer_reading(monitor, symbols)
    check_failed_pack(monitor, symbols)


def replace_preset(monitor, symbols):
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_state(symbols["module_count"], b"\x07")
    monitor.wait_for("DLL UNLOADED")
    source(monitor, symbols, "USEPRE")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    run(monitor, "20FF")
    export(monitor, symbols, "APPLY", "PROCEDURE COMPLETE")

    select(monitor, symbols, "PRESET")
    preset_slot = monitor.memory(symbols["current_slot"])
    source(monitor, symbols, "PRESETASM")
    assert monitor.memory(symbols["current_slot"]) == preset_slot
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    select(monitor, symbols, "USEPRE")
    run(monitor, "2155")
    select(monitor, symbols, "SESSION")
    export(monitor, symbols, "RECALL", "RESULT $20FF", "0")
    export(monitor, symbols, "RECALL", "RESULT $0449", "1")

    select(monitor, symbols, "USEPRE")
    export(monitor, symbols, "APPLY", "PROCEDURE COMPLETE")
    select(monitor, symbols, "SESSION")
    export(monitor, symbols, "RECALL", "RESULT $2155", "0")
    export(monitor, symbols, "RECALL", "RESULT $0652", "1")
    release(monitor, symbols)
    select(monitor, symbols, "USEPRE")
    run(monitor, "2155")

    disk_action(monitor, symbols, symbols["key_load_dll"], b"PRESET.RPD", "DLL LOADED")
    assert monitor.memory(symbols["current_slot"]) == preset_slot
    select(monitor, symbols, "USEPRE")
    run(monitor, "20FF")
    select(monitor, symbols, "SESSION")
    export(monitor, symbols, "RECALL", "RESULT $2155", "0")
    select(monitor, symbols, "USEPRE")
    export(monitor, symbols, "APPLY", "PROCEDURE COMPLETE")
    select(monitor, symbols, "SESSION")
    export(monitor, symbols, "RECALL", "RESULT $20FF", "0")
    export(monitor, symbols, "RECALL", "RESULT $0449", "1")


def tune_grid(monitor, symbols):
    select(monitor, symbols, "USEPRE")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_state(symbols["module_count"], b"\x07")
    monitor.wait_for("DLL UNLOADED")
    select(monitor, symbols, "SESSION")
    run(monitor, "2055")
    export(monitor, symbols, "RECALL", "RESULT $20FF", "0")

    source(monitor, symbols, "GRIDTUNE")
    run(monitor, "002A")
    export(monitor, symbols, "READAT", "RESULT $2000", "0")
    export(monitor, symbols, "READAT", "RESULT $0001", "2")
    export(monitor, symbols, "SETAT", "PROCEDURE COMPLETE", "1", "0040")
    run(monitor, "0040")
    export(monitor, symbols, "SETAT", "ERROR $17 0000", "3", "9999")
    export(monitor, symbols, "READAT", "ERROR $17 0000", "3")
    release(monitor, symbols)
    run(monitor, "0040")
    export(monitor, symbols, "READAT", "RESULT $2000", "0")
    export(monitor, symbols, "READAT", "RESULT $0001", "2")

    select(monitor, symbols, "SESSION")
    run(monitor, "206B")
    export(monitor, symbols, "RECALL", "RESULT $20FF", "0")
    select(monitor, symbols, "GRIDTUNE")
    export(monitor, symbols, "SETAT", "PROCEDURE COMPLETE", "1", "002A")
    select(monitor, symbols, "SESSION")
    run(monitor, "2055")


def transfer_reading(monitor, symbols):
    select(monitor, symbols, "GRIDTUNE")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_state(symbols["module_count"], b"\x07")
    monitor.wait_for("DLL UNLOADED")
    select(monitor, symbols, "PRESET")
    export(monitor, symbols, "RESTORE", "PROCEDURE COMPLETE")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_state(symbols["module_count"], b"\x06")
    monitor.wait_for("DLL UNLOADED")

    source(monitor, symbols, "SAMPSEND")
    source(monitor, symbols, "SAMPREAD")
    assert monitor.memory(symbols["module_count"]) == b"\x08"
    run(monitor, "0000")
    export(monitor, symbols, "OWN", "RESULT $0000", "0")
    select(monitor, symbols, "SAMPSEND")
    export(monitor, symbols, "PACK", "RESULT $0101")
    select(monitor, symbols, "SAMPREAD")
    run(monitor, "20FF")
    export(monitor, symbols, "OWN", "RESULT $0000", "0")
    export(monitor, symbols, "PULL", "RESULT $0004", "0101", "4")
    export(monitor, symbols, "OWN", "RESULT $20FF", "0")
    export(monitor, symbols, "OWN", "RESULT $0449", "2")

    select(monitor, symbols, "SAMPSEND")
    export(monitor, symbols, "MARK", "PROCEDURE COMPLETE", "9999")
    export(monitor, symbols, "SAVE", "ERROR $0B 0000", "0101", "5")
    select(monitor, symbols, "SAMPREAD")
    run(monitor, "9999")
    export(monitor, symbols, "PULL", "RESULT $0004", "0101", "4")
    export(monitor, symbols, "OWN", "RESULT $20FF", "0")
    for count, error in (("5", "0B"), ("0", "0B"), ("0201", "0F")):
        export(monitor, symbols, "PULL", f"ERROR ${error} 0000", "0101", count)
    release(monitor, symbols)
    run(monitor, "9999")
    export(monitor, symbols, "OWN", "RESULT $20FF", "0")
    export(monitor, symbols, "OWN", "RESULT $0449", "2")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "9999")
        export(monitor, symbols, "OWN", "RESULT $20FF", "0")

    source(monitor, symbols, "SAMPSEND")
    select(monitor, symbols, "SAMPREAD")
    run(monitor, "0000")
    export(monitor, symbols, "OWN", "RESULT $20FF", "0")
    export(monitor, symbols, "PULL", "RESULT $0004", "0101", "4")
    export(monitor, symbols, "DROP", "RESULT $0001", "0101")
    export(monitor, symbols, "PULL", "ERROR $0A 0000", "0101", "4")
    export(monitor, symbols, "OWN", "RESULT $20FF", "0")
    select(monitor, symbols, "SESSION")
    export(monitor, symbols, "RECALL", "RESULT $20FF", "0")
    export(monitor, symbols, "RECALL", "RESULT $0449", "1")


def check_failed_pack(monitor, symbols):
    source(monitor, symbols, "SENDBAD")
    export(monitor, symbols, "PACK", "ERROR $0B 0000")
    source(monitor, symbols, "SAMPSEND")
    # Generation 2 belonged to the failed Pack. Generation 3 in slot 1 proves it was freed.
    export(monitor, symbols, "PACK", "RESULT $0301")
    last_slot = 7 if "readyos_token" in symbols else 8
    other_handles = [f"{0x100 + slot:04X}" for slot in range(2, last_slot + 1)]
    for handle in other_handles:
        export(monitor, symbols, "PACK", f"RESULT ${handle}")
    export(monitor, symbols, "MARK", "PROCEDURE COMPLETE", "9999")
    export(monitor, symbols, "PACK", "ERROR $09 0000")
    run(monitor, "9999")
    select(monitor, symbols, "SAMPREAD")
    export(monitor, symbols, "OWN", "RESULT $20FF", "0")
    for handle in ("0301", *other_handles):
        export(monitor, symbols, "DROP", "RESULT $0001", handle)


def replay(products, original, profile, standard, reu_kib=None):
    host, reu = PROFILES[profile]
    symbols = symbols_for(products / host / "probe.prg")
    cached = "stock_cache_enabled" in symbols
    memory = reu_kib if reu_kib is not None else (max(256, reu) if cached else reu)
    if cached and profile == "bankless":
        raise SystemExit("The bankless replay applies to the original 128 KiB ReadyOS disk.")
    if cached and memory < 256:
        raise SystemExit("The boot-time cache build requires at least 256 KiB REU.")
    edition = "cache-" if cached else ""
    log_directory = ROOT / "build" / "workshop" / f"{edition}{profile}-{standard}-{memory}"
    log_directory.mkdir(parents=True, exist_ok=True)
    options = dict(reu_kib=memory, vice_args=(f"-{standard}",), log_directory=log_directory)
    with TemporaryDirectory(prefix="rp-workshop-") as directory:
        temporary = Path(directory)
        disk = temporary / "workshop.d81"
        copyfile(original, disk)
        for name in SOURCES:
            filename = name.lower() + ".pas"
            disk_command(disk, "-write", ROOT / "examples" / filename, filename + ",s")
        bad = temporary / "lookbad.pas"
        inspector = (ROOT / "examples/inspect.pas").read_text()
        bad.write_text(inspector.replace("Session.Reading", "record Total, TagCode: word end"))
        disk_command(disk, "-write", bad, "lookbad.pas,s")
        run_monitor(disk, None, symbols, report_workshop_live, **options)
        for name in sorted(set(SOURCES + UNITS + ("GRID2", "LOOKBAD"))):
            disk_command(disk, "-delete", name.lower() + ".pas,s")

        typed_disk = temporary / "typed.d81"
        copyfile(disk, typed_disk)
        disk_command(typed_disk, "-delete", "session.rpd,s")
        disk_command(typed_disk, "-rename", "session3.rpd", "session.rpd")
        disk_command(typed_disk, "-write", ROOT / "examples/recview.pas", "recview.pas,s")
        disk_command(typed_disk, "-write", ROOT / "examples/preset.pas", "preset.pas,s")
        run_monitor(disk, None, symbols, report_workshop_cold, **options)
        run_monitor(typed_disk, None, symbols, report_record_cold, **options)
        for name in ("preset", "preset-f"):
            disk_command(typed_disk, "-read", name + ".rpd,s", temporary / (name + ".rpd"))
        compact = (temporary / "preset.rpd").read_bytes()
        full = (temporary / "preset-f.rpd").read_bytes()
        assert len(full) == 514
        assert compact[:256] == full[256:512]
        assert compact[256] == 0xff and compact[-2:] == full[-2:]
        assert len(compact) == 259 + compact[3] < len(full)
        assert compact[257:-2] == full[:compact[3]]
        for name in ("preset.pas", "preset-f.rpd", "recview.pas"):
            disk_command(typed_disk, "-delete", name + ",s")
        damaged = temporary / "badpre.rpd"
        damaged.write_bytes(compact[:-1] + bytes([compact[-1] ^ 1]))
        disk_command(typed_disk, "-write", damaged, "badpre.rpd,s")
        for filename in ("usepre.pas", "presetasm.pas", "gridtune.pas", "sampsend.pas", "sampread.pas"):
            disk_command(typed_disk, "-write", ROOT / "examples" / filename, filename + ",s")
        sender = (ROOT / "examples/sampsend.pas").read_text()
        valid_stash = ".call Heap.Stash, Block, #1, #4"
        assert sender.count(valid_stash) == 1
        failed_sender = temporary / "sendbad.pas"
        failed_sender.write_text(sender.replace(valid_stash, ".call Heap.Stash, Block, #1, #5"))
        disk_command(typed_disk, "-write", failed_sender, "sendbad.pas,s")
        run_monitor(typed_disk, None, symbols, report_preset_cold, **options)
    print(f"{profile} {standard.upper()} at {memory} KiB: reports, Record values, Assembly calls, "
          f"source-free compact preset ({len(compact)} bytes versus {len(full)}), "
          "native preset replacement, checked live grid updates, and Heap handoff passed.",
          flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path, nargs="?", default=ROOT / "build/release")
    cli.add_argument("--disk", type=Path, help="use a signed D81 that matches the product symbols")
    cli.add_argument("--profile", choices=PROFILES, action="append")
    cli.add_argument("--standard", choices=("pal", "ntsc"), action="append")
    cli.add_argument("--reu-kib", type=int, help="override the selected profile's REU size")
    args = cli.parse_args()
    profiles = args.profile
    if profiles is None:
        hosted = symbols_for(args.products / "readyos" / "probe.prg")
        profiles = ("standalone", "backed") if "stock_cache_enabled" in hosted else PROFILES
    for profile in profiles:
        for standard in args.standard or ("pal", "ntsc"):
            replay(args.products, args.disk or args.products / "runtimepascal.d81",
                   profile, standard, args.reu_kib)
