"""Exercise qualified DLL record types on standalone and ReadyOS."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from time import monotonic, sleep

from acceptance_vice import build, enter, release, run
from array_var_probe import install_sources
from probe import (QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE, frame_companion,
                   nested_companion, probe_disk, resume_launcher, standalone_record_companion)
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for
from record_parameter_probe import tail_fixture
from record_stock_probe import set_pc, switch_stock


SOURCES = {
    "qruse": """unit QrUse;
interface
function Value: word;
implementation
type Mirror = RecWire.Boxed;
  Wrapped = record flag: byte; payload: RecWire.Box end;
var root: Mirror = (1,(2,$1234),(3,$2200));
  holder: Wrapped = (4,(5,(6,$00aa),(7,$0100)));
  extra: RecWire.Part = (8,$0042);
function Value: word;
begin
  root.left.data := root.left.data + extra.data;
  Exit(root.left.data + holder.payload.right.data)
end;
end.
""",
    "qrmini": """unit QrMini;
interface function Value: word;
implementation
type PartPtr = ^RecMini.Part;
var samples: array[3..4] of RecMini.Part = ((1,$1111),(2,$2167));
  chosen: PartPtr;
function Value: word;
begin
  chosen := @samples[4];
  Exit(chosen^.data)
end;
end.
""",
    "qrcopy": """unit QrCopy;
interface function Value: word;
implementation
var first: RecWire.Boxed;
  second: RecWire.Box = (1,(2,$3a4b),(3,$5c6d));
function Value: word;
begin first := second; Exit(first.right.data) end;
end.
""",
    "twin": """unit Twin;
interface
type Part = record tag: byte; data: word end;
function Value: byte;
implementation
function Value: byte;
begin Exit($27) end;
end.
""",
    "qrnative": """assembly unit QrNative;
interface function Value: byte;
implementation
function Value: byte;
    lda #$2a
    rts
.endroutine
end.
""",
}
REJECTIONS = {
    "qrhidden": """unit QrHidden;
interface function Value: byte;
implementation
var hidden: RecWire.Hidden;
function Value: byte;
begin Exit(1) end;
end.
""",
    "qrmss": """unit QrMiss;
interface function Value: byte;
implementation
var missing: Absent.Part;
function Value: byte;
begin Exit(1) end;
end.
""",
    "qrpublic": """unit QrPublic;
interface
type Alias = RecWire.Box;
function Value: byte;
implementation
function Value: byte;
begin Exit(1) end;
end.
""",
    "qrmixed": """unit QrMixed;
interface function Value: byte;
implementation
var first: RecWire.Part;
  second: Twin.Part;
function Value: byte;
begin first := second; Exit(1) end;
end.
""",
}


def reject(monitor, symbols, source):
    live_fields = {"module_slots": 1, "current_slot": 1, "module_sum": 8, "module_sum_hi": 8}
    live = {key: monitor.memory(symbols[key], size) for key, size in live_fields.items()}
    disk_action(monitor, symbols, 0x89, source.upper().encode("ascii") + b".PAS", "SOURCE LOADED")
    monitor.wait_for("SOURCE LOADED", last_line=True)
    monitor.keyboard(b"\x85")
    deadline = monotonic() + 25
    while True:
        screen = monitor.screen().rstrip()
        if screen.rsplit("\n", 1)[-1].strip().startswith("ERROR $02 "):
            break
        assert monotonic() < deadline, (source, screen)
        monitor.resume()
        sleep(0.08)
    for key, size in live_fields.items():
        assert monitor.memory(symbols[key], size) == live[key], (source, key)
    print(f"{source} was rejected with the same live DLL directory.", flush=True)


def build_sample(monitor, symbols, name):
    try:
        build(monitor, symbols, name)
    except AssertionError as error:
        raise AssertionError(f"{name!r} did not build\n{monitor.screen()}") from error


def compile_preview(monitor, symbols):
    enter(monitor, symbols)
    load_library = symbols["key_load_library"]
    disk_action(monitor, symbols, load_library, b"RECWIRE.RPD", "DLL LOADED")
    release(monitor, symbols)
    build_sample(monitor, symbols, b"QRUSE.PAS")
    run(monitor, "1376")
    release(monitor, symbols)
    run(monitor, "13B8")
    print("Qualified aliases, nested fields, and inline declarations initialized and ran.", flush=True)
    for name in ("qrhidden", "qrmss"):
        reject(monitor, symbols, name)
    if "object_record_forwarded" not in symbols:
        reject(monitor, symbols, "qrpublic")
    run(monitor, "13FA")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"QRUSE.RPD", "DLL SAVED")

    disk_action(monitor, symbols, load_library, b"MINIC.RPD", "DLL LOADED")
    release(monitor, symbols)
    build_sample(monitor, symbols, b"QRMINI.PAS")
    run(monitor, "2167")
    build_sample(monitor, symbols, b"QRCOPY.PAS")
    run(monitor, "5C6D")
    print("A compact provider was usable. Canonical and alias spellings shared record identity.", flush=True)

    build_sample(monitor, symbols, b"TWIN.PAS")
    run(monitor, "27")
    reject(monitor, symbols, "qrmixed")
    run(monitor, "27")
    build_sample(monitor, symbols, b"QRNATIVE.PAS")
    run(monitor, "2A")
    build_sample(monitor, symbols, b"QRUSE.PAS")
    run(monitor, "1376")
    print("Different owners did not alias, and the compiler rebuilt after native Assembly.", flush=True)


def reload_private_object(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"QRUSE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\1"
    stock = symbols.get("record_stock_loaded", symbols.get("record_tool_bank"))
    assert monitor.memory(stock) == b"\0"
    run(monitor, "1376")
    release(monitor, symbols)
    run(monitor, "13B8")
    print("The type-only consumer ran after a fresh reload with compiler stock and providers absent.", flush=True)


def long_qualified_source(limit):
    local_type = "type Part = record tag: byte; data: word end;"
    qualified = "type Part = RecWire.Part;".ljust(len(local_type))
    source = tail_fixture(limit, result_selectors=True)
    assert source.count(local_type) == 1
    return source.replace(local_type, qualified)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("provider_disk", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    hosted = "readyos_token" in symbols
    qualifier = "qualified_tool_ram" if hosted else "schema_qualifier_stock_pages"
    if qualifier not in symbols:
        cli.error("Use a --qualified-record-types build")
    standard = environ.get("RP_TEST_STANDARD", "pal")
    tag = f"{'readyos' if hosted else 'standalone'}_{standard}_{args.reu}"
    reload_private_object.__name__ = f"qualified_record_reload_{tag}"
    companion = frame_companion(symbols) if hosted else standalone_record_companion(symbols)
    stock_files = [companion]
    if hosted:
        stock_files.extend([nested_companion(symbols), SCHEMA_COMPILER_FILE, QUALIFIED_COMPILER_FILE])
    full_source = hosted and args.reu == 1024
    sources = SOURCES | REJECTIONS
    if full_source:
        sources["rptail"] = long_qualified_source(symbols["source_limit"])

    def compile_workflow(monitor, layout):
        compile_preview(monitor, layout)
        if not hosted:
            return
        resume_launcher(monitor)
        release(monitor, layout)
        run(monitor, "13B8")
        if full_source:
            switch_stock(monitor, (b"R0:CHECKED=RPTYPE",))
            set_pc(monitor, layout["shell_poll"])
            build_sample(monitor, layout, b"RPTAIL.PAS")
            assert monitor.memory(layout["edit_length"], 2) == layout["source_limit"].to_bytes(2, "little")
            run(monitor, "4322")
            disk_action(monitor, layout, 0x8A, b"ROUND.PAS", "SOURCE SAVED")
        else:
            build_sample(monitor, layout, b"QRUSE.PAS")
            run(monitor, "1376")
        print("ReadyOS resumed and compiled another consumer against the parked provider.", flush=True)

    compile_workflow.__name__ = f"qualified_record_compile_{tag}"
    with probe_disk(args.products, hosted, companion) as (folder, disk):
        for name in ("recwire.rpd", "minic.rpd"):
            path = folder / name
            disk_command(args.provider_disk, "-read", name + ",s", path)
            disk_command(disk, "-write", path, name + ",s")
        if not hosted:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        install_sources(folder, disk, sources)
        run_monitor(disk, None, symbols, compile_workflow, reu_kib=args.reu)
        if full_source:
            original = folder / "rptail.pas"
            saved = folder / "round.pas"
            disk_command(disk, "-read", "round.pas,s", saved)
            assert saved.read_bytes().upper() == original.read_bytes().upper()
            disk_command(disk, "-delete", "round.pas,s")
            renamed = folder / "checked-qualifier"
            disk_command(disk, "-read", "checked,s", renamed)
            assert renamed.read_bytes() == (args.products / "probe.qualify").read_bytes()
            disk_command(disk, "-delete", "checked,s")
            disk_command(disk, "-write", renamed, QUALIFIED_COMPILER_FILE)
            print(f"The compiler rebuilt all {symbols['source_limit']:,} source bytes with RPTYPE renamed.", flush=True)
        if args.output:
            copyfile(disk, args.output)
        for name in sources:
            disk_command(disk, "-delete", name + ".pas,s")
        for name in ("recwire.rpd,s", "minic.rpd,s", *stock_files):
            disk_command(disk, "-delete", name)
        run_monitor(disk, None, symbols, reload_private_object, reu_kib=args.reu)


if __name__ == "__main__":
    main()
