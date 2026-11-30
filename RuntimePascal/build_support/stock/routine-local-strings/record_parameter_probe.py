"""Exercise private record-pointer parameters through both native compiler profiles."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile

from acceptance_vice import build, enter, release, run, run_export
from array_var_probe import install_sources, select_slot
from probe import frame_companion, nested_companion, probe_disk, standalone_record_companion
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for
from packed_array_vice import resume_launcher
from record_pointer_vice import SOURCES as PROVIDERS


TYPES = """type Part = record tag: byte; data: word end;
  Alias = Part;
  PartPtr = ^Alias;
  Box = record head: byte; item: Part end;
  Twin = record tag: byte; data: word end;
"""


def unit(name, implementation, *, interface="function Value: word;"):
    return f"unit {name};\ninterface {interface}\nimplementation\n{implementation}\nend.\n"


CASES = {
    "rpowned": (unit("RpOwned", TYPES + """
var pad: array[254] of byte;
  item: Part = (9,$1234);
procedure Bump(p: ^Part);
begin p^.data := p^.data + 1 end;
function Read(p: PartPtr): word;
begin Exit(p^.data) end;
function Value: word;
begin Bump(@item); Exit(Read(@item)) end;
"""), "1235", "1236"),
    "rpproject": (unit("RpProj", TYPES + """
var root: Box = (1, (4,$2301));
  p: ^Box;
function Leaf(q: PartPtr): word;
begin
  if q = nil then Exit(0);
  if q <> @root.item then Exit(1);
  if q^.tag <> 4 then Exit(2);
  Exit(q^.data)
end;
function Project(b: ^Box): word;
var copy: ^Part;
begin
  copy := @b^.item;
  Exit(Leaf(copy))
end;
function Value: word;
begin
  if Leaf(nil) <> 0 then Exit(3);
  p := @root;
  Exit(Project(p))
end;
"""), "2301", "2301"),
    "rpmulti": (unit("RpMulti", TYPES + """
var a: Part = (1,$3012);
  b: Twin = (2,$0040);
  c: Box = (3, (4,$0005));
function Three(p: ^Part; q: ^Twin; r: ^Box): word; forward;
function Three(p: PartPtr; q: ^Twin; r: ^Box): word;
begin Exit(p^.data + q^.data + r^.item.data) end;
function Value: word;
begin Exit(Three(@a,@b,@c)) end;
"""), "3057", "3057"),
    "rpmixed": (unit("RpMixed", TYPES + """
var first: array[2] of byte = (7,8);
  second: array[2] of word = ($1200,$0020);
  rows: array[3..4] of Box = ((1, (4,$0123)),(2, (5,$2345)));
  visits: word;
function Pick: word;
begin visits := visits + 1; Exit(4) end;
function Read(p: PartPtr): word;
begin Exit(p^.data) end;
function Mixed(var x: array of byte; var y: array of word; p: PartPtr): word;
begin
  if p^.tag <> 5 then Exit(0);
  Exit(Read(p) + y[0])
end;
function Value: word;
begin
  visits := 0;
  if Mixed(first,second,@rows[Pick()].item) <> $3545 then Exit(1);
  Exit(visits + $3500)
end;
"""), "3501", "3501"),
    "rpcopy": (unit("RpCopy", TYPES + """
var first: Box = (1,(4,$4421));
  second: Box = (2,(7,$4001));
procedure Copy(p,q: ^Box);
begin q^.item := p^.item end;
function Value: word;
begin
  Copy(@first,@second);
  if second.head <> 2 then Exit(0);
  if second.item.tag <> 4 then Exit(1);
  Exit(second.item.data)
end;
"""), "4421", "4421"),
    "rpnil": (unit("RpNil", TYPES + """
var root: Part = (4,$5000);
procedure Write(p: ^Part);
begin p^.data := $feed end;
procedure Failure;
begin Write(nil) end;
function Value: word;
begin Exit(root.data) end;
""", interface="function Value: word; procedure Failure;"), "5000", "5000"),
}

NEGATIVE = {
    "rpbadid": unit("RpBadId", TYPES + """
var b: Twin;
function Read(p: PartPtr): word;
begin Exit(p^.data) end;
function Value: word;
begin Exit(Read(@b)) end;
"""),
    "rpbadfwd": unit("RpBadFwd", TYPES + """
function Read(p: ^Part): word; forward;
function Read(p: ^Twin): word;
begin Exit(p^.data) end;
function Value: word;
begin Exit(Read(nil)) end;
"""),
    "rppublic": """unit RpPub;
interface
type Part = record data: word end;
function Value(p: ^Part): word;
implementation
function Value(p: ^Part): word;
begin Exit(p^.data) end;
end.
""",
    "rpextern": unit("RpExtern", TYPES + """
function Read(p: ^Part): word; external Demo.Read;
function Value: word;
begin Exit(0) end;
"""),
    "rpscalar": unit("RpScalar", TYPES + """
var data: word;
function Read(p: PartPtr): word;
begin Exit(p^.data) end;
function Value: word;
begin Exit(Read(@data)) end;
"""),
    "rpaddress": unit("RpAddr", TYPES + """
function Read(p: PartPtr): word;
var q: PartPtr;
begin q := @p; Exit(0) end;
function Value: word;
begin Exit(Read(nil)) end;
"""),
}

LIVE = unit("RpLive", TYPES + """
var root: Box = (4,(9,$6000));
function Touch(p: ^Box): word;
begin RecSink.Bump(p^.item.data); Exit(p^.item.data) end;
function Value: word;
begin Exit(Touch(@root)) end;
""")


def sources():
    result = {name: data[0] for name, data in CASES.items()} | NEGATIVE
    result["rplive"] = LIVE
    result["recsink"] = PROVIDERS["recsink"]
    result["recasm"] = PROVIDERS["recasm"].replace("adc #1", "adc #2")
    return result


def publish_cases(monitor, symbols):
    enter(monitor, symbols)
    for name, (_, first, second) in CASES.items():
        filename = name.upper().encode("ascii")
        build(monitor, symbols, filename + b".PAS")
        run(monitor, first)
        release(monitor, symbols)
        run(monitor, second)
        disk_action(monitor, symbols, symbols["key_save_dll"], filename + b".RPD", "DLL SAVED")
        print(f"{name} returned ${first} before and ${second} after REU restore.", flush=True)
    run_export(monitor, symbols, b"FAILURE\r", "ERROR $17 0000")
    run(monitor, "5000")

    checksums = ("module_sum", "module_sum_hi")
    fingerprint = tuple(monitor.memory(symbols[key], 8) for key in checksums)
    signed_standalone = "record_public_ram" in symbols
    for name in NEGATIVE:
        if name == "rppublic" and (signed_standalone or "record_export_signature_hook" in symbols):
            # The public projection preview covers this read in its own workflow.
            continue
        if name == "rpextern" and (signed_standalone or "record_alias_signature_hook" in symbols):
            # The signed caller preview accepts this unused declaration.
            continue
        filename = name.upper().encode("ascii")
        disk_action(monitor, symbols, 0x89, filename + b".PAS", "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([symbols["err_syntax"]]), timeout=8)
        assert tuple(monitor.memory(symbols[key], 8) for key in checksums) == fingerprint, name
        print(f"{name} was rejected without replacing a DLL.", flush=True)
    run(monitor, "5000")
    disk_action(monitor, symbols, symbols["key_load_library"], b"RPNIL.RPD", "DLL LOADED")


def publish_live(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RECSINK.PAS")
    build(monitor, symbols, b"RPLIVE.PAS")
    slot = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "6001")
    build(monitor, symbols, b"RECASM.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RECSINK.RPD", "DLL SAVED")
    select_slot(monitor, symbols, slot)
    release(monitor, symbols)
    run(monitor, "6003")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RPLIVE.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_library"], b"RPLIVE.RPD", "DLL LOADED")
    print("A checked scalar var reference through a record formal survived native provider replacement.", flush=True)
    if "record_public_ram" in symbols:
        assert monitor.memory(symbols["record_stock_loaded"]) == b"\0"
        build(monitor, symbols, b"RPLIVE.PAS")
        assert monitor.memory(symbols["record_stock_loaded"]) == b"\1"
        run(monitor, "6002")
        print("Pascal rebuilt and ran after Assembly reused the compiler stock.", flush=True)


def reload_cases(monitor, symbols):
    enter(monitor, symbols)
    for name, (_, first, _) in CASES.items():
        disk_action(monitor, symbols, symbols["key_load_library"],
                    name.upper().encode("ascii") + b".RPD", "DLL LOADED")
        run(monitor, first)
    ready = symbols.get("record_stock_loaded", symbols.get("record_tool_bank"))
    assert monitor.memory(ready) == b"\0"
    print("All six DLLs reloaded without source or compiler stock.", flush=True)


def reload_live(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"RPLIVE.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    run(monitor, "6002")
    release(monitor, symbols)
    run(monitor, "6004")
    ready = symbols.get("record_stock_loaded", symbols.get("record_tool_bank"))
    assert monitor.memory(ready) == b"\0"


def resume_and_rebuild(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RPDUAL.PAS")
    original = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "1235")
    resume_launcher(monitor)
    release(monitor, symbols)
    run(monitor, "1236")
    build(monitor, symbols, b"RPMIXED.PAS")
    run(monitor, "3501")
    select_slot(monitor, symbols, original)
    run(monitor, "1237")
    print("Launcher resume preserved the first DLL and rebuilt a second typed caller.", flush=True)


def tail_fixture(limit, *, result_selectors=False):
    source = """unit RpTail;
interface function Value: word;
implementation
type Part = record tag: byte; data: word end;
var root: Part = (9,$4321);
"""
    if result_selectors:
        source = source.ljust(0x0FFC) + "function Pick: ^Part; begin Exit(@root) end;\n"
        source = source.ljust(0x10FC) + "procedure Bump; begin Pick()^.data := Pick()^.data + 1 end;\n"
        source = source.ljust(0x11FC) + "function Value: word; begin Bump;\n"
        source = source.ljust(0x12F8) + "  if Pick()^.tag <> 9 then Exit(0);\n"
        source = source.ljust(0x13FC) + "  Exit(Pick()^.data)\nend;\nend.\n"
        return source.ljust(limit)
    # Deliberately split tokens across four logical tail pages.
    source = source.ljust(0x10FC) + "procedure Bump(p: ^Part); begin p^.data := p^.data + 1 end;\n"
    source = source.ljust(0x11FC) + "function Value: word; var scratch: ^Part; begin\n"
    source += "scratch := @root; Bump(scratch);\n"
    source = source.ljust(0x12F8) + "  if scratch^.tag <> 9 then Exit(0);\n"
    source = source.ljust(0x13FC) + "  Exit(scratch^.data)\nend;\nend.\n"
    return source.ljust(limit)


def compile_tail_and_preserve_slots(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["parser_helpers_bank"]) != b"\xff"
    for slot in range(5):
        build(monitor, symbols, f"RPKEEP{slot}.PAS".encode("ascii"))
        assert monitor.memory(symbols["current_slot"]) == bytes([slot])
        run(monitor, "1235")
    build(monitor, symbols, b"RPTAIL.PAS")
    assert monitor.memory(symbols["edit_length"], 2) == symbols["source_limit"].to_bytes(2, "little")
    run(monitor, "4322")
    resume_launcher(monitor)
    build(monitor, symbols, b"RPTAIL.PAS")
    run(monitor, "4322")
    disk_action(monitor, symbols, 0x8A, b"ROUND.PAS", "SOURCE SAVED")
    release(monitor, symbols)
    for slot in (2, 3, 4):
        select_slot(monitor, symbols, slot)
        run(monitor, "1236")


def reject_reordered_parameter_pages(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"RPOWNED.RPD", "DLL LOADED")
    run(monitor, "1235")
    checksum = monitor.memory(symbols["module_sum"], 8)
    disk_action(monitor, symbols, 0x89, b"RPOWNED.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], bytes([symbols["err_source_io"]]))
    assert monitor.memory(symbols["module_sum"], 8) == checksum
    release(monitor, symbols)
    run(monitor, "1236")
    print("Reordered compiler pages were rejected and the previous DLL kept its state.", flush=True)


def readyos_stock_edges(folder, disk, products, symbols, kib, tag):
    nested = nested_companion(symbols)
    corrupt_disk = folder / "reordered.d81"
    copyfile(disk, corrupt_disk)
    stock = (products / "probe.nested").read_bytes()
    start = symbols["record_copy_packet_pages"] * 256
    result_selectors = "record_selector_stock" in symbols
    if result_selectors:
        start += symbols["record_parameter_head_pages"] * 256
    first, second = stock[start:start + 256], stock[start + 256:start + 512]
    corrupt = folder / "reordered.seq"
    corrupt.write_bytes(stock[:start] + second + first + stock[start + 512:])
    disk_command(corrupt_disk, "-delete", nested)
    disk_command(corrupt_disk, "-write", corrupt, nested)
    reject_reordered_parameter_pages.__name__ = f"record_parameters_reordered_{tag}"
    run_monitor(corrupt_disk, None, symbols, reject_reordered_parameter_pages, reu_kib=kib)

    if kib == 1024:
        long_disk = folder / "long.d81"
        copyfile(disk, long_disk)
        limit = symbols["source_limit"]
        long_source = tail_fixture(limit, result_selectors=result_selectors)
        fixtures = {f"rpkeep{slot}": CASES["rpowned"][0].replace("RpOwned", f"RpKeep{slot}")
                    for slot in range(5)}
        install_sources(folder, long_disk, fixtures | {"rptail": long_source})
        compile_tail_and_preserve_slots.__name__ = f"record_parameters_long_source_{tag}"
        run_monitor(long_disk, None, symbols, compile_tail_and_preserve_slots, reu_kib=kib)
        output = folder / "round.pas"
        disk_command(long_disk, "-read", "round.pas,s", output)
        assert output.read_bytes().upper() == long_source.replace("\n", "\r").encode("ascii").upper()
        print(f"All {limit:,} source bytes and three live arena pages survived.", flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--readyos", type=int, choices=(128, 1024))
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    expected_readyos = "readyos_token" in symbols
    if bool(args.readyos) != expected_readyos:
        cli.error("The requested REU configuration must match the preview profile")
    tag = environ.get("RP_TEST_STANDARD", "pal") + "_" + str(args.readyos or "standalone")
    kib = args.readyos or 128
    companion = frame_companion(symbols) if args.readyos else None
    standalone_stock = standalone_record_companion(symbols)
    with probe_disk(args.products, args.readyos, companion) as (folder, disk):
        fixtures = sources()
        for name in fixtures:
            disk_command(disk, "-delete", name + ".pas,s")
        install_sources(folder, disk, fixtures)
        if args.readyos:
            fixtures["rpdual"] = CASES["rpowned"][0].replace("RpOwned", "RpDual")
            install_sources(folder, disk, {"rpdual": fixtures["rpdual"]})
            resume_and_rebuild.__name__ = f"record_parameters_resume_{tag}"
            run_monitor(disk, None, symbols, resume_and_rebuild, reu_kib=kib)
        else:
            disk_command(disk, "-write", args.products / "probe.record", standalone_stock)
        # Flush the directory before dropping the file that might own reused sectors.
        publish_cases.__name__ = f"record_params_publish_{tag}"
        run_monitor(disk, None, symbols, publish_cases, reu_kib=kib)
        publish_live.__name__ = f"record_params_live_{tag}"
        run_monitor(disk, None, symbols, publish_live, reu_kib=kib)
        if args.readyos:
            readyos_stock_edges(folder, disk, args.products, symbols, kib, tag)
        if args.output:
            copyfile(disk, args.output)
        for name in fixtures:
            disk_command(disk, "-delete", name + ".pas,s")
        if args.readyos:
            disk_command(disk, "-delete", companion)
            disk_command(disk, "-delete", nested_companion(symbols))
        else:
            disk_command(disk, "-delete", standalone_stock)
        for workflow in (reload_cases, reload_live):
            workflow.__name__ = f"record_params_{workflow.__name__}_{tag}"
            run_monitor(disk, None, symbols, workflow, reu_kib=kib)


if __name__ == "__main__":
    main()
