"""Verify the standalone record compiler's disk stock and retry paths."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
import struct

from acceptance_vice import assembly_macro_disk_save, build, enter, release, run
from array_var_probe import install_sources
from child_record_address_probe import checks, check_live_projection, live_projection_sources, source_samples
from probe import probe_disk
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


STOCK = "rprsta,s"


def switch_stock(monitor, commands):
    """Issue test-volume DOS commands while leaving the app session open."""
    base = 0x0340
    # SETNAM, SETLFS, OPEN 15, CLOSE 15, then return to the shell.
    code = bytearray()
    for command in commands:
        start = len(code)
        address = base + start + 29
        code.extend((
            0xa9, len(command), 0xa2, address & 255, 0xa0, address >> 8,
            0x20, 0xbd, 0xff,
            0xa9, 15, 0xa2, 8, 0xa0, 15, 0x20, 0xba, 0xff,
            0x20, 0xc0, 0xff, 0xa9, 15, 0x20, 0xc3, 0xff,
        ))
        end = address + len(command)
        code.extend((0x4c, end & 255, end >> 8))
        code.extend(command)
    code.extend((0xa9, 0xa7, 0x8d, 0xfe, 0x03))  # mark receipt in cassette scratch
    stop = base + len(code)
    code.extend((0x4c, stop & 255, stop >> 8))
    monitor.write_memory(0x03FE, b"\0")
    monitor.write_memory(base, code)
    set_pc(monitor, base)
    monitor.resume()
    monitor.wait_state(0x03FE, b"\xa7")
    return stop


def set_pc(monitor, address):
    registers = struct.pack("<BHBBH", 0, 1, 3, 3, address)
    monitor.request += 1
    monitor.connection.sendall(struct.pack("<BBIIB", 2, 2, len(registers), monitor.request, 0x32)
                               + registers)
    assert monitor.command(0x31, b"\0")[4:6] == address.to_bytes(2, "little")


def reject_stock(monitor, symbols, *, repair=False):
    enter(monitor, symbols)
    ready = symbols["record_stock_loaded"]
    disk_action(monitor, symbols, symbols["key_load_library"], b"ADRVIA.RPD", "DLL LOADED")
    run(monitor, "4030")
    published = tuple(monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi"))
    disk_action(monitor, symbols, 0x89, b"ADROWN.PAS", "SOURCE LOADED")
    length = int.from_bytes(monitor.memory(symbols["edit_length"], 2), "little")
    source = monitor.memory(symbols["source"], length + 1)
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $0C 0000", last_line=True)
    assert monitor.memory(ready) == b"\0"
    assert monitor.memory(symbols["source"], length + 1) == source
    assert tuple(monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")) == published
    release(monitor, symbols)
    run(monitor, "4030")
    if repair:
        stop = switch_stock(monitor, (b"S0:RPRSTA", b"R0:RPRSTA=GOOD"))
        # The test trampoline stops in its own loop before resuming the shell.
        assert monitor.command(0x31, b"\0")[4:6] == stop.to_bytes(2, "little")
        set_pc(monitor, symbols["shell_poll"])
        monitor.keyboard(b"\x85")
        monitor.wait_for("PUBLISHED")
        assert monitor.memory(ready) == b"\1"
        run(monitor, "1235")
        # Rename the good file away. The second build must use the REU copy.
        stop = switch_stock(monitor, (b"R0:GOOD=RPRSTA",))
        assert monitor.command(0x31, b"\0")[4:6] == stop.to_bytes(2, "little")
        set_pc(monitor, symbols["shell_poll"])
        build(monitor, symbols, b"ADRROW.PAS")
        run(monitor, "2345")
        print("Corrected stock retried in the same session and rebuilt after disk removal.", flush=True)


def save_projection(monitor, symbols):
    check_live_projection(monitor, symbols)
    # Read back the last save while the true-drive session is still open.
    disk_action(monitor, symbols, symbols["key_load_library"], b"ADRVAR.RPD", "DLL LOADED")
    assert "UNIT ADRVAR" in monitor.screen()


def reload_projection(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"ADRVAR.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    ready = symbols["record_stock_loaded"]
    assert monitor.memory(ready) == b"\0"
    run(monitor, "6002")
    release(monitor, symbols)
    run(monitor, "6004")
    assert monitor.memory(ready) == b"\0"
    print("Fresh mixed-language DLL load passed without source or compiler stock.", flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    stock_path = args.products / "probe.record"
    stock = stock_path.read_bytes()
    assert len(stock) == 256 * symbols["record_stock_pages"]
    tag = environ.get("RP_TEST_STANDARD", "pal")
    with probe_disk(args.products, None, None) as (folder, disk):
        fixtures = source_samples() | live_projection_sources()
        for name in fixtures:
            disk_command(disk, "-delete", name + ".pas,s")
        install_sources(folder, disk, fixtures)
        disk_command(disk, "-write", stock_path, STOCK)
        for workflow in (checks, save_projection):
            workflow.__name__ = f"record_stock_{workflow.__name__}_{tag}"
            run_monitor(disk, None, symbols, workflow, reu_kib=128)
        fileless_disk = folder / "fileless.d81"
        copyfile(disk, fileless_disk)
        for filename in ("adrvar.pas,s", "recsink.pas,s", "recasm.pas,s", STOCK):
            disk_command(fileless_disk, "-delete", filename)
        reload_projection.__name__ = f"record_stock_fileless_{tag}"
        run_monitor(fileless_disk, None, symbols, reload_projection, reu_kib=128)
        if args.output:
            copyfile(disk, args.output)
        macro_disk = folder / "macros.d81"
        copyfile(disk, macro_disk)
        assembly_macro_disk_save.__name__ = f"record_stock_native_macros_{tag}"
        run_monitor(macro_disk, None, symbols, assembly_macro_disk_save, reu_kib=128)
        disk_command(disk, "-delete", STOCK)
        disk_command(disk, "-write", stock_path, "good,s")
        variants = {
            "missing": None,
            "truncated": stock[:-1],
            "extra": stock + b"\0",
            "wrong": stock[:254] + bytes([stock[254] ^ 1]) + stock[255:],
            "reordered_pages": stock[256:512] + stock[:256] + stock[512:],
            "wrong_final_page": stock[:-1] + bytes([stock[-1] ^ 1]),
        }
        for name, candidate in variants.items():
            if candidate is not None:
                candidate_path = folder / name
                candidate_path.write_bytes(candidate)
                disk_command(disk, "-write", candidate_path, STOCK)

            def check(monitor, symbols):
                reject_stock(monitor, symbols, repair=(name == "wrong_final_page"))

            check.__name__ = f"record_stock_{name}_{tag}"
            run_monitor(disk, None, symbols, check, reu_kib=128)
            if candidate is not None and name != "wrong_final_page":
                disk_command(disk, "-delete", STOCK)
            print(f"{tag} {name}: compile refused and the previous DLL ran from REU.", flush=True)


if __name__ == "__main__":
    main()
