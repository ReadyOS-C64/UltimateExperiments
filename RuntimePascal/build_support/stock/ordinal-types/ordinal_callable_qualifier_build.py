"""Opt in to the standalone callable and Record qualifier phase handback."""

from os import environ
from shutil import copyfile
from sys import argv

import ordinal_callable_standalone_parse_stock as parse
import ordinal_callable_standalone_stock as standalone
from ordinal_callable_qualifier_resume import build_split_qualifier, configure_resume, configure_transport, suffix_pages
from ordinal_parse_stock import replace_once


def configure_packer(stage):
    path = stage / "tools/pack_boot.py"
    before = """                            wire = pack_qualifier_wire(record_qualifier_seed, symbols, qualifier_stage, target)
"""
    after = """                            split = int.from_bytes(record_qualifier_seed[:2], "little")
                            body = record_qualifier_seed[2:2 + split]
                            materializer = record_qualifier_seed[2 + split:]
                            materializer_target = symbols["aggregate_qualifier_materializer_ram"]
                            wire = struct.pack("<H", target) + pack_block(body)
                            prefix = struct.pack("<H", materializer_target) + pack_block(materializer)
                            decoded, consumed = unpack_stream_block(prefix, 2, input_address=0xDD00,
                                                                    output_address=materializer_target)
                            if bytes(decoded) != materializer or consumed != len(prefix):
                                raise ValueError("Split qualifier materializer changes during in-place decoding")
                            prefix = checked_header(prefix, 512, 0)
"""
    source = replace_once(path.read_text(), before, after)
    source = replace_once(source, "                            qualifier = image[:256] + image[offset:]\n", """
                            body_pages = symbols["schema_qualifier_stock_pages"] - 3
                            qualifier = image[:256] + image[offset:offset + body_pages * 256] + prefix
                            if check_in_place(wire, qualifier_stage, target) != body:
                                raise ValueError("Split qualifier body changes during in-place decoding")
""")
    path.write_text(source)


def prepare_qualifier(stage, layout, acme):
    assert layout["schema_qualifier_stock_pages"] == 11
    assert layout["schema_qualifier_cold_ram"] == 0x7DC0
    copyfile(stage / "app.sym", stage / "qualifier-layout.sym")
    if not (stage / "src/ordinal-callable-qualifier-resume.asm").exists():
        configure_resume(stage, *suffix_pages(stage, layout))
    body, record, stock, wire, _ = build_split_qualifier(stage, layout, acme)
    print(f"Standalone qualifier body {len(wire)}/{layout['schema_qualifier_cold_ram']-layout['schema_qualifier_packed_ram']} "
          f"packed bytes, separate checked materializer {len(stock)} bytes at $0800, "
          f"{len(body)}/{len(record)} decoded bytes.", flush=True)


def main():
    if "--native-callable-parse" not in argv:
        raise SystemExit("Checked qualification requires --native-callable-parse")
    configure_stock = parse.configure_stock
    pack_parse_and_emit = standalone.pack_native_parse_and_emit

    def configure_qualifier_stock(stage, *, public_headers=False):
        configure_stock(stage, public_headers=public_headers)
        configure_transport(stage)
        configure_packer(stage)

    def pack_with_qualifier(stage, layout, compiler_stock):
        result = pack_parse_and_emit(stage, layout, compiler_stock)
        prepare_qualifier(stage, layout, environ.get("ACME", "acme"))
        return result

    parse.configure_stock = configure_qualifier_stock
    standalone.pack_native_parse_and_emit = pack_with_qualifier
    standalone.main()


if __name__ == "__main__":
    main()
