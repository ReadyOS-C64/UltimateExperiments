"""Exercise record-pointer DLLs through Ctrl-L, replacement and REU Run."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from struct import pack
from time import monotonic, sleep

from acceptance_vice import enter, release, run, run_export
from array_var_probe import install_sources, select_slot
from forwarding_probe import build_sample, load, save
from probe import (QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE, frame_companion,
                   nested_companion, probe_disk, resume_launcher, standalone_record_companion)
from qualified_probe import SOURCES as QUALIFIED_SOURCES, reject
from readyos_vice import disk_command, run_monitor, symbols_for, with_object_checksum
from record_stock_probe import set_pc
from schema_probe import BASE, name_bytes, packet


PART = packet(BASE[:1])
BOX = packet(BASE)
CHANGED = packet([BASE[0], ("recwire", "box", [("mark", 0), ("left", 2), ("right", 2)])])
PROVIDER = bytes.fromhex("ba bc 04 01 bd 03 01 aa 98 60")
NUMBER = bytes.fromhex("a9 27 a2 00 60")
CALLER = bytes.fromhex("a9 13 48 a9 21 48 20 00 00 a8 68 68 98 60")
MIXED = CALLER[:-1] + bytes.fromhex("48 8a 48 20 00 00 a8 68 aa 68 98 60")
SOURCE = """unit TypUser;
interface function Value: word;
implementation
type Mirror = RecApi.Piece;
var sample: Mirror = (1,$4321);
function Value: word;
begin Exit(sample.data) end;
end.
"""


def object_image(symbols, name, executable, roots, *, scalar_at=None, call=False, mixed=False, fault=None):
    terminal = b"\x60\0\0"
    table_at = len(executable) + len(terminal)
    table = pack("<H", 0xC00C)
    scalar = b"" if scalar_at is None else pack("<H", 0x2000)
    directory_at = table_at + 6 + len(scalar) + 1
    visible = 0 if call else 1
    directory = bytes([visible, len(roots) - visible])
    if visible:
        directory += name_bytes("piece") + pack("<H", 12)
    offsets = []
    for shape in roots:
        offsets.append(directory_at + len(directory))
        directory += pack("<H", len(shape)) + shape
    left, right = offsets[:2]
    footer = 3 + len(scalar) // 2
    if fault == "interior":
        left += 1
    elif fault == "order":
        left, right = right, left
    elif fault == "count":
        footer = 2
    table += pack("<HH", left, right) + scalar + bytes([footer])
    code = executable + terminal + table + directory + pack("<H", len(directory))
    meta = bytearray(256)
    extended = len(code) > 256
    imports = int(call) + int(mixed)
    meta[:6] = b"RP" + bytes([symbols["object_record_signature"] + extended, len(code) & 255, imports, imports])
    meta[6:14] = name_bytes(name)
    meta[14] = 1
    meta[16:24] = name_bytes("value" if call else "pick")
    meta[24] = 2 if call else 4
    if scalar_at is not None:
        meta[14] += 1
        meta[26:36] = name_bytes("number") + bytes([16, scalar_at])
    if call:
        keys = b"\x01" + name_bytes("recapi") + b"\0" + name_bytes("pick") + b"\x04"
        relocations = b"\x07\x01"
        if mixed:
            keys += b"\0" + name_bytes("number") + b"\x02"
            relocations += b"\x11\x02"
        meta[56:56 + len(keys) + len(relocations)] = keys + relocations
    payload = code[:256].ljust(256, b"\0") + meta
    if extended:
        payload += code[256:].ljust(256, b"\0")
    return with_object_checksum(payload)


def fixtures(symbols):
    updated = PROVIDER[:-1] + b"\x18\x69\x01\x60"
    updated_scalar = len(updated)
    updated += NUMBER
    updated += b"\xea" * (0xFF - 3 - len(updated))  # split the new descriptor across pages
    return {
        "recapi": object_image(symbols, "recapi", PROVIDER + NUMBER, (PART, BOX), scalar_at=len(PROVIDER)),
        "apinew": object_image(symbols, "recapi", updated, (PART, BOX), scalar_at=updated_scalar),
        "apibad": object_image(symbols, "recapi", PROVIDER + NUMBER, (PART, CHANGED), scalar_at=len(PROVIDER)),
        "recuse": object_image(symbols, "recuse", CALLER, (PART, BOX), call=True),
        "badshape": object_image(symbols, "recuse", CALLER, (BOX, PART), call=True),
        "badret": object_image(symbols, "recuse", CALLER, (PART, CHANGED), call=True),
        "interior": object_image(symbols, "recuse", CALLER, (PART, BOX), call=True, fault="interior"),
        "badorder": object_image(symbols, "recuse", CALLER, (PART, BOX), call=True, fault="order"),
        "badcount": object_image(symbols, "recuse", CALLER, (PART, BOX), call=True, fault="count"),
        "unused": object_image(symbols, "recuse", CALLER, (PART, BOX, CHANGED), call=True),
        "mixed": object_image(symbols, "mixed", MIXED, (PART, BOX), call=True, mixed=True),
    }


def live_workflow(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"RECAPI")
    release(monitor, symbols)
    load(monitor, symbols, b"RECUSE")
    caller = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "2113")
    print("Ctrl-L bound the record argument and result to a parked provider.", flush=True)
    live_fields = ("module_slots", "module_sum", "module_sum_hi", "current_slot")
    previous = {name: monitor.memory(symbols[name], 8 if "sum" in name else 1)
                for name in live_fields}
    for name, error in ((b"INTERIOR", "06"), (b"BADORDER", "06"), (b"BADCOUNT", "06"),
                        (b"UNUSED", "06"), (b"BADRET", "04"), (b"BADSHAPE", "04"), (b"APIBAD", "04")):
        load(monitor, symbols, name, f"ERROR ${error}")
        for field, data in previous.items():
            assert monitor.memory(symbols[field], len(data)) == data, (name, field)
        if error == "04":
            expected = b"RECAPI.PICK\0"
            assert monitor.memory(symbols["link_error_name"], len(expected)) == expected
        run(monitor, "2113")
        print(f"{name.decode()} was rejected and the original caller ran.", flush=True)
    load(monitor, symbols, b"APINEW")
    select_slot(monitor, symbols, caller)
    run(monitor, "2114")
    release(monitor, symbols)
    run(monitor, "2114")
    save(monitor, symbols, b"ROUND")
    print("Compatible replacement moved its schema offsets and the old caller used the new body.", flush=True)
    build_sample(monitor, symbols, b"TYPUSER.PAS")
    run(monitor, "4321")
    print("Native Pascal built against the named type in the signed provider.", flush=True)
    reject(monitor, symbols, "typerr")
    run(monitor, "4321")
    load(monitor, symbols, b"MIXED")
    run(monitor, "2127")
    print("A signed caller also bound an ordinary legacy import to a typed export.", flush=True)
    build_sample(monitor, symbols, b"QRNATIVE.PAS")
    run(monitor, "2A")
    select_slot(monitor, symbols, caller)
    release(monitor, symbols)
    run(monitor, "2114")
    print("The signed caller restored and ran after a native Assembly build.", flush=True)
    if "readyos_token" in symbols:
        resume_launcher(monitor)
        release(monitor, symbols)
        run(monitor, "2114")
        print("The signed caller restored after a ReadyOS launcher round trip.", flush=True)


def cold_workflow(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"BADRET", "ERROR $04")
    assert monitor.memory(symbols["module_count"]) == b"\0"
    load(monitor, symbols, b"RECUSE")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "2113")
    release(monitor, symbols)
    run(monitor, "2113")
    print("Cold dependency loading rolled back a shape mismatch, then loaded the valid graph.", flush=True)


def write_reu_byte(monitor, symbols, page, offset, value):
    # Use the real DMA entry so the emulator writes to expansion RAM.
    trampoline = 0x0340
    block = bytearray()
    payload = trampoline + 0x40
    complete = payload + 1
    for address, byte in (
        (symbols["dma_c64"], payload & 255),
        (symbols["dma_c64"] + 1, payload >> 8),
        (symbols["dma_reu"], offset),
        (symbols["dma_reu"] + 1, page),
        (symbols["dma_len"], 1),
        (symbols["dma_len"] + 1, 0),
    ):
        block.extend(pack("<BBBH", 0xA9, byte, 0x8D, address))
    block.extend(pack("<BHBH", 0xAD, symbols["host_reu_bank"], 0x8D, symbols["dma_reu"] + 2))
    block.extend(pack("<BBBH", 0xA9, 0x90, 0x20, symbols["dma"]))
    block.extend(pack("<BBBHBH", 0xA9, 1, 0x8D, complete, 0x4C, symbols["shell_poll"]))
    assert len(block) <= payload - trampoline
    saved = monitor.memory(trampoline, complete - trampoline + 1)
    monitor.write_memory(trampoline, block.ljust(payload - trampoline, b"\0") + bytes([value, 0]))
    set_pc(monitor, trampoline)
    monitor.resume()
    monitor.wait_state(complete, b"\1")
    monitor.write_memory(trampoline, saved)


def poisoned_workflow(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"RECAPI")
    slot = monitor.memory(symbols["current_slot"])[0]
    start = monitor.memory(symbols["host_reu_page"])[0]
    page = start + symbols["cache_first_page"] + 2 * slot + 1
    provider = fixtures(symbols)["recapi"]
    offset = provider[:256].index(PART) + 20
    write_reu_byte(monitor, symbols, page, offset, provider[offset] ^ 1)
    load(monitor, symbols, b"RECUSE", "ERROR $04")
    assert monitor.memory(symbols["module_count"]) == b"\1"
    release(monitor, symbols)
    run_export(monitor, symbols, b"NUMBER\r", "ERROR $06 0000")
    assert monitor.memory(symbols["last_error"]) == b"\6"
    write_reu_byte(monitor, symbols, page, offset, provider[offset])
    load(monitor, symbols, b"RECUSE")
    run(monitor, "2113")
    print("A poisoned provider failed exact binding and cache restore. Restoring its canonical byte allowed Run.", flush=True)


def rejected_stock(monitor, symbols):
    hosted = "readyos_token" in symbols
    program = b"PREBOOT" if hosted else b"RPSTAND"
    monitor.wait_for("READY.")
    monitor.keyboard(b'LOAD"' + program + b'",8\r')
    monitor.wait_for("LOADING")
    monitor.wait_for("READY.")
    if hosted:
        stop = symbols["boot_file_rejected"]
        try:
            monitor.command(0x12, pack("<HHBBBBB", stop, stop, 1, 1, 4, 1, 0))
        except RuntimeError as error:
            if "(0x11, 0)" not in str(error):
                raise
    monitor.keyboard(b"RUN\r")
    if hosted:
        # The launcher redraws its menu immediately after the rejected entry.
        deadline = monotonic() + 25
        while monitor.command(0x31, b"\0")[4:6] != pack("<H", stop):
            assert monotonic() < deadline, monitor.screen()
            monitor.resume()
            sleep(0.08)
        assert "RPTOOLS FILE ERROR" in monitor.screen()
        assert monitor.memory(symbols["last_error"]) == bytes([symbols["err_source_io"]])
        monitor.resume()
        monitor.wait_for("READY OS")
    else:
        monitor.wait_for("BAD RPSLINK")
        monitor.wait_for("READY.", last_line=True)
        assert monitor.memory(symbols["standalone_seeded"]) == b"\x81"


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--stock-errors", action="store_true")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    hosted = "readyos_token" in symbols
    standard = environ.get("RP_TEST_STANDARD", "pal")
    tag = f"{'readyos' if hosted else 'standalone'}_{standard}_{args.reu}"
    live_workflow.__name__ += "_" + tag
    cold_workflow.__name__ += "_" + tag
    poisoned_workflow.__name__ += "_" + tag
    companion = frame_companion(symbols) if hosted else standalone_record_companion(symbols)
    compiler_stock = [companion]
    if hosted:
        compiler_stock.extend([nested_companion(symbols), SCHEMA_COMPILER_FILE, QUALIFIED_COMPILER_FILE])
    images = fixtures(symbols)
    with probe_disk(args.products, hosted, companion) as (folder, disk):
        if not hosted:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        for name, data in images.items():
            path = folder / f"{name}.rpd"
            path.write_bytes(data)
            disk_command(disk, "-write", path, path.name + ",s")
        install_sources(folder, disk, {
            "typuser": SOURCE,
            "typerr": SOURCE.replace("RecApi.Piece", "RecApi.Missing"),
            "qrnative": QUALIFIED_SOURCES["qrnative"],
        })
        run_monitor(disk, None, symbols, live_workflow, reu_kib=args.reu)
        roundtrip = folder / "round.rpd"
        disk_command(disk, "-read", "round.rpd,s", roundtrip)
        assert roundtrip.read_bytes() == images["recuse"]
        if args.output:
            copyfile(disk, args.output)
        for name in (*compiler_stock, "typuser.pas,s", "typerr.pas,s", "qrnative.pas,s"):
            disk_command(disk, "-delete", name)
        run_monitor(disk, None, symbols, cold_workflow, reu_kib=args.reu)
        run_monitor(disk, None, symbols, poisoned_workflow, reu_kib=args.reu)
        if args.stock_errors:
            stock_file = "rptools,s" if hosted else "rpslink,s"
            disk_command(disk, "-delete", stock_file)
            rejected_stock.__name__ = "missing_signature_stock_" + tag
            run_monitor(disk, None, symbols, rejected_stock, reu_kib=args.reu)
            suffix = "seed" if hosted else "link"
            damaged = bytearray((args.products / f"probe.{suffix}").read_bytes())
            damaged[64] ^= 1
            path = folder / "bad-stock"
            path.write_bytes(damaged)
            disk_command(disk, "-write", path, stock_file)
            rejected_stock.__name__ = "damaged_signature_stock_" + tag
            run_monitor(disk, None, symbols, rejected_stock, reu_kib=args.reu)
            print("Missing and damaged runtime stock were rejected at boot.", flush=True)


if __name__ == "__main__":
    main()
