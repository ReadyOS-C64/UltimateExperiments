"""Check named Assembly record-pointer arguments in framed native routines."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from time import monotonic, sleep

from acceptance_vice import enter, release, run
from array_var_probe import install_sources, select_slot
from assembly_record_publication_probe import CALLER, check_provider, reload_assembly_and_pascal
from forwarding_probe import build_sample, load, save
from probe import (
    QUALIFIED_COMPILER_FILE,
    SCHEMA_COMPILER_FILE,
    frame_companion,
    nested_companion,
    probe_disk,
    standalone_record_companion,
)
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


PROVIDER = """assembly unit RecAsm;
interface
type Part = record tag: byte; data: word end;
     PartPtr = ^Part;
function Relay(p: PartPtr): PartPtr;
implementation
function Relay(p: PartPtr): PartPtr;
    .local scratch: word = $ABCD
    .mcall ReadPair
    .return
    .macro ReadPair
        php
        .loadarg p
        plp
    .endmacro
.endroutine
end.
"""
WIDE = PROVIDER.replace("    .mcall ReadPair", "    .repeat 245\n        nop\n    .endrep\n    .mcall ReadPair")
NIL = PROVIDER.replace("    .mcall ReadPair", "    lda #0\n    tax")
SOURCES = {
    "recasm": PROVIDER,
    "asmread": CALLER,
    "asmwide": WIDE,
    "asmnil": NIL,
    "asmbroke": PROVIDER.replace("        .loadarg p", "        bogus"),
    "argscalar": PROVIDER.replace("    .mcall ReadPair", "    .call Math.Add, p, #1"),
    "argderef": PROVIDER.replace("    .mcall ReadPair", "    .loadref p"),
    "argprep": PROVIDER.replace("    .mcall ReadPair", "    .prepref p"),
}
MIXED = """assembly unit RecArgs;
interface
type Part = record tag: byte; data: word end;
     Ptr = ^Part;
function First(a: Ptr; var items: array of word; b: Ptr): Ptr;
function Last(a: Ptr; var items: array of word; b: Ptr): Ptr;
implementation
function First(a: Ptr; var items: array of word; b: Ptr): Ptr;
    .local saved: word = $9182
    php
    pha
    .loadarg a
    tay
    pla
    plp
    tya
    .return
.endroutine
function Last(a: Ptr; var items: array of word; b: Ptr): Ptr;
    .local saved: byte = 45
    php
    .loadarg b
    plp
    .return
.endroutine
end.
"""
MIXED_CALLER = """unit ArgRead;
interface function Value: word;
implementation
type Part = RecArgs.Part;
var pad: array[0..253] of byte;
    first: Part = (1,$1720);
    last: Part = (2,$2511);
    items: array[3..4] of word = ($1111,$2222);
function Value: word;
begin
    pad[0] := 5;
    Exit(RecArgs.First(@first,items,@last)^.data)
end;
end.
"""
MIXED_CALLERS = {
    "argfirst": MIXED_CALLER.replace("ArgRead", "ArgFirst"),
    "arglast": MIXED_CALLER.replace("ArgRead", "ArgLast").replace("RecArgs.First", "RecArgs.Last"),
}


def reject_source(monitor, symbols, name, source, invalid_text):
    live_fields = {"module_slots": 1, "current_slot": 1, "module_sum": 8, "module_sum_hi": 8}
    live = {key: monitor.memory(symbols[key], size) for key, size in live_fields.items()}
    filename = name.upper().encode("ascii") + b".PAS"
    disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
    monitor.wait_for("SOURCE LOADED", last_line=True)
    assert monitor.memory(symbols["source_filename"], len(filename) + 1) == filename + b"\0"
    monitor.keyboard(b"\x85")
    deadline = monotonic() + 25
    while True:
        screen = monitor.screen().rstrip()
        diagnostic = screen.rsplit("\n", 1)[-1].strip()
        if diagnostic.startswith("ERROR $02 ") and len(diagnostic) == 14:
            break
        assert monotonic() < deadline, (name, screen)
        monitor.resume()
        sleep(0.08)
    first = source.index(invalid_text)
    error = int(diagnostic[-4:], 16)
    assert first <= error <= first + len(invalid_text), (name, first, diagnostic)
    for key, size in live_fields.items():
        assert monitor.memory(symbols[key], size) == live[key], (name, key)
    print(f"{name} reported {diagnostic} and kept the same live DLL directory.", flush=True)


def exercise(monitor, symbols):
    enter(monitor, symbols)
    build_sample(monitor, symbols, b"RECVARAT.PAS")
    provider = monitor.memory(symbols["current_slot"])[0]
    save(monitor, symbols, b"RECASM")
    source_limit = (monitor.memory(symbols["source_limit_page"])[0] << 8) | 255
    assert monitor.memory(symbols["edit_length"], 2) == source_limit.to_bytes(2, "little")
    build_sample(monitor, symbols, b"ASMREAD.PAS")
    caller = monitor.memory(symbols["current_slot"])[0]
    save(monitor, symbols, b"ASMREAD")
    run(monitor, "4321")
    release(monitor, symbols)
    run(monitor, "4321")
    print(f"Named loadarg returned the borrowed handle from a {source_limit}-byte macro source.", flush=True)

    build_sample(monitor, symbols, b"ABIMATH.PAS")
    select_slot(monitor, symbols, caller)
    invalid_sources = [
        ("argscalar", ".call Math.Add, p, #1"),
        ("argderef", ".loadref p"),
        ("asmbroke", "bogus"),
    ]
    if "abi_nominal_record" not in symbols:
        invalid_sources.append(("argprep", ".prepref p"))
    for name, invalid_text in invalid_sources:
        reject_source(monitor, symbols, name, SOURCES[name], invalid_text)
    run(monitor, "4321")
    build_sample(monitor, symbols, b"ASMWIDE.PAS")
    assert monitor.memory(symbols["current_slot"]) == bytes([provider])
    save(monitor, symbols, b"RECWIDE")
    select_slot(monitor, symbols, caller)
    run(monitor, "4321")
    build_sample(monitor, symbols, b"ASMNIL.PAS")
    select_slot(monitor, symbols, caller)
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $17 0000", last_line=True)
    print("The existing Pascal caller followed a two-page replacement and checked a nil result.", flush=True)

    build_sample(monitor, symbols, b"RECARGS.PAS")
    save(monitor, symbols, b"RECARGS")
    for stem, value in ((b"ARGFIRST", "1720"), (b"ARGLAST", "2511")):
        build_sample(monitor, symbols, stem + b".PAS")
        save(monitor, symbols, stem)
        run(monitor, value)
        release(monitor, symbols)
        run(monitor, value)
    print("Both named records crossed the mixed frame around a two-word open-array argument.", flush=True)
    build_sample(monitor, symbols, b"ASMMAC.PAS")
    run(monitor, "002A")
    print("Ordinary Assembly macro calls still used the scalar ABI.", flush=True)


def reload_saved_frames(monitor, symbols):
    reload_assembly_and_pascal(monitor, symbols)
    for stem, value in ((b"ARGFIRST", "1720"), (b"ARGLAST", "2511")):
        load(monitor, symbols, stem)
        release(monitor, symbols)
        run(monitor, value)
    print("Both mixed-frame callers linked in a fresh session with only their DLLs.", flush=True)


def padded_provider(length):
    pad = " " * (length - len(PROVIDER) - 3)
    return PROVIDER.replace("implementation\n", "implementation\n{" + pad + "}\n", 1)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path, help="Save the verified demonstration disk")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    if "abi_require_word_slot" not in symbols:
        cli.error("Use an Assembly record profile with named frame helpers")
    readyos = "readyos_token" in symbols
    mode = "readyos" if readyos else "standalone"
    tag = f"{mode}_{environ.get('RP_TEST_STANDARD', 'pal')}_{args.reu}"
    for workflow in (exercise, reload_saved_frames):
        workflow.__name__ += "_" + tag
    companion = frame_companion(symbols) if readyos else standalone_record_companion(symbols)
    limit = symbols["source_limit"]
    if readyos and args.reu == 128:
        limit = symbols["source_cpu_pages"] * 256 - 1
    sources = SOURCES | {"recvarat": padded_provider(limit), "recargs": MIXED} | MIXED_CALLERS

    with probe_disk(args.products, readyos, companion) as (folder, disk):
        install_sources(folder, disk, sources)
        if not readyos:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        run_monitor(disk, None, symbols, exercise, reu_kib=args.reu)
        for name, wide in (("recasm", False), ("recwide", True)):
            path = folder / (name + ".rpd")
            disk_command(disk, "-read", path.name + ",s", path)
            check_provider(path.read_bytes(), symbols, wide=wide)
        if args.output:
            copyfile(disk, args.output)
        compiler_files = [companion]
        if readyos:
            compiler_files.extend((nested_companion(symbols), SCHEMA_COMPILER_FILE, QUALIFIED_COMPILER_FILE))
        for name in (*compiler_files, *(name + ".pas,s" for name in sources)):
            disk_command(disk, "-delete", name)
        run_monitor(disk, None, symbols, reload_saved_frames, reu_kib=args.reu)


if __name__ == "__main__":
    main()
