"""Assemble nominal record-pointer exports on standalone and call them from Pascal."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from struct import unpack_from

from acceptance_vice import enter, release, run
from array_var_probe import install_sources, select_slot
from export_probe import directory
from forwarding_probe import build_sample, load, save
from probe import (
    QUALIFIED_COMPILER_FILE,
    SCHEMA_COMPILER_FILE,
    frame_companion,
    nested_companion,
    probe_disk,
    standalone_record_companion,
)
from qualified_probe import reject
from readyos_vice import disk_command, run_monitor, symbols_for, with_object_checksum
from schema_probe import packet


PROVIDER = """assembly unit RecAsm;
interface
type Part = record tag: byte; data: word end;
     PartPtr = ^Part;
function Relay(p: PartPtr): PartPtr;
implementation
function Relay(p: PartPtr): PartPtr;
    .mcall ReadPair
    .return
    .macro ReadPair
        tsx
        ldy $0103,x
        lda $0104,x
        pha
        tya
        tax
        pla
    .endmacro
.endroutine
end.
"""
CALLER = """unit AsmRead;
interface function Value: word;
implementation
type Part = RecAsm.Part;
var pad: array[0..254] of byte;
    item: Part = (1,$4321);
function Value: word;
begin pad[0] := 1; Exit(RecAsm.Relay(@item)^.data) end;
end.
"""
WIDE = PROVIDER.replace("    .mcall ReadPair", "    .repeat 245\n        nop\n    .endrep\n    .mcall ReadPair")
MISMATCH = PROVIDER.replace(
    "implementation\nfunction Relay(p: PartPtr): PartPtr;",
    "implementation\ntype Twin = record tag: byte; data: word end;\n"
    "     TwinPtr = ^Twin;\nfunction Relay(p: TwinPtr): PartPtr;",
)
NIL = PROVIDER.replace("    .mcall ReadPair\n", "    lda #0\n    tax\n")
BROKEN_MACRO = PROVIDER.replace("        tsx", "        bogus")


def build_assembly_and_pascal(monitor, symbols):
    enter(monitor, symbols)
    build_sample(monitor, symbols, b"ASMLONG.PAS")
    asm_slot = monitor.memory(symbols["current_slot"])[0]
    save(monitor, symbols, b"RECASM")
    assert monitor.memory(symbols["edit_length"], 2) == symbols["source_limit"].to_bytes(2, "little")
    build_sample(monitor, symbols, b"ASMREAD.PAS")
    caller_slot = monitor.memory(symbols["current_slot"])[0]
    save(monitor, symbols, b"ASMREAD")
    run(monitor, "4321")
    release(monitor, symbols)
    run(monitor, "4321")
    print("A maximum-length Assembly source published a signature used by a native Pascal caller.",
          flush=True)

    reject(monitor, symbols, "asmbroke")
    run(monitor, "4321")
    build_sample(monitor, symbols, b"ASMWIDE.PAS")
    assert monitor.memory(symbols["current_slot"]) == bytes([asm_slot])
    save(monitor, symbols, b"RECWIDE")
    select_slot(monitor, symbols, caller_slot)
    run(monitor, "4321")
    reject(monitor, symbols, "asmbad")
    run(monitor, "4321")
    build_sample(monitor, symbols, b"ASMNIL.PAS")
    select_slot(monitor, symbols, caller_slot)
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $17 0000", last_line=True)
    print("A two-page Assembly replacement kept the caller's gate. A different nominal header was rejected.",
          flush=True)

    build_sample(monitor, symbols, b"ABIMATH.PAS")
    build_sample(monitor, symbols, b"ASMMAC.PAS")
    run(monitor, "002A")
    print("An ordinary Assembly macro still called a qualified Pascal routine.", flush=True)


def reload_assembly_and_pascal(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"ASMREAD")
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    run(monitor, "4321")
    release(monitor, symbols)
    run(monitor, "4321")
    print("A fresh session ran the Pascal caller and Assembly provider without compiler stock.", flush=True)


def readyos_record_cross_build(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"RECASM")
    build_sample(monitor, symbols, b"ASMREAD.PAS")
    caller_slot = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "4321")
    load(monitor, symbols, b"RECWIDE")
    select_slot(monitor, symbols, caller_slot)
    release(monitor, symbols)
    run(monitor, "4321")
    print("ReadyOS compiled Pascal against the standalone Assembly export and rebound its two-page replacement.",
          flush=True)


def verify_readyos_consumer(products, standalone_disk, reu):
    symbols = symbols_for(products / "probe.prg")
    companion = frame_companion(symbols)
    with probe_disk(products, True, companion) as (folder, disk):
        for name in ("recasm.rpd", "recwide.rpd", "asmread.rpd", "asmread.pas"):
            path = folder / name
            disk_command(standalone_disk, "-read", name + ",s", path)
            disk_command(disk, "-write", path, name + ",s")
        run_monitor(disk, None, symbols, readyos_record_cross_build, reu_kib=reu)
        for name in (companion, nested_companion(symbols), QUALIFIED_COMPILER_FILE,
                     SCHEMA_COMPILER_FILE, "asmread.pas,s"):
            disk_command(disk, "-delete", name)
        run_monitor(disk, None, symbols, reload_assembly_and_pascal, reu_kib=reu)


def check_provider(payload, symbols, *, wide):
    assert with_object_checksum(payload[:-2]) == payload
    version, start, _, annex, rows = directory(payload, symbols)
    assert version == symbols["object_record_signature"] + wide
    assert len(rows) == 1 and rows[0][0] == b"part"
    offset = rows[0][1]
    root = start + offset
    code = payload[:256] + payload[512:-2]
    assert code[start - 1] == 3
    assert unpack_from("<3H", code, start - 7) == (0xC00C, root, root)
    assert annex[offset + 2:] == packet([("recasm", "part", [("tag", 0), ("data", 1)])])
    print(f"Assembly version {version} records the same exact root for its argument and result.",
          flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--readyos-products", type=Path,
                     help="Also test the saved DLLs with a ReadyOS --implicit-record-calls build")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    if "record_assembly_signatures" not in symbols:
        cli.error("Use a --standalone-assembly-records build")
    tag = f"{environ.get('RP_TEST_STANDARD', 'pal')}_{args.reu}"
    for workflow in (build_assembly_and_pascal, reload_assembly_and_pascal, readyos_record_cross_build):
        workflow.__name__ += "_" + tag
    companion = standalone_record_companion(symbols)
    reserve = symbols["source_limit"] - len(PROVIDER)
    long_source = PROVIDER.replace("implementation\n", "implementation\n{" + " " * (reserve - 3) + "}\n")
    assert len(long_source) == symbols["source_limit"]
    sources = {"recasm": PROVIDER, "asmread": CALLER, "asmlong": long_source, "asmwide": WIDE,
               "asmbad": MISMATCH, "asmnil": NIL, "asmbroke": BROKEN_MACRO}
    with probe_disk(args.products, False, companion) as (folder, disk):
        install_sources(folder, disk, sources)
        disk_command(disk, "-write", args.products / "probe.record", companion)
        run_monitor(disk, None, symbols, build_assembly_and_pascal, reu_kib=args.reu)
        for stem, wide in (("recasm", False), ("recwide", True)):
            name = stem + ".rpd"
            path = folder / name
            disk_command(disk, "-read", name + ",s", path)
            check_provider(path.read_bytes(), symbols, wide=wide)
        if args.output:
            copyfile(disk, args.output)
        if args.readyos_products:
            verify_readyos_consumer(args.readyos_products, disk, args.reu)
        for name in (companion, *(stem + ".pas,s" for stem in sources)):
            disk_command(disk, "-delete", name)
        run_monitor(disk, None, symbols, reload_assembly_and_pascal, reu_kib=args.reu)


if __name__ == "__main__":
    main()
