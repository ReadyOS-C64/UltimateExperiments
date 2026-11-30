"""Run the mixed array and pointer demo from each boot path on the same D81."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run, run_export
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for


PRODUCTS = ROOT / "build/combined"
COMPARISON_FILE = "rpcmpd,s"
DEMO_SOURCES = ("grid", "grid2", "gridbad", "rowread", "viewgrid")


def select_slot(monitor, symbols, target):
    current = monitor.memory(symbols["current_slot"])[0]
    while current != target:
        current = (current + 1) % 3
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([current]))


def verify(monitor, symbols, *, bankless):
    enter(monitor, symbols)
    if "readyos_token" in symbols:
        assert (monitor.memory(symbols["parser_helpers_bank"]) == b"\xff") == bankless
    for name in ("GRID", "ROWREAD", "VIEWGRID"):
        build(monitor, symbols, (name + ".PAS").encode("ascii"))
    run(monitor, "122A")
    run_export(monitor, symbols, b"CHANGE\r", "PROCEDURE COMPLETE")
    run(monitor, "1203")
    release(monitor, symbols)
    run(monitor, "1203")

    registry = (symbols["module_sum"], symbols["module_sum_hi"])
    original = tuple(monitor.memory(address, 8) for address in registry)
    disk_action(monitor, symbols, 0x89, b"GRIDBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], b"\x04")
    assert tuple(monitor.memory(address, 8) for address in registry) == original
    run(monitor, "1203")

    build(monitor, symbols, b"GRID2.PAS")
    select_slot(monitor, symbols, 2)
    run(monitor, "202A")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "202A")

    for slot, name in enumerate((b"GRID.RPD", b"ROWREAD.RPD", b"VIEWGRID.RPD")):
        select_slot(monitor, symbols, slot)
        disk_action(monitor, symbols, symbols["key_save_dll"], name, "DLL SAVED")
    # A drive read flushes the last save before VICE exits.
    disk_action(monitor, symbols, symbols["key_load_dll"], b"VIEWGRID.RPD", "DLL LOADED")


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"VIEWGRID.RPD", "DLL LOADED")
    run(monitor, "202A")
    release(monitor, symbols)
    run(monitor, "202A")


def verify_disk_files(image, work):
    for name, filename in (("rpstand,p", "runtimepascal.prg"),
                           ("rtpascal,p", "runtimepascal-readyos.prg"),
                           ("rptools,s", "runtimepascal-readyos.seed"),
                           (COMPARISON_FILE, "runtimepascal-readyos.compare")):
        extracted = work / filename
        disk_command(image, "-read", name, extracted)
        assert extracted.read_bytes() == (PRODUCTS / filename).read_bytes(), name


def verify_standalone_launch_boundary(image, work):
    program = PRODUCTS / "runtimepascal.prg"
    symbols = symbols_for(program)
    packed = program.read_bytes()
    load = int.from_bytes(packed[:2], "little")
    limit = symbols["boot_load_limit"]
    start = symbols["unpack_boot_block"]
    end = symbols["cold_bootstrap_end"]
    assert symbols["basic_end"] + 2 <= start < end <= symbols["entry"] == 0x1000
    assert load + len(packed) - 2 < limit
    cold_code = packed[start - load + 2:end - load + 2]
    staged = work / "padded.prg"
    staged.write_bytes(packed.ljust(limit - load + 2, b"\0"))
    disk = work / "padded.d81"
    copyfile(image, disk)
    disk_command(disk, "-delete", "rpstand")
    disk_command(disk, "-write", staged, "rpstand")

    def verify_padded_standalone(monitor, addresses):
        monitor.wait_for("READY.")
        monitor.keyboard(b'LOAD"RPSTAND",8\r')
        monitor.wait_for("LOADING")
        monitor.wait_state(start, cold_code, timeout=25)
        monitor.wait_for("READY.", last_line=True)
        assert monitor.memory(0x2D, 2) == limit.to_bytes(2, "little")
        monitor.keyboard(b"PRINT 7\r")
        monitor.wait_for(" 7 ")
        monitor.wait_for("READY.", last_line=True)
        assert monitor.memory(start, len(cold_code)) == cold_code
        monitor.keyboard(b"RUN\r")
        monitor.wait_for("CTRL-L LOAD LIBRARY")
        build(monitor, addresses, b"BYTESEQ.PAS")
        build(monitor, addresses, b"BYTELEN.PAS")
        run(monitor, "0602")

    run_monitor(disk, None, symbols, verify_padded_standalone, reu_kib=128)
    print(f"Standalone BASIC loaded through ${limit - 1:04X}, then built and ran two DLLs.",
          flush=True)


if __name__ == "__main__":
    image = PRODUCTS / "runtimepascal.d81"
    with TemporaryDirectory(prefix="rp-combined-vice-") as temporary:
        work = Path(temporary)
        verify_disk_files(image, work)
        verify_standalone_launch_boundary(image, work)
        for label, program, kib, bankless in (
            ("standalone", "runtimepascal", 128, False),
            ("ReadyOS backed", "runtimepascal-readyos", 1024, False),
            ("ReadyOS bankless", "runtimepascal-readyos", 128, True),
        ):
            disk = work / f"workflow-{kib}-{program}.d81"
            copyfile(image, disk)
            symbols = symbols_for(PRODUCTS / (program + ".prg"))

            def workflow(monitor, addresses):
                verify(monitor, addresses, bankless=bankless)

            run_monitor(disk, None, symbols, workflow, reu_kib=kib)
            for name in DEMO_SOURCES:
                disk_command(disk, "-delete", name + ".pas,s")
            run_monitor(disk, None, symbols, reload, reu_kib=kib)
            print(f"{label}: shared array and pointer, replacement, and fresh DLL reload passed",
                  flush=True)
