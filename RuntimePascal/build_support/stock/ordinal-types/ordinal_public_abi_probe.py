"""Exercise the checked public ordinal Link and qualifier packets in Peddle."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from ordinal_descriptor_probe import BYTE_RANGE, ENUM, WORD_RANGE, descriptor
from ordinal_public_link_stock import (
    COORDINATOR_BACKUP, COORDINATOR_ENTRIES, COORDINATOR_LIMIT,
    COORDINATOR_LOAN_PAGES, COORDINATOR_RAM,
    READYOS_MODAL_RAM, READYOS_MODAL_START, assemble_readyos_modal_scope,
    readyos_modal_gateway_padding,
)
from ordinal_signed_link_stock import HERE, bindings, build_ordinal_link_stock, symbols
from pack_boot import checked_header, rolling_sum
from phase_codec import unpack_stream_block
from schema_probe import Machine, ROOT, build_peddle


OBJECT = 0x6500
PROVIDER = 0x67F0
IMPORT_ROW = 0x0600
FIRST_IMPORT = 0x70
PREFIX = bytes(0xF0)
PRIOR_POINTERS = pack("<HH", 0x79C8, 0x7190)


def annex(rows, lanes):
    return (bytes((len(rows), len(lanes)))
            + b"".join(bytes((len(row),)) + row for row in rows)
            + b"".join(bytes(pair) for pair in lanes))


def load_stock(machine, products, phase):
    packet = (products / f"probe.ordinal-{phase}").read_bytes()
    assert rolling_sum(packet) == (0, 0)
    decoded, end = unpack_stream_block(packet, 2)
    assert not any(packet[end:-2])
    machine.load(int.from_bytes(packet[:2], "little"), bytes(decoded))


def check_link(machine, layout):
    shade = descriptor(ENUM, 0, 1, "palette", "shade", ("light", "dark"))
    level = descriptor(WORD_RANGE, 0x100, 0x106)
    directory = annex((shade, level), ((1, 1), (3, 2), (0x40, 1)))
    mask = bytes((0b1010, 0b0001))

    machine.put("m_exports", b"\1")
    machine.put("m_imports", b"\1")
    machine.put("object_code_page", bytes((OBJECT >> 8,)))
    machine.load(layout["exports"] + 8, b"\x04")
    machine.load(layout["meta"] + FIRST_IMPORT, b"\x08")
    # Stand in for the native typed walker's previously validated groups.
    # The export has (word, byte): word and the import has (byte): byte.
    machine.load(layout["typed_candidate_descriptor"],
                 bytes.fromhex("c0 08 d0 05 a9 02 a2 10 60 a9 21 a2 20 60"))

    def admit(payload, masks, record, version):
        extent = len(payload) + len(masks)
        data = PREFIX + payload + masks + pack("<BH", record, extent)
        machine.load(OBJECT, data)
        machine.load(layout["magic"] + 2, bytes((version,)))
        boundary, failed, _ = machine.call("ordinal_link_open_entry", len(data))
        if failed:
            return False
        assert boundary == len(PREFIX)
        machine.put("ordinal_source", PRIOR_POINTERS)
        _, failed, _ = machine.call("ordinal_link_admit_entry", 0, FIRST_IMPORT)
        assert machine.read(machine.symbols["ordinal_wire_admitted"], 1) == bytes((not failed,))
        assert machine.read(OBJECT, len(data)) == data
        return not failed

    version = layout["object_ordinal_types"]
    assert admit(directory, mask, 0, version)
    assert admit(directory, mask, 1, version + 1)
    assert admit(b"", b"", 0, version)
    assert not admit(directory, mask, 2, version)
    assert not admit(directory, bytes((0b1001, 1)), 0, version)
    assert not admit(directory, bytes((0b11010, 1)), 0, version)
    assert not admit(directory[:-1] + b"\x03", mask, 0, version)

    assert admit(directory, mask, 0, version)
    left = OBJECT + len(PREFIX)
    machine.load(PROVIDER, annex((shade,), ((3, 1),)))
    machine.put("ordinal_source", pack("<HH", left, PROVIDER))
    assert not machine.call("ordinal_link_compare_entry", 1 | 3 << 8)[1]
    assert machine.call("ordinal_link_compare_entry", 3 | 3 << 8)[1]
    assert machine.read(layout["ptr"], 4) == pack("<HH", left, PROVIDER)
    other_owner = descriptor(ENUM, 0, 1, "another", "shade", ("light", "dark"))
    machine.load(PROVIDER, annex((other_owner,), ((3, 1),)))
    assert machine.call("ordinal_link_compare_entry", 1 | 3 << 8)[1]


def check_qualification(machine, layout):
    shade = descriptor(ENUM, 0, 1, "palette", "shade", ("light", "dark"))
    height = descriptor(WORD_RANGE, 0x100, 0x106)
    wire = annex((shade, height), ((5, 1), (7, 2)))
    arena = machine.symbols["ordinal_buffer"]
    count = machine.symbols["ordinal_descriptor_count"]

    def qualify(data, gate):
        machine.load(PROVIDER, data)
        addresses = pack("<HH", PROVIDER, 0x4321)
        machine.put("ordinal_source", addresses)
        _, failed, _ = machine.call("ordinal_qualify_export_entry", gate)
        assert machine.read(layout["ptr"], 4) == addresses
        return failed, machine.read(IMPORT_ROW, 4)

    failed, row = qualify(wire, 8)
    assert not failed and row[0] == row[2] == 0 and 0 not in (row[1], row[3])
    assert row[1] != row[3]
    assert machine.read(arena + row[1], len(shade)) == shade
    assert machine.read(arena + row[3], len(height)) == height
    first_count = machine.read(count, 1)
    first_arena = machine.read(arena, first_count[0])
    assert qualify(wire, 12) == (False, bytes(4))
    assert qualify(wire, 9) == (True, bytes(4))
    assert qualify(wire, 8) == (False, row)

    byte = descriptor(BYTE_RANGE, 0, 4)
    conflicting_shade = descriptor(ENUM, 0, 1, "palette", "shade", ("red", "blue"))
    bad = annex((byte, conflicting_shade), ((4, 1), (7, 2)))
    assert qualify(bad, 8) == (True, bytes(4))
    assert machine.read(count, 1) == first_count
    assert machine.read(arena, first_count[0]) == first_arena


def check_qualified_gate_markers(library, folder):
    source = folder / "qualified-gate-markers.asm"
    image = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    source.write_text(f"""
max_modules = 8
max_exports = 4
ordinal_public_named_types = 1
err_reu = 1
ordinal_source = $fb
dma_c64 = $32
dma_reu = $34
dma_len = $37
compare_gate = $600
compare_provider_has_annex = $601
compare_prior_zp = $602
public_compare_buffer = $6800
ordinal_stock_bank = 3
ordinal_qualifier_backup = $3000
ordinal_import_row = $610
ordinal_parse_worker_ram = $d300
ordinal_parse_worker_end = $da00
hosted = 0
* = $0900
!source "{HERE / 'ordinal-public-qualifier-control.asm'}"
fetch_provider_ordinal_annex:
    lda #0
    sta compare_provider_has_annex
    clc
    rts
restore_public_link_zp:
    ldx #3
-   lda compare_prior_zp,x
    sta ordinal_source,x
    dex
    bpl -
    rts
mount_public_ordinal_qualifier = fail
ordinal_qualify_export_entry = fail
source_reu_setup = fail
dma = fail
fail:
    sec
    rts
""")
    run(["acme", "--strict-segments", "-f", "cbm", "-l", labels, "-o", image, source], check=True)
    machine = Machine(library, image.read_bytes(), symbols(labels))
    try:
        for marker, gate in ((4, 0), (8, 1), (16, 3), (20, 4), (0x80, 31), (0x90, 0), (0x97, 28)):
            assert not machine.call("qualify_public_ordinal", marker)[1]
            assert machine.read(machine.symbols["compare_gate"], 1) == bytes((gate,))
        for invalid in (0, 3, 5, 0x81, 0x84, 0x98, 0xff):
            assert machine.call("qualify_public_ordinal", invalid)[1]
    finally:
        machine.close()


def check_named_qualification(machine, layout):
    key = b"palette\0shade\0\0\0"
    shade = descriptor(ENUM, 0, 1, "palette", "shade", ("light", "dark"))
    hidden = descriptor(ENUM, 0, 1, "palette", "hidden", ("left", "right"))
    machine.load(PROVIDER, annex((shade, hidden), ((5, 1), (0x40, 2))))
    machine.put("ordinal_descriptor_count", b"\0")

    def qualify(name):
        machine.load(layout["import_name"], name)
        machine.put("ordinal_source", pack("<HH", PROVIDER, OBJECT))
        assert not machine.call("ordinal_qualify_export_entry", 0x90)[1]
        assert machine.read(layout["ptr"], 4) == pack("<HH", PROVIDER, OBJECT)
        return machine.read(IMPORT_ROW, 1)[0]

    ref = qualify(key)
    assert ref and machine.read(machine.symbols["ordinal_buffer"] + ref, len(shade)) == shade
    old_count = machine.read(machine.symbols["ordinal_descriptor_count"], 1)
    assert qualify(b"palette\0hidden\0\0") == 0
    assert qualify(b"others\0\0shade\0\0\0") == 0
    assert qualify(key) == ref
    assert machine.read(machine.symbols["ordinal_descriptor_count"], 1) == old_count


def check_record_peel(library, folder):
    source = folder / "record-peel.asm"
    image = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    source.write_text(f"""
qualified_object = ${OBJECT:04x}
record_schema_source = $02
* = $0900
record_boundary:
    sec
    jmp peel_qualified_ordinal_record
!source "{HERE / 'ordinal-public-record-peel.asm'}"
""")
    run(["acme", "--strict-segments", "-f", "cbm", "-l", labels, "-o", image, source], check=True)
    machine = Machine(library, image.read_bytes(), symbols(labels))
    try:
        for before, size in ((0x40, 5), (0x100, 0x52), (0x102, 0x80), (0x155, 0x101)):
            machine.load(OBJECT + before - 3, pack("<BH", 1, size))
            value, has_record, _ = machine.call("record_boundary", before)
            assert has_record and value == before - 3 - size
            machine.load(OBJECT + before - 3, pack("<BH", 0, size))
            assert not machine.call("record_boundary", before)[1]
    finally:
        machine.close()


def check_scope(library, folder, *, modal=False):
    asm = folder / ("modal-scope.asm" if modal else "scope.asm")
    image = asm.with_suffix(".prg")
    table = asm.with_suffix(".sym")
    dma = (ROOT / "src/resident.asm").read_text().split("\ndma:\n", 1)[1].split("\n; Fill an advancing", 1)[0]
    setup = (ROOT / "src/sourceswap.asm").read_text().split("\nsource_reu_setup:\n", 1)[1]
    setup = setup.split("\nsource_parked:", 1)[0]
    stock_bank = "$0600" if modal else "3"
    scope = "" if modal else f'!source "{HERE / "ordinal-public-link-scope.asm"}"'
    asm.write_text(bindings(COORDINATOR_ENTRIES) + f"""
hosted = {int(modal)}
ordinal_stock_bank = {stock_bank}
parser_helpers_bank = $0601
stock_rpocor_page = $0a
stock_rposcp_page = $1c
indexed_gateway_loan_ram = $1300
err_reu = $01
ordinal_coordinator_ram = ${COORDINATOR_RAM:x}
ordinal_coordinator_limit = ${COORDINATOR_LIMIT:x}
ordinal_coordinator_backup = ${COORDINATOR_BACKUP:x}
ordinal_coordinator_loan_pages = {COORDINATOR_LOAN_PAGES}
dma_c64 = $32
dma_reu = $34
dma_len = $37
* = $0900
{scope}
init_port:
    lda #$3f
    sta $00
    lda #$36
    sta $01
    rts
read_port:
    lda $01
    ldx #0
    rts
source_reu_setup:
{setup}
dma:
{dma}
checksum_through_page:
    stx .end+1
    ldy #0
    sty .rolling+1
    tya
.byte:
    clc
    adc (dma_c64),y
    tax
    clc
.rolling:
    adc #0
    sta .rolling+1
    txa
    iny
    bne .byte
    inc dma_c64+1
    ldx dma_c64+1
.end:
    cpx #0
    bcc .byte
    ora .rolling+1
    rts
fail:
    sec
    rts
finalize_candidate = fail
abort_emit = fail
max_modules = 8
ordinal_public_registry_reu = $2a00
slot_bits: !byte 1,2,4,8,16,32,64,128
module_slots: !byte 0
loaned_public_admitted: !byte 0
loaned_public_offset: !word 0
loaned_public_size: !word 0
cache_span_offset: !word 0
cache_span_length: !word 0
!source "{HERE / 'ordinal-public-registry-reu.asm'}"
""")
    run(["acme", "--strict-segments", "-f", "cbm", "-l", table, "-o", image, asm], check=True)
    machine = Machine(library, image.read_bytes(), symbols(table))
    try:
        machine.call("init_port", 0)
        original = bytes(range(256)) * COORDINATOR_LOAN_PAGES
        machine.load(COORDINATOR_RAM, original)
        bank = 4 if modal else 3

        def seed(page, data):
            machine.load(0x6000, data)
            machine.put("dma_c64", pack("<H", 0x6000))
            machine.put("dma_reu", pack("<HB", page << 8, bank))
            machine.put("dma_len", pack("<H", len(data)))
            machine.call("dma", 0x90)

        entry = "ordinal_publish_scoped"
        offset = 0x15
        if modal:
            machine.put("ordinal_stock_bank", bytes((bank,)))
            machine.put("parser_helpers_bank", b"\x02")
            layout = machine.symbols
            layout["ordinal_public_compiler_control_enabled"] = 1
            scope_packet = assemble_readyos_modal_scope(folder, layout, "acme")
            gateway = readyos_modal_gateway_padding(folder, layout, b"", "acme")
            machine.load(layout["indexed_gateway_loan_ram"], checked_header(gateway, 256, 0))
            entry = "modal_compiler"
            layout[entry] = READYOS_MODAL_START
            offset = 0x24
            machine.load(READYOS_MODAL_RAM, bytes(reversed(range(256))))
            seed(0x1C, scope_packet)

        # Publish preserves its input registers, touches the comparison
        # buffer, then sets carry to prove the scoped return preserves it.
        decoded = bytes(offset) + pack("<BHBB", 0x8D, COORDINATOR_LIMIT + 4, 0x38, 0x60)
        stock = checked_header(decoded, COORDINATOR_LIMIT - COORDINATOR_RAM, 0)
        cases = ((stock, 0x09), (b"\xff" + stock[1:], 0x01))
        if modal:
            cases += ((stock, 0x01),)
        for index, (data, expected) in enumerate(cases):
            seed(0x0A, data)
            if index == 2:
                seed(0x1C, bytes((scope_packet[0] ^ 1,)) + scope_packet[1:])
            value, carry, _ = machine.call(entry, 0x1A09, 0x2A)
            assert carry and value & 255 == expected
            if index == 0:
                if not modal:
                    assert value == 0x1A09
                assert machine.api["regs"](machine.machine).y == 0x2A
            assert machine.read(COORDINATOR_RAM, len(original)) == original
            if modal:
                assert machine.read(READYOS_MODAL_RAM, 256) == bytes(reversed(range(256)))
            assert machine.call("read_port", 0)[0] & 7 == 6
        check_registry(machine)
    finally:
        machine.close()


def check_registry(machine):
    slot = 7
    offset = 0x107
    size = 0x83
    machine.put("module_slots", bytes((1 << slot,)))
    machine.put("loaned_public_admitted", b"\1")
    machine.put("loaned_public_offset", pack("<H", offset))
    machine.put("loaned_public_size", pack("<H", size))
    assert not machine.call("commit_public_ordinal_span", slot << 8)[1]
    assert not machine.call("prepare_public_ordinal_span", slot << 8)[1]
    assert machine.read(machine.symbols["cache_span_offset"], 4) == pack("<HH", offset, size)

    machine.put("loaned_public_admitted", b"\0")
    machine.put("loaned_public_size", b"\x00\x00")
    assert machine.call("commit_public_ordinal_span", slot << 8)[1]
    assert not machine.call("prepare_public_ordinal_span", slot << 8)[1]
    assert machine.read(machine.symbols["cache_span_offset"], 4) == pack("<HH", offset, size)

    machine.put("loaned_public_admitted", b"\1")
    machine.put("loaned_public_offset", b"\xff\xff")
    assert not machine.call("commit_public_ordinal_span", slot << 8)[1]
    assert machine.call("prepare_public_ordinal_span", slot << 8)[1]
    assert not machine.call("prepare_optional_public_ordinal_span", slot << 8)[1]
    assert machine.read(machine.symbols["cache_span_offset"], 4) == bytes(4)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("--peddle", type=Path, default=ROOT.parent.parent / "ZeroPageLang/third_party/peddle")
    options = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-public-abi-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, options.peddle)
        check_scope(library, folder)
        check_scope(library, folder, modal=True)
        check_qualified_gate_markers(library, folder)
        check_record_peel(library, folder)
        print("Both scoped stock checkouts restored their CPU loans on success and corruption.")
        for host in ("standalone", "readyos"):
            products = folder / host
            products.mkdir()
            layout = products / "layout.sym"
            layout.write_text((options.products / host / "probe.sym").read_text()
                              + f"\nordinal_import_row = ${IMPORT_ROW:04x}\n"
                                "ordinal_public_named_types = $1\n")
            build_ordinal_link_stock(layout, products)
            names = symbols(layout)
            worker_layouts = (products / "ordinal-link").glob("*.sym")
            machine = Machine(library, pack("<H", 0), names | {
                name: address for table in worker_layouts for name, address in symbols(table).items()
            })
            try:
                load_stock(machine, products, "link")
                check_link(machine, names)
                load_stock(machine, products, "qualify")
                check_qualification(machine, names)
                load_stock(machine, products, "named")
                check_named_qualification(machine, names)
            finally:
                machine.close()
            print(f"{host} public ordinal packet admission, comparison and qualification passed.")


if __name__ == "__main__":
    main()
