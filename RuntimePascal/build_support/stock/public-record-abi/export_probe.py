"""Compile native public record directories and exercise disk and REU loading."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from struct import pack_into, unpack_from

from acceptance_vice import build, enter, release, run
from array_var_probe import install_sources, select_slot
from probe import (QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE, frame_companion, nested_companion,
                   probe_disk, resume_launcher, standalone_record_companion)
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for, with_object_checksum
from record_parameter_probe import tail_fixture
from record_stock_probe import set_pc, switch_stock
from schema_probe import BASE, name_bytes, packet


INTERFACE_TYPES = """type Part = record tag: byte; data: word end;
  Box = record head: byte; left, right: Part end;
"""
INTERFACE_ROUTINES = """function Value: word;
procedure Bump(var target: word);
"""
IMPLEMENTATION = """var root: Box = (1,(2,$1234),(3,$abcd));
procedure Bump(var target: word);
begin target := target + 1 end;
function Value: word;
begin Exit(root.left.data) end;
end.
"""
SOURCES = {
    "recwire": "unit RecWire;\ninterface\n" + INTERFACE_TYPES +
               "  Boxed = Box;\n  Scalar = word;\n" + INTERFACE_ROUTINES +
               "implementation\ntype Hidden = record unused: byte end;\n" + IMPLEMENTATION,
    "recwide": "unit RecWide;\ninterface\n" + INTERFACE_TYPES +
               "".join(f"  Alias{i} = Box;\n" for i in range(13)) + INTERFACE_ROUTINES +
               "implementation\n" + IMPLEMENTATION,
    "recmini": """unit RecMini;
interface
type Part = record tag: byte; data: word end;
function Value: byte;
implementation
function Value: byte;
begin Exit($42) end;
end.
""",
    "schuser": """unit SchUser;
interface function Value: word;
implementation
var local: word = $1720;
function Value: word;
begin RecWire.Bump(local); Exit(local) end;
end.
""",
    "privwire": """unit PrivWire;
interface function Value: byte;
implementation
type Part = record data: word end;
function Value: byte;
begin Exit($4a) end;
end.
""",
}
OVERSIZED = {
    "annfull": ("unit RecWide;\ninterface\ntype T0 = record item: byte end;\n" +
                "".join(f"  T{i} = record item: T{i - 1} end;\n" for i in range(1, 16)) +
                "function Value: word;\nimplementation\n"
                "function Value: word;\nbegin Exit(0) end;\nend.\n"),
    "imgfull": ("unit RecWide;\ninterface\n" + INTERFACE_TYPES +
                "".join(f"  Alias{i} = Box;\n" for i in range(13)) +
                "function Value: word;\nimplementation\nvar scratch: word;\n"
                "function Value: word;\nbegin\n" +
                "  scratch := scratch + $0137;\n" * 24 + "  Exit(scratch)\nend;\nend.\n"),
}
SOURCES["recw2"] = SOURCES["recwire"].replace("target + 1", "target + 2")


def long_public_source(limit):
    source = tail_fixture(limit, result_selectors=True)
    source = source.replace("interface function Value: word;\nimplementation\n", "interface\n")
    source = source.replace("end;\nvar root:", "end;\nfunction Value: word;\nimplementation\nvar root:", 1)
    assert len(source.rstrip()) <= limit
    return source.rstrip().ljust(limit)


def directory(payload, symbols):
    """Decode just the test directory location from the existing object extent."""
    metadata = payload[256:512]
    version = metadata[2]
    first = symbols["object_record_annex"]
    signed = symbols.get("object_record_signature")
    last = (signed if signed is not None else symbols.get("object_record_forwarded", first)) + 1
    assert first <= version <= last
    code = payload[:256] + payload[512:-2]
    end = metadata[3] + (256 if version % 2 == 0 else 0)
    metadata_address = symbols["meta"]
    initializers = metadata[symbols["array_init_length"] - metadata_address]
    initializers += (metadata[symbols["array_init_high"] - metadata_address] >> 1) * 256
    end -= initializers
    length = unpack_from("<H", code, end - 2)[0]
    start = end - 2 - length
    annex = code[start:end - 2]
    entries = 2 if signed is not None and version >= signed else 1
    rows = [(annex[index:index + 8].rstrip(b"\0"), unpack_from("<H", annex, index + 8)[0])
            for index in range(entries, entries + annex[0] * 10, 10)]
    return version, start, end, annex, rows


def verify_directory(data, symbols, owner, aliases):
    _, _, _, annex, rows = directory(data, symbols)
    parts = [(owner, name, fields) for _, name, fields in BASE]
    expected_names = [b"part"] if aliases is None else [b"part", b"box", *aliases]
    assert [name for name, _ in rows] == expected_names, rows
    first = 1 + 10 * len(rows)
    assert rows[0][1] == first
    for roots, expected in ((rows[:1], packet(parts[:1])), (rows[1:], packet(parts))):
        if not roots:
            continue
        offset = roots[0][1]
        assert all(address == offset for _, address in roots)
        count = unpack_from("<H", annex, offset)[0]
        assert annex[offset+2:offset+2+count] == expected


def compile_and_save(monitor, symbols):
    enter(monitor, symbols)
    wide_slot = None
    caller_slot = None
    for source, value in (("recwire", "1234"), ("recwide", "1234"),
                          ("recmini", "42"), ("schuser", "1721"), ("privwire", "4A")):
        stem = source.upper().encode("ascii")
        build(monitor, symbols, stem + b".PAS")
        version = monitor.memory(symbols["magic"] + 2)[0]
        if source == "recmini":
            assert version == symbols["object_record_annex"]
        elif source in ("recwire", "recwide"):
            assert version == symbols["object_record_annex"] + 1
            if source == "recwide":
                wide_slot = monitor.memory(symbols["current_slot"])[0]
        else:
            assert version < symbols["object_record_annex"]
            if source == "schuser":
                caller_slot = monitor.memory(symbols["current_slot"])[0]
        run(monitor, value)
        release(monitor, symbols)
        run(monitor, "1722" if source == "schuser" else value)
        disk_action(monitor, symbols, symbols["key_save_dll"], stem + b".RPD", "DLL SAVED")
        if source == "recmini":
            disk_action(monitor, symbols, symbols["key_save_compact"], b"MINIC.RPD", "DLL SAVED")
        print(f"{stem.decode()} used version {version} and ran before and after REU restore.", flush=True)

    addresses = (symbols["module_sum"], symbols["module_sum_hi"])
    checksums = tuple(monitor.memory(address, 8) for address in addresses)
    for filename, phase in ((b"ANNFULL.PAS", "phase_parse"), (b"IMGFULL.PAS", "phase_emit")):
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([symbols["err_limit"]]), timeout=12)
        assert monitor.memory(symbols["active_overlay"]) == bytes([symbols[phase]])
        assert tuple(monitor.memory(address, 8) for address in addresses) == checksums
        print(f"{filename.decode()} hit its size limit and preserved the live directory.", flush=True)
    select_slot(monitor, symbols, wide_slot)
    release(monitor, symbols)
    run(monitor, "1234")
    build(monitor, symbols, b"RECMINI.PAS")
    run(monitor, "42")
    build(monitor, symbols, b"RECW2.PAS")
    assert monitor.memory(symbols["module_count"]) == b"\x05"
    select_slot(monitor, symbols, caller_slot)
    run(monitor, "1724")
    release(monitor, symbols)
    run(monitor, "1726")
    print("The linked caller kept its state and used a recompiled public-record provider.", flush=True)


def mutate_directory(data, symbols):
    _, start, end, _, rows = directory(data, symbols)
    # The disk representation places metadata between its two code pages.
    def file_offset(code_offset):
        return code_offset + (256 if code_offset >= 256 else 0)

    variants = {}
    edit = bytearray(data[:-2])
    edit[file_offset(start + 21):file_offset(start + 21) + 8] = name_bytes("box")
    variants["dupname"] = edit
    edit = bytearray(data[:-2])
    alias = file_offset(start + 29)
    pack_into("<H", edit, alias, rows[1][1] + 1)
    variants["interior"] = edit
    edit = bytearray(data[:-2])
    edit[file_offset(start + rows[0][1] + 3)] = ord("x")
    variants["badowner"] = edit
    edit = bytearray(data[:-2])
    edit[file_offset(end - 1)] = 2
    variants["badlen"] = edit
    edit = bytearray(data[:-2])
    edit[256 + 25] = (start + 1) & 255
    if start + 1 >= 256:
        edit[256 + 15] |= 1
    variants["badentry"] = edit
    return {name: with_object_checksum(body) for name, body in variants.items()}


def cold_reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"SCHUSER.RPD", "DLL LOADED")
    assert monitor.memory(symbols["module_count"]) == b"\2"
    stock = symbols.get("record_stock_loaded", symbols.get("record_tool_bank"))
    assert monitor.memory(stock) == b"\0"
    run(monitor, "1721")
    release(monitor, symbols)
    run(monitor, "1722")
    disk_action(monitor, symbols, symbols["key_load_library"], b"RECWIDE.RPD", "DLL LOADED")
    run(monitor, "1234")
    slot = monitor.memory(symbols["current_slot"])
    checksum_addresses = (symbols["module_sum"], symbols["module_sum_hi"])
    checksums = tuple(monitor.memory(address, 8) for address in checksum_addresses)
    for filename in (b"DUPNAME", b"INTERIOR", b"BADOWNER", b"BADLEN", b"BADENTRY"):
        disk_action(monitor, symbols, symbols["key_load_library"], filename + b".RPD", "ERROR $06")
        assert slot == monitor.memory(symbols["current_slot"])
        assert checksums == tuple(monitor.memory(address, 8) for address in checksum_addresses)
        run(monitor, "1234")
        print(f"{filename.decode()} failed structural validation with a valid outer checksum.", flush=True)
    if "readyos_token" in symbols:
        resume_launcher(monitor)
    release(monitor, symbols)
    run(monitor, "1234")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ROUND.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_library"], b"MINIC.RPD", "DLL LOADED")
    run(monitor, "42")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--standalone-products", type=Path,
                     help="also load the ReadyOS-built DLLs on standalone")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    hosted = "readyos_token" in symbols
    if "object_record_annex" not in symbols or (hosted and "schema_publisher_ram" not in symbols):
        cli.error("Use a --public-record-exports build")
    if args.standalone_products and not hosted:
        cli.error("--standalone-products requires a ReadyOS publication build")
    standard = environ.get("RP_TEST_STANDARD", "pal")
    tag = f"{standard}_{args.reu}" + ("_readyos" if hosted else "")
    stock = frame_companion(symbols) if hosted else standalone_record_companion(symbols)
    sources = SOURCES | OVERSIZED
    full_source = hosted and args.reu == 1024
    if full_source:
        sources["rptail"] = long_public_source(symbols["source_limit"])

    def compile_preview(monitor, layout):
        compile_and_save(monitor, layout)
        if full_source:
            build(monitor, layout, b"RPTAIL.PAS")
            assert monitor.memory(layout["magic"] + 2)[0] >= layout["object_record_annex"]
            run(monitor, "4322")
            disk_action(monitor, layout, 0x8A, b"ROUND.PAS", "SOURCE SAVED")
            switch_stock(monitor, (b"R0:CHECKED=RPSCOMP",))
            set_pc(monitor, layout["shell_poll"])
            build(monitor, layout, b"RECMINI.PAS")
            run(monitor, "42")

    compile_preview.__name__ = f"record_export_compile_{tag}"
    cold_reload.__name__ = f"record_export_reload_{tag}"
    with probe_disk(args.products, hosted, stock) as (folder, disk):
        install_sources(folder, disk, sources)
        if not hosted:
            disk_command(disk, "-write", args.products / "probe.record", stock)
        run_monitor(disk, None, symbols, compile_preview, reu_kib=args.reu)
        if full_source:
            renamed = folder / "checked-publisher"
            disk_command(disk, "-read", "checked,s", renamed)
            assert renamed.read_bytes() == (args.products / "probe.publish").read_bytes()
            disk_command(disk, "-delete", "checked,s")
            disk_command(disk, "-write", renamed, SCHEMA_COMPILER_FILE)
            print("The backed compiler published again with its encoder file renamed.", flush=True)
            path = folder / "round.pas"
            disk_command(disk, "-read", "round.pas,s", path)
            assert path.read_bytes().upper() == (folder / "rptail.pas").read_bytes().upper()
            disk_command(disk, "-delete", "round.pas,s")
            print(f"All {symbols['source_limit']:,} source bytes survived the publisher loan.", flush=True)

        files = {}
        for owner, aliases in (("recwire", [b"boxed"]),
                               ("recwide", [f"alias{i}".encode("ascii") for i in range(13)]),
                               ("recmini", None)):
            path = folder / f"{owner}.rpd"
            disk_command(disk, "-read", path.name + ",s", path)
            data = path.read_bytes()
            assert with_object_checksum(data[:-2]) == data
            verify_directory(data, symbols, owner, aliases)
            files[owner] = data
        print("Private names and scalar aliases were absent. Public aliases shared the exact native schema.", flush=True)
        if args.output:
            copyfile(disk, args.output)
        for name in sources:
            disk_command(disk, "-delete", name + ".pas,s")
        disk_command(disk, "-delete", stock)
        if hosted:
            disk_command(disk, "-delete", nested_companion(symbols))
            disk_command(disk, "-delete", SCHEMA_COMPILER_FILE)
            if "qualified_tool_ram" in symbols:
                disk_command(disk, "-delete", QUALIFIED_COMPILER_FILE)
        for name, data in mutate_directory(files["recwide"], symbols).items():
            path = folder / f"{name}.rpd"
            path.write_bytes(data)
            disk_command(disk, "-write", path, path.name + ",s")
        run_monitor(disk, None, symbols, cold_reload, reu_kib=args.reu)
        path = folder / "round.rpd"
        disk_command(disk, "-read", path.name + ",s", path)
        assert path.read_bytes() == files["recwide"]
        print("The caller found its provider in a fresh session. The extended object saved byte for byte.", flush=True)
        if args.standalone_products:
            standalone = args.standalone_products / "probe.prg"
            disk_command(disk, "-delete", "round.rpd,s")
            disk_command(disk, "-delete", "rpstand,p")
            disk_command(disk, "-write", standalone, "rpstand")
            cold_reload.__name__ = f"record_export_cross_boot_{tag}"
            run_monitor(disk, None, symbols_for(standalone), cold_reload, reu_kib=args.reu)
            disk_command(disk, "-read", path.name + ",s", path)
            assert path.read_bytes() == files["recwide"]
            print("Standalone loaded and saved the ReadyOS-built DLLs byte for byte.", flush=True)


if __name__ == "__main__":
    main()
