"""Check checked Assembly access to a borrowed nominal field across an arena page."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path

from acceptance_vice import enter, release, run
from array_var_probe import install_sources, select_slot
from assembly_record_calls_probe import ROOT, remove_compiler_stock
from assembly_record_frame_probe import reject_source
from forwarding_probe import load, save
from graph_stock_probe import graph_stock_file, install_stock
from probe import frame_companion, probe_disk, standalone_record_companion
from qualified_probe import build_sample
from readyos_vice import disk_command, run_monitor, symbols_for


OWNER = ROOT.replace("RecRoot", "FieldOwn").replace(
    "implementation\n", "function Refer(var target: word): word;\nimplementation\n",
).replace("end.\n", "function Refer(var target: word): word;\nbegin Exit(target) end;\nend.\n")

PROJECT = """assembly unit FieldAsm;
interface
type Part = FieldOwn.Part;
     Ptr = ^Part;
function Peek(p: Ptr): word;
implementation
function Peek(p: Ptr): word;
    .loadref p^.data
    .return
.endroutine
end.
"""

ORIGINAL = PROJECT.replace("    .loadref p^.data", "    lda #$34\n    ldx #$12")

CALLER = """unit FieldUse;
interface function Value: word;
implementation
type Part = FieldOwn.Part;
var pad: array[0..254] of byte;
    item: Part = (1,$4321);
function Value: word;
begin pad[0] := 9; Exit(FieldAsm.Peek(@item)) end;
end.
"""

OTHER = CALLER.replace("FieldUse", "FieldAlt").replace("$4321", "$7789")
NIL = """unit FieldNil;
interface function Value: word;
implementation
function Value: word;
begin Exit(FieldAsm.Peek(nil)) end;
end.
"""
WORD_WRITE = PROJECT.replace(
    "    .loadref p^.data",
    "    lda #$78\n    ldx #$56\n    .storeref p^.data\n    .loadref p^.data",
)
BYTE_WRITE = PROJECT.replace(
    "    .loadref p^.data",
    "    lda #$a5\n    .storeref p^.tag\n    .loadref p^.tag\n    ldx #0",
)
FORWARD = PROJECT.replace("    .loadref p^.data", "    .call FieldOwn.Refer, p^.data")
PREPARED = FORWARD.replace("    .call FieldOwn.Refer, p^.data",
                           "    .prepref p^.data\n    .callprep FieldOwn.Refer")
LOCAL_FORWARD = PROJECT.replace(
    "implementation\n",
    "implementation\nfunction Refer(var target: word): word;\n"
    "    .loadref target\n    .return\n.endroutine\n",
).replace("    .loadref p^.data", "    .call Refer, p^.data")
PENDING = PROJECT.replace(
    "implementation\n",
    "implementation\nfunction Check(q: Ptr): word;\n"
    "    .loadref q^.data\n    .return\n.endroutine\n",
).replace(
    "    .loadref p^.data", "    .call Check, nil\n    lda #$fe\n    ldx #$ca\n    .storeref p^.data",
)
UNKNOWN = PROJECT.replace("p^.data", "p^.unknown")
WHOLE = PROJECT.replace("p^.data", "p^")
NESTED_OWNER = OWNER.replace(
    "type Part = record tag: byte; data: word end;",
    "type Child = record tag: byte; data: word end;\n"
    "     Part = record mark: byte; inside: Child end;",
)
NESTED_CALLER = CALLER.replace("0..254", "0..253").replace("(1,$4321)", "(1,(2,$5924))")
NESTED_READ = PROJECT.replace("p^.data", "p^.inside.data")
NESTED_WRITE = WORD_WRITE.replace("p^.data", "p^.inside.data").replace("#$78", "#$cd").replace("#$56", "#$ab")
BASE_SOURCES = {"fieldown": OWNER, "fieldasm": ORIGINAL, "fielduse": CALLER, "project": PROJECT}
FIELD_SOURCES = BASE_SOURCES | {
    "fieldalt": OTHER, "fieldnil": NIL, "wordset": WORD_WRITE, "byteset": BYTE_WRITE,
    "forward": FORWARD, "prepared": PREPARED, "localvar": LOCAL_FORWARD, "pending": PENDING,
    "unknown": UNKNOWN, "whole": WHOLE,
}


def run_from_reu(monitor, symbols, unit, expected):
    select_slot(monitor, symbols, unit)
    release(monitor, symbols)
    run(monitor, expected)


def reject_runtime_pointer(monitor, symbols):
    monitor.keyboard(b"\x86")
    status = symbols["err_pointer_range"]
    monitor.wait_state(symbols["last_error"], bytes([status]))
    monitor.wait_for(f"ERROR ${status:02X}")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--baseline", action="store_true", help="check the missing field projection diagnostic")
    cli.add_argument("--output", type=Path, help="save the interactive D81 with source and DLL examples")
    args = cli.parse_args()
    if args.baseline and args.output:
        cli.error("--output requires the field projection build")
    symbols = symbols_for(args.products / "probe.prg")
    readyos = "readyos_token" in symbols
    companion = frame_companion(symbols) if readyos else standalone_record_companion(symbols)

    def borrowed_field(monitor, layout):
        enter(monitor, layout)
        for filename in (b"FIELDOWN.PAS", b"FIELDASM.PAS", b"FIELDUSE.PAS"):
            build_sample(monitor, layout, filename)
        run(monitor, "1234")
        if args.baseline:
            reject_source(monitor, layout, "project", PROJECT, ".loadref p^.data")
            run(monitor, "1234")
            return
        build_sample(monitor, layout, b"PROJECT.PAS")
        run_from_reu(monitor, layout, 2, "4321")
        print("The unchanged Pascal caller read the borrowed word after REU restore", flush=True)
        build_sample(monitor, layout, b"FIELDALT.PAS")
        run_from_reu(monitor, layout, 3, "7789")
        build_sample(monitor, layout, b"WORDSET.PAS")
        run_from_reu(monitor, layout, 2, "5678")
        build_sample(monitor, layout, b"BYTESET.PAS")
        run_from_reu(monitor, layout, 2, "00A5")
        build_sample(monitor, layout, b"FIELDNIL.PAS")
        reject_runtime_pointer(monitor, layout)
        build_sample(monitor, layout, b"PENDING.PAS")
        select_slot(monitor, layout, 2)
        reject_runtime_pointer(monitor, layout)
        build_sample(monitor, layout, b"PROJECT.PAS")
        run_from_reu(monitor, layout, 2, "5678")
        run_from_reu(monitor, layout, 3, "7789")
        print("Word and byte writes reached the original owner and left its neighbor intact", flush=True)
        print("Nil and an earlier pointer error suppressed writes", flush=True)
        build_sample(monitor, layout, b"LOCALVAR.PAS")
        run_from_reu(monitor, layout, 2, "5678")
        print("A private var declaration and projected call worked after repeated graph checkouts", flush=True)
        for filename in (b"FORWARD.PAS", b"PREPARED.PAS"):
            build_sample(monitor, layout, filename)
            run_from_reu(monitor, layout, 2, "5678")
        print("Direct and prepared var calls forwarded the projected word", flush=True)
        reject_source(monitor, layout, "unknown", UNKNOWN, ".loadref p^.unknown")
        reject_source(monitor, layout, "whole", WHOLE, ".loadref p^")
        run_from_reu(monitor, layout, 2, "5678")
        for slot, name in enumerate((b"FIELDOWN", b"FIELDASM", b"FIELDUSE")):
            select_slot(monitor, layout, slot)
            save(monitor, layout, name)

    def cold_field(monitor, layout):
        enter(monitor, layout)
        load(monitor, layout, b"FIELDUSE")
        assert monitor.memory(layout["module_count"]) == b"\x03"
        release(monitor, layout)
        run(monitor, "4321")
        print("The projected var call ran after source-free DLL reload", flush=True)

    def nested_field(monitor, layout):
        enter(monitor, layout)
        for filename in (b"FIELDOWN.PAS", b"FIELDASM.PAS", b"FIELDUSE.PAS"):
            build_sample(monitor, layout, filename)
        run_from_reu(monitor, layout, 2, "5924")
        build_sample(monitor, layout, b"NESTSET.PAS")
        run_from_reu(monitor, layout, 2, "ABCD")
        print("Nested field offsets composed across the arena page for reads and writes", flush=True)
        limit = 256 * monitor.memory(layout["source_limit_page"])[0] + 255
        if len(nested_wide) <= limit:
            build_sample(monitor, layout, b"NESTWIDE.PAS")
            run_from_reu(monitor, layout, 2, "ABCD")
            print(f"The field selector at source offset ${wide_field_offset:04X} survived the worker overlay",
                  flush=True)

    def install_fixture_disk(folder, disk, fixtures):
        if readyos:
            disk_command(disk, "-write", args.products / "native-qualifier.bin", "rpsign,s")
        else:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        install_stock(folder, disk, (args.products / "graph-stock.bin").read_bytes(), symbols)
        install_sources(folder, disk, fixtures)

    standard = environ.get("RP_TEST_STANDARD", "pal")
    borrowed_field.__name__ = f"borrowed_field_{standard}_{args.reu}"
    cold_field.__name__ = f"cold_field_{standard}_{args.reu}"
    nested_field.__name__ = f"nested_assembly_field_{standard}_{args.reu}"
    fixtures = BASE_SOURCES if args.baseline else FIELD_SOURCES
    with probe_disk(args.products, readyos, companion) as (folder, disk):
        install_fixture_disk(folder, disk, fixtures)
        run_monitor(disk, None, symbols, borrowed_field, reu_kib=args.reu)
        if not args.baseline:
            if args.output:
                packaged_disk = disk.read_bytes()
            remove_compiler_stock(disk, symbols)
            disk_command(disk, "-delete", graph_stock_file(symbols))
            disk_command(disk, "-delete", "scan.mac,s")
            if readyos:
                disk_command(disk, "-delete", "rpsign,s")
            for name in fixtures:
                disk_command(disk, "-delete", f"{name}.pas,s")
            run_monitor(disk, None, symbols, cold_field, reu_kib=args.reu)
    if not args.baseline:
        target = symbols["asm_field_worker_ram"] - symbols["source"]
        padding = "    ; source stored in REU while emitting\n"
        selector = "    .loadref p^.inside.data"
        repeats = (target - NESTED_READ.index(selector)) // len(padding) + 1
        nested_wide = NESTED_READ.replace(selector, padding * repeats + selector)
        wide_field_offset = nested_wide.index(selector)
        assert target <= wide_field_offset < target + 256
        assert len(nested_wide) <= symbols["source_limit"]
        with probe_disk(args.products, readyos, companion) as (folder, disk):
            install_fixture_disk(folder, disk, {"fieldown": NESTED_OWNER, "fieldasm": NESTED_READ,
                                               "fielduse": NESTED_CALLER, "nestset": NESTED_WRITE,
                                               "nestwide": nested_wide})
            run_monitor(disk, None, symbols, nested_field, reu_kib=args.reu)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(packaged_disk)


if __name__ == "__main__":
    main()
