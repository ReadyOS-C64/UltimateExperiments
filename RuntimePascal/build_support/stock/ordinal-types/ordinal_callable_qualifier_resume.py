"""Restore the signed callable worker after an ordinary Record qualification."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile, copytree
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from aggregate_schema_probe import STRING, WORDS, record as record_schema
from counted_step_package_probe import checkout_fixture
from counted_step_probe import read_symbols
from counted_step_stock_probe import build_banked_peddle
from ordinal_parse_stock import LOAN_END, replace_once
from ordinal_private_parse_stage import assemble_phase
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block
from schema_probe import ROOT, Machine, name_bytes


HERE = Path(__file__).resolve().parent
RECORD_PREFIX_PAGE = 0x08
RECORD_PREFIX_PAGES = 2


def park_test_packet(machine, reu_page, payload):
    transfer = 0x8000
    machine.load(transfer, payload)
    machine.put("dma_c64", pack("<H", transfer))
    machine.put("dma_reu", pack("<HB", reu_page * 256, 1))
    machine.put("dma_len", pack("<H", len(payload)))
    machine.call("dma", 0x90)


def suffix_pages(stage, layout):
    stock = (stage / "ordinal-parse-stock.bin").read_bytes()
    pages = [stock[index:index + 256] for index in range(0, len(stock), 256)]
    targets = [int.from_bytes(page[:2], "little") for page in pages]
    first = targets.index(LOAN_END)
    end = LOAN_END
    for page, address in zip(pages[first:], targets[first:], strict=True):
        decoded, _ = unpack_stream_block(page, 2)
        if len(page) != 256 or rolling_sum(page) != (0, 0) or address != end:
            raise ValueError("Callable qualifier restore needs contiguous checked staging")
        end += len(decoded)
    if end <= 0xDF00 or end > 0xE000:
        raise ValueError("Callable qualifier restore crosses its I/O shadow")
    return layout["ordinal_callable_parse_reu_page"] + first, pages[first:], targets[first:]


def configure_resume(stage, first, pages, targets):
    source = stage / "src"
    qualifier = source / "qualifiedimage.asm"
    tail = "    bpl .restore\n    pla\n    tax\n    pla\n    plp\n    rts\n"
    body = replace_once(qualifier.read_text(), "import_qualified_record:\n", """import_qualified_record:
    jsr mount_ordinal_qualifier_record
    bcc .start
    jsr restore_ordinal_callable_parse
    ldx #0
    lda #err_reu
    sec
    rts
.start:
""")
    body = replace_once(body, tail, """    bpl .restore
    jsr restore_ordinal_callable_parse
    bcc .result
    pla
    pla
    plp
    ldx #0
    lda #err_reu
    sec
    rts
.result:
    pla
    tax
    pla
    plp
    rts
""")
    marker = '!if * > record_schema_work { !error "qualified record code overlaps scratch" }'
    includes = ('!source "ordinal-qualifier-record-seal.asm"\n'
                '!source "src/ordinal-callable-qualifier-record.asm"\n'
                '!source "src/ordinal-callable-qualifier-resume.asm"\n')
    qualifier.write_text(replace_once(body, marker, includes + marker))
    tables = ("address_lo", "address_hi", "seal_lo", "seal_hi")
    values = ([entry & 255 for entry in targets], [entry >> 8 for entry in targets],
              [page[-2] for page in pages], [page[-1] for page in pages])
    header = (f"ordinal_callable_resume_first_page = ${first:02x}\n"
              f"ordinal_callable_resume_pages = {len(pages)}\n")
    code = (HERE / "ordinal-callable-qualifier-resume.asm").read_text()
    (source / "ordinal-callable-qualifier-resume.asm").write_text(header + code + "\n" + "".join(
        f"ordinal_callable_resume_{table}: !byte {','.join(map(str, data))}\n"
        for table, data in zip(tables, values, strict=True)
    ))
    copyfile(HERE / "ordinal-callable-qualifier-record.asm", source / "ordinal-callable-qualifier-record.asm")


def configure_transport(stage):
    source = stage / "src"
    main = source / "main.asm"
    content = replace_once(main.read_text(), "schema_qualifier_stock_pages = 10\n",
                           "schema_qualifier_stock_pages = 11\n")
    content = replace_once(content, "(schema_qualifier_pages-schema_qualifier_stock_pages+1)*$100\n",
                           "(schema_qualifier_pages-schema_qualifier_stock_pages+2)*$100\n")
    content = replace_once(content, "        typed_abi_reu = $513a\n", "        typed_abi_reu = $513b\n")
    main.write_text(replace_once(content, "schema_qualifier_ram+schema_qualifier_pages*$100-$20\n",
                                 "schema_qualifier_packed_ram+(schema_qualifier_stock_pages-3)*$100-$40\n"))
    cold = source / "qualifiedcold.asm"
    unpack = (source / "aggregate-qualifier-unpack.asm").read_text()
    unpack = replace_once(unpack, "    jsr unpack_two_staged_blocks\n", "    jsr unpack_staged_block\n")
    cold.write_text(replace_once(cold.read_text(), '    !source "src/aggregate-qualifier-unpack.asm"\n', unpack))
    mapper = source / "ordinal-record-cold-mapper.asm"
    content = replace_once(mapper.read_text(), "    !byte record_qualifier_file_end,record_qualifier_file_end+1\n",
                           "    !byte record_qualifier_file_end-2,record_qualifier_file_end,record_qualifier_file_end+1\n")
    mapper.write_text(replace_once(content, "    +reu_page_delta record_qualifier_file_end,>schema_publisher_reu\n",
                                   f"    +reu_page_delta record_qualifier_file_end-2,${RECORD_PREFIX_PAGE:02x}\n"
                                   "    +reu_page_delta record_qualifier_file_end,>schema_publisher_reu\n"))


def build_split_qualifier(stage, layout, acme):
    seal = stage / "ordinal-qualifier-record-seal.asm"
    seal.write_text("ordinal_qualifier_record_seal_lo = 0\nordinal_qualifier_record_seal_hi = 0\n")
    command = [acme, "-f", "plain", "--strict-segments", "-l", "qualifier.sym",
               "-o", "qualifier.bin", "src/qualifiedimage.asm"]
    run(command, cwd=stage, check=True)
    labels = read_symbols(stage / "qualifier.sym")
    raw = (stage / "qualifier.bin").read_bytes()
    split = int.from_bytes(raw[:2], "little")
    body, record = raw[2:2+split], raw[2+split:]
    prefix_wire = pack("<H", LOAN_END) + pack_block(record)
    prefix = checked_header(prefix_wire, RECORD_PREFIX_PAGES*256, 0)
    decoded, end = unpack_stream_block(prefix, 2, input_address=labels["ordinal_record_materializer_stage"],
                                       output_address=LOAN_END)
    assert bytes(decoded) == record and end == len(prefix_wire)
    seal.write_text(f"ordinal_qualifier_record_seal_lo = {prefix[-2]}\n"
                    f"ordinal_qualifier_record_seal_hi = {prefix[-1]}\n")
    run(command, cwd=stage, check=True)
    final = (stage / "qualifier.bin").read_bytes()
    assert final[:2] == raw[:2] and final[2+split:] == record
    body = final[2:2+split]
    target = layout["schema_qualifier_ram"]
    staging = layout["schema_qualifier_packed_ram"]
    cold_room = layout["schema_qualifier_cold_ram"] - staging if layout["schema_qualifier_stock_pages"] == 11 else 1984
    wire = pack("<H", target) + pack_block(body)
    decoded, end = unpack_stream_block(wire, 2, input_address=staging, output_address=target)
    assert bytes(decoded) == body and end == len(wire) and len(wire) <= cold_room, (len(wire), cold_room)
    return body, record, prefix, wire, read_symbols(stage / "qualifier.sym")


def verify(products, folder, library, acme):
    stage = products / "stage" / "standalone"
    layout = read_symbols(stage / "app.sym")
    first, pages, targets = suffix_pages(stage, layout)
    if layout["schema_qualifier_stock_pages"] == 10:
        configure_transport(folder)
        configure_resume(folder, first, pages, targets)
    copyfile(stage / "app.sym", folder / "qualifier-layout.sym")
    qualifier, record, record_packet, qualifier_wire, qualifier_layout = build_split_qualifier(folder, layout, acme)
    if layout["schema_qualifier_stock_pages"] == 11:
        companion = (products / "standalone/probe.record").read_bytes()
        offset = (layout["record_qualifier_file_end"] - 11) * 256
        prefix = offset + 8 * 256
        assert companion[offset:offset+len(qualifier_wire)] == qualifier_wire
        assert companion[prefix:prefix+len(record_packet)] == record_packet
        assert companion[offset-256:offset-253] == b"\x4c" + pack("<H", layout["schema_qualifier_cold_ram"])
    qualifier_start = layout["schema_qualifier_ram"]
    fixture, labels = checkout_fixture(folder, stage, layout, acme, hosted=False)
    machine = Machine(library, fixture, layout | labels | qualifier_layout)
    try:
        entry = layout["checksum_through_page"]
        loop = layout["checksum_seed_loop"]
        bindings = {name: layout[name] for name in ("load_stage", "dma_c64", "declaration_names")}
        ops, symbols = assemble_phase(folder, "ordinal-callable-qualifier-checksum", bindings, f"""
* = ${entry:04x}
!source "{stage / 'src/checkstagedseed.asm'}"
end_checksum_entry:
* = ${loop:04x}
!source "{stage / 'src/checksumseedloop.asm'}"
end_checksum_loop:
""", acme)
        origin = min(entry, loop)
        for address, end in ((entry, "end_checksum_entry"), (loop, "end_checksum_loop")):
            machine.load(address, ops[address-origin:symbols[end]-origin])
        machine.load(qualifier_start, qualifier)
        occupied = b"".join(bytes(unpack_stream_block(page, 2)[0]) for page in pages)
        machine.put("record_stock_loaded", b"\1")
        machine.load(0x0330, bytes.fromhex("a2 3f 86 00 85 01 60"))
        machine.symbols["set_qualifier_fixture_port"] = 0x0330
        machine.call("set_qualifier_fixture_port", 0x35)
        machine.load(LOAN_END, b"\xa7" * len(occupied))
        machine.load(layout["load_stage"], b"\x89" * 256)
        park_test_packet(machine, first, b"".join(pages))
        park_test_packet(machine, RECORD_PREFIX_PAGE, record_packet)
        _, failed, _ = machine.call("mount_ordinal_qualifier_record", 0)
        assert not failed and machine.read(LOAN_END, len(record)) == record
        _, failed, cycles = machine.call("restore_ordinal_callable_parse", 0, budget=1_000_000)
        assert not failed and fixture_image_matches(machine, occupied), (
            failed, [(hex(LOAN_END + index), actual, wanted) for index, (actual, wanted) in enumerate(
                zip(machine.read(LOAN_END, len(occupied)), occupied, strict=True))
                if actual != wanted][:24],
        )
        assert machine.read(layout["load_stage"], 256) == b"\x89" * 256
        assert machine.api["regs"](machine.machine).p & 4 == 0
        assert machine.call("read_port", 0)[0] & 0x3F == 0x35
        warm_costs = verify_warm_qualification(machine, folder, acme, occupied)

        damaged_record = bytearray(record_packet)
        damaged_record[32] ^= 1
        park_test_packet(machine, RECORD_PREFIX_PAGE, bytes(damaged_record))
        value, failed, _ = machine.call("import_qualified_record", 0, budget=1_000_000)
        assert failed and value == layout["err_reu"] and fixture_image_matches(machine, occupied)

        damaged = bytearray(b"".join(pages))
        damaged[-25] ^= 0x80
        park_test_packet(machine, first, bytes(damaged))
        machine.load(LOAN_END, b"\xa7" * len(occupied))
        _, failed, _ = machine.call("restore_ordinal_callable_parse", 0, budget=1_000_000)
        assert failed and fixture_image_matches(machine, b"\xa7" * len(occupied))
        assert machine.read(layout["record_stock_loaded"], 1) == b"\0"
        print(f"Callable qualifier handback restored {len(occupied)} bytes from {len(pages)} checked "
              f"pages in {cycles:,} cycles. The native qualifier uses {len(qualifier_wire)} packed bytes "
              f"with a separate {len(record_packet)}-byte Record materializer packet. "
              f"Two native Record materializations and handbacks took {warm_costs} cycles.")
    finally:
        machine.close()


def fixture_image_matches(machine, source):
    # This Peddle fixture exposes the REU registers and mirrors in
    # $DF00..$DF0F to the monitor. These are always worker padding.
    gap = 0xDF00 - LOAN_END
    return (machine.read(LOAN_END, gap) == source[:gap]
            and machine.read(0xDF10, len(source) - gap - 16) == source[gap + 16:])


def verify_warm_qualification(machine, stage, acme, occupied):
    layout = machine.symbols
    origin = 0x6600
    fields = [("msg", STRING, 3, 0), ("words", WORDS, 2, 7), ("flag", 0)]
    root = b"\1" + record_schema("cell", fields, extended=True)
    payload = b"\1\0" + name_bytes("cell") + pack("<HH", 12, len(root)) + root
    machine.load(origin, payload)
    for name, value in (
        ("m_unit", name_bytes("module")), ("ident", name_bytes("cell")),
        ("record_import_declaration_floor", b"\x10"), ("record_import_field_floor", b"\xa0"),
        ("declaration_count", b"\0"), ("record_field_count", b"\0"),
        ("qualified_declaration_open", b"\0"), ("qualified_import_gate", b"\0"),
    ):
        machine.put(name, value)

    entry = 0x3200
    names = ("record_annex_source", "record_schema_other", "m_unit", "record_annex_name", "ident",
             "record_annex_signed", "record_annex_code_page", "lookup_record_annex",
             "materialize_qualified_root", "magic", "object_record_aggregate")
    code, _ = assemble_phase(stage, "ordinal-callable-warm-qualify", {name: layout[name] for name in names}, f"""
* = ${entry:04x}
    lda #<${origin:04x}
    sta record_annex_source
    lda #>${origin:04x}
    sta record_annex_source+1
    sta record_annex_code_page
    lda #<m_unit
    sta record_schema_other
    lda #>m_unit
    sta record_schema_other+1
    lda #<ident
    sta record_annex_name
    lda #>ident
    sta record_annex_name+1
    lda #1
    sta record_annex_signed
    lda #object_record_aggregate
    sta magic+2
    lda #{len(payload)}
    ldx #0
    jsr lookup_record_annex
    bcs +
    jmp materialize_qualified_root
+   rts
""", acme)
    machine.load(entry, code)
    machine.put("fetch_qualified_schema", b"\x4c" + pack("<H", entry))
    costs = []
    for _ in range(2):
        value, failed, cycles = machine.call("import_qualified_record", 0, budget=1_000_000)
        assert not failed and value == 0x0F0B, (value, failed)
        assert fixture_image_matches(machine, occupied)
        costs.append(cycles)
    return costs


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-callable-qualifier-") as temporary:
        folder = Path(temporary)
        copytree(args.products / "stage" / "standalone" / "src", folder / "src")
        library = build_banked_peddle(folder, args.peddle, aperture=(0xD000, 0xE000), streaming_reu=True)
        verify(args.products, folder, library, args.acme)


if __name__ == "__main__":
    main()
