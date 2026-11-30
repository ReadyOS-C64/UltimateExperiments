"""Exercise nominal Assembly calls, prepared calls, and saved dependencies."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from struct import pack
from time import monotonic, sleep

from acceptance_vice import enter, release, run_export
from array_var_probe import install_sources, select_slot
from assembly_record_frame_probe import reject_source
from export_probe import directory
from forwarding_probe import build_sample, load, save
from packed_array_vice import resume_launcher
from probe import (NATIVE_RECOVERY_FILE, QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE, frame_companion,
                   nested_companion, probe_disk, standalone_record_companion)
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for, with_object_checksum
from schema_probe import packet
from signature_link_probe import write_reu_byte


ROOT = """unit RecRoot;
interface
type Part = record tag: byte; data: word end;
     Ptr = ^Part;
function Bounce(p: Ptr): Ptr;
implementation
function Bounce(p: Ptr): Ptr;
begin Exit(p) end;
end.
"""
ASSEMBLY = """assembly unit RecChain;
interface
type Part = RecRoot.Part;
     Ptr = ^Part;
function Direct(p: Ptr): Ptr;
function Queued(p: Ptr): Ptr;
implementation
function Bounce(p: Ptr): Ptr; external RecRoot.Bounce;
function Inner(a: Ptr; middle: word; p: Ptr): Ptr;
    .local marker: word = $68fa
    .loadarg p
    .return
.endroutine
function Direct(p: Ptr): Ptr;
    .call Inner, nil, #$ab00, p
    .return
.endroutine
function Queued(p: Ptr): Ptr;
    .prepref p
    .callprep Bounce
    .return
.endroutine
end.
"""
CALLER = """unit ChainUse;
interface
function First: word;
function Second: word;
implementation
type Part = RecRoot.Part;
var pad: array[0..254] of byte;
    item: Part = (1,$32a5);
function First: word;
begin pad[0] := 6; Exit(RecChain.Direct(@item)^.data) end;
function Second: word;
begin Exit(RecChain.Queued(@item)^.data) end;
end.
"""

TWIN = "type Twin = record tag: byte; data: word end;\n     TwinPtr = ^Twin;\n"
WRONG_DIRECT = ASSEMBLY.replace("implementation\n", "implementation\n" + TWIN).replace(
    "middle: word; p: Ptr", "middle: word; p: TwinPtr"
)
WRONG_PREPARED = ASSEMBLY.replace("implementation\n", "implementation\n" + TWIN).replace(
    "function Direct(p: Ptr): Ptr;\n    .call",
    "function Retag(p: TwinPtr): Ptr;\n    lda #0\n    tax\n    .return\n.endroutine\n"
    "function Direct(p: Ptr): Ptr;\n    .call",
).replace(".callprep Bounce", ".callprep Retag")
SCALAR_PREPARED = ASSEMBLY.replace(".prepref p", ".loadarg p\n    .prepare")
NIL_PREPARED = ASSEMBLY.replace(".prepref p", ".prepref nil")
MOVED = ROOT.replace("begin Exit(p) end;", "begin p^.data := p^.data + 1; Exit(p) end;")
PUBLISH_RELAY = ASSEMBLY.replace("    .call Inner, nil, #$ab00, p", "    .loadarg p").replace(
    "    .prepref p\n    .callprep Bounce", "    .loadarg p"
)
SOURCES = {
    "recroot": ROOT,
    "recchain": ASSEMBLY,
    "chainuse": CALLER,
    "chainbad": WRONG_DIRECT,
    "chainqbad": WRONG_PREPARED,
    "chainsbad": SCALAR_PREPARED,
    "chainnil": NIL_PREPARED,
    "rootmove": MOVED,
}

FULL_HEAP_SOURCES = {
    "threerec": """assembly unit ThreeRec;
interface
type Left = record tag: byte end;
     Right = record data: word end;
     LPtr = ^Left;
     RPtr = ^Right;
function Direct(p: RPtr): RPtr;
function Queued(p: RPtr): RPtr;
implementation
function Inner(a: LPtr; b: LPtr; c: RPtr): RPtr;
    .loadarg c
    .return
.endroutine
function Direct(p: RPtr): RPtr;
    .call Inner, nil, nil, p
    .return
.endroutine
function Queued(p: RPtr): RPtr;
    .prepref nil
    .prepref nil
    .prepref p
    .callprep Inner
    .return
.endroutine
end.
""",
    "thirduse": """unit ThirdUse;
interface
function First: word;
function Second: word;
implementation
var item: ThreeRec.Right = ($72a3);
function First: word;
begin Exit(ThreeRec.Direct(@item)^.data) end;
function Second: word;
begin Exit(ThreeRec.Queued(@item)^.data) end;
end.
""",
    "heapwide": """unit HeapWide;
interface
function Reserve: word;
function Fetch: word;
implementation
var handle: word;
function Reserve: word;
begin
    handle := Heap.Alloc(2048);
    if Heap.Write(handle, 2046, $a77d) = 0 then Exit(0);
    Exit(handle)
end;
function Fetch: word;
begin Exit(Heap.Read(handle, 2046)) end;
end.
""",
    "asmseal": """assembly unit AsmSeal;
interface
function Value: word;
implementation
var Cells: array[2] of word = ($3519, $9f55);
function Identity(n: word): word;
    .loadarg n
    .return
.endroutine
function Value: word;
    .loadref @Cells[#0]
    .prepare
    .callprep Identity
    .return
.endroutine
end.
""",
}


def run_both(monitor, symbols, expected):
    for routine in (b"FIRST\r", b"SECOND\r"):
        run_export(monitor, symbols, routine, f"RESULT ${expected}")


def build_chain(monitor, symbols):
    enter(monitor, symbols)
    for stem in (b"RECROOT", b"RECCHAIN", b"CHAINUSE"):
        build_sample(monitor, symbols, stem + b".PAS")
        save(monitor, symbols, stem)
    caller = monitor.memory(symbols["current_slot"])[0]
    run_both(monitor, symbols, "32A5")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
        build_sample(monitor, symbols, b"RECCHAIN.PAS")
        select_slot(monitor, symbols, caller)
    release(monitor, symbols)
    run_both(monitor, symbols, "32A5")
    return caller


def exercise(monitor, symbols):
    caller = build_chain(monitor, symbols)
    print("A local direct call and a prepared Pascal extern returned the same cross-page record.", flush=True)

    for name, invalid_text in (
        ("chainbad", ".call Inner, nil, #$ab00, p"),
        ("chainqbad", ".callprep Retag"),
        ("chainsbad", ".callprep Bounce"),
    ):
        reject_source(monitor, symbols, name, SOURCES[name], invalid_text)
    run_both(monitor, symbols, "32A5")

    build_sample(monitor, symbols, b"CHAINNIL.PAS")
    select_slot(monitor, symbols, caller)
    run_export(monitor, symbols, b"SECOND\r", "ERROR $17 0000")
    build_sample(monitor, symbols, b"RECCHAIN.PAS")
    build_sample(monitor, symbols, b"ROOTMOVE.PAS")
    save(monitor, symbols, b"ROOTMOVE")
    select_slot(monitor, symbols, caller)
    run_export(monitor, symbols, b"SECOND\r", "RESULT $32A6")
    run_export(monitor, symbols, b"FIRST\r", "RESULT $32A6")
    release(monitor, symbols)
    run_export(monitor, symbols, b"SECOND\r", "RESULT $32A7")
    print("Prepared nil trapped at dereference. Replacing the Pascal callee kept both calls linked.", flush=True)


def reload_chain(monitor, symbols, modules):
    enter(monitor, symbols)
    load(monitor, symbols, b"CHAINUSE")
    assert monitor.memory(symbols["module_count"]) == bytes([modules])
    run_both(monitor, symbols, "32A5")
    release(monitor, symbols)
    run_both(monitor, symbols, "32A5")


def cold_reload(monitor, symbols):
    reload_chain(monitor, symbols, 3)
    print("The three-module closure loaded and ran without compiler stock.", flush=True)


def cold_reload_publisher(monitor, symbols):
    reload_chain(monitor, symbols, 2)
    print("The forwarded owner survived the full-heap publisher and a fresh load.", flush=True)


def check_full_heap(monitor, symbols, seal_byte):
    enter(monitor, symbols)
    assert symbols["heap_pages"] == 8
    build_sample(monitor, symbols, b"HEAPWIDE.PAS")
    heap_slot = monitor.memory(symbols["current_slot"])[0]
    run_export(monitor, symbols, b"RESERVE\r", "RESULT $0101")
    assert monitor.memory(symbols["heap_counts"]) == b"\x08"

    build_sample(monitor, symbols, b"THREEREC.PAS")
    build_sample(monitor, symbols, b"THIRDUSE.PAS")
    caller = monitor.memory(symbols["current_slot"])[0]
    run_both(monitor, symbols, "72A3")
    print("The third nominal argument kept its distinct type in both call forms.", flush=True)

    build_sample(monitor, symbols, b"ASMSEAL.PAS")
    run_export(monitor, symbols, b"VALUE\r", "RESULT $3519")
    directory_keys = {"module_slots": 1, "current_slot": 1, "module_sum": 8, "module_sum_hi": 8}
    live = {key: monitor.memory(symbols[key], size) for key, size in directory_keys.items()}
    address = symbols["asm_typed_schema_reu"]
    write_reu_byte(monitor, symbols, address >> 8, address & 255, seal_byte ^ 1)
    disk_action(monitor, symbols, 0x89, b"ASMSEAL.PAS", "SOURCE LOADED")
    failure = symbols["asm_tool_unavailable"]
    try:
        monitor.command(0x12, pack("<HHBBBBB", failure, failure, 1, 1, 4, 1, 0))
    except RuntimeError as error:
        if "(0x11, 0)" not in str(error):
            raise
    monitor.keyboard(b"\x85")
    deadline = monotonic() + 25
    while monitor.command(0x31, b"\0")[4:6] != pack("<H", failure):
        assert monotonic() < deadline, monitor.screen()
        monitor.resume()
        sleep(0.08)
    monitor.resume()
    monitor.wait_state(symbols["last_error"], bytes([symbols["err_reu"]]))
    monitor.wait_for("ERROR $01 ")
    for key, size in directory_keys.items():
        assert monitor.memory(symbols[key], size) == live[key], key

    write_reu_byte(monitor, symbols, address >> 8, address & 255, seal_byte)
    build_sample(monitor, symbols, b"ASMSEAL.PAS")
    run_export(monitor, symbols, b"VALUE\r", "RESULT $3519")
    print("The typed Assembly loader rejected a damaged schema fragment and kept the live DLLs.", flush=True)

    resume_launcher(monitor)
    release(monitor, symbols)
    select_slot(monitor, symbols, caller)
    run_both(monitor, symbols, "72A3")
    select_slot(monitor, symbols, heap_slot)
    run_export(monitor, symbols, b"FETCH\r", "RESULT $A77D")
    print("A 2,048-byte heap block survived compilation, resumed code, and launcher return.", flush=True)


def check_relay_owner(annex, rows):
    owner = packet([("recroot", "part", [("tag", 0), ("data", 1)])])
    offset = dict(rows)[b"part"]
    assert annex[offset + 2:offset + 2 + len(owner)] == owner


def remove_compiler_stock(disk, symbols):
    if "readyos_token" in symbols:
        companions = (frame_companion(symbols), nested_companion(symbols),
                      QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE)
        if "asm_split_recovery" in symbols:
            companions += (NATIVE_RECOVERY_FILE,)
    else:
        companions = (standalone_record_companion(symbols),)
    for name in companions:
        disk_command(disk, "-delete", name)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path, help="Save the verified demonstration disk")
    cli.add_argument("--readyos-consumer", type=Path, help="Also load the saved DLLs in this ReadyOS build")
    cli.add_argument("--publisher-only", action="store_true", help="Check forwarded owners in the full-heap publisher")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    if args.publisher_only and "asm_saved_schema_owners" not in symbols:
        cli.error("Use a ReadyOS Assembly record profile with owner preservation")
    if not args.publisher_only and "abi_nominal_record" not in symbols:
        cli.error("Use an Assembly record profile with nominal calls")
    readyos = "readyos_token" in symbols
    mode = "readyos" if readyos else "standalone"
    build_workflow, reload_workflow = (build_chain, cold_reload_publisher) if args.publisher_only else (exercise, cold_reload)
    for workflow in (build_workflow, reload_workflow):
        workflow.__name__ += f"_{mode}_{environ.get('RP_TEST_STANDARD', 'pal')}_{args.reu}"
    companion = frame_companion(symbols) if readyos else standalone_record_companion(symbols)
    sources = {"recroot": ROOT, "recchain": PUBLISH_RELAY, "chainuse": CALLER} if args.publisher_only else SOURCES
    schema_fragment = symbols.get("asm_typed_schema_reu")
    exercise_full_heap = schema_fragment is not None and not args.publisher_only
    if exercise_full_heap:
        sources = sources | FULL_HEAP_SOURCES
    with probe_disk(args.products, readyos, companion) as (folder, disk):
        install_sources(folder, disk, sources)
        if not readyos:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        run_monitor(disk, None, symbols, build_workflow, reu_kib=args.reu)
        images = ("recroot", "recchain", "chainuse")
        if not args.publisher_only:
            images += ("rootmove",)
        for name in images:
            path = folder / (name + ".rpd")
            disk_command(disk, "-read", path.name + ",s", path)
            image = path.read_bytes()
            assert image == with_object_checksum(image[:-2]), path
            version, _, _, annex, rows = directory(image, symbols)
            assert version in range(symbols["object_record_signature"],
                                    symbols["object_record_signature"] + 2), path
            if name == "recchain":
                check_relay_owner(annex, rows)
                # This fixture's compact imports and fixups end before the
                # prepared argument scratch. Its unused wire bytes stay zero.
                kinds = 256 + symbols["abi_prepared_kinds"] - symbols["meta"]
                assert image[kinds:kinds + symbols["max_args"]] == bytes(symbols["max_args"]), path
        snapshot = disk.read_bytes() if args.output else None
        if exercise_full_heap:
            seed = (args.products / "probe.seed").read_bytes()
            seal_byte = seed[schema_fragment - symbols["schema_seed_reu"]]

            def full_heap_workflow(monitor, layout):
                check_full_heap(monitor, layout, seal_byte)

            full_heap_workflow.__name__ += f"_{environ.get('RP_TEST_STANDARD', 'pal')}_{args.reu}"
            run_monitor(disk, None, symbols, full_heap_workflow, reu_kib=args.reu)
        remove_compiler_stock(disk, symbols)
        for name in sources:
            disk_command(disk, "-delete", name + ".pas,s")
        run_monitor(disk, None, symbols, reload_workflow, reu_kib=args.reu)
        if args.readyos_consumer:
            consumer_symbols = symbols_for(args.readyos_consumer / "probe.prg")
            companion = frame_companion(consumer_symbols)
            with probe_disk(args.readyos_consumer, True, companion) as (_, consumer_disk):
                for name in ("recroot", "recchain", "chainuse"):
                    path = folder / (name + ".rpd")
                    disk_command(consumer_disk, "-write", path, path.name + ",s")
                remove_compiler_stock(consumer_disk, consumer_symbols)
                run_monitor(consumer_disk, None, consumer_symbols, reload_workflow, reu_kib=args.reu)
        if args.output:
            args.output.write_bytes(snapshot)


if __name__ == "__main__":
    main()
