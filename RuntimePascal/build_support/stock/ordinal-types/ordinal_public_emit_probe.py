"""Check ordinal lane lowering and trailer writes with the native workers."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from counted_step_stock_probe import build_banked_peddle
from ordinal_callable_signed_emit import assemble, definitions, read_symbols
from ordinal_public_emit_stock import PUBLISH_RAM, build_ordinal_publish_stock
from pack_boot import rolling_sum
from phase_codec import unpack_stream_block
from schema_probe import Machine, ROOT


def verify(folder, images, stage, library):
    layout = build_ordinal_publish_stock(images / "probe.sym", folder)
    work = folder / "ordinal-publish"
    prepare = (work / "ordinal-public-prepare.bin").read_bytes()
    writer = (work / "ordinal-public-emit.bin").read_bytes()
    machine = Machine(library, pack("<H", PUBLISH_RAM) + prepare, layout)
    try:
        machine.load(0x0330, bytes.fromhex("a2 3f 86 00 85 01 60"))
        machine.symbols["set_fixture_port"] = 0x0330
        machine.call("set_fixture_port", 0x34)
        byte_range = bytes((5, 0, 2, 1, 0, 9, 0))
        word_range = bytes((5, 0, 3, 0, 1, 44, 1))
        arena = byte_range + word_range
        machine.put("ordinal_buffer", arena)
        machine.put("ordinal_descriptor_count", bytes((len(arena),)))
        machine.put("m_exports", b"\x03")
        machine.put("m_imports", b"\x02")
        machine.put("ordinal_callable_rows", bytes((2, 0, 0, 9, 0, 0, 0, 0, 9, 2, 0, 0)))
        machine.put("ordinal_publish_lane_refs", b"\xa6" * 128)
        machine.load(layout["ordinal_publish_lane_refs"] + 0x40, bytes((0, 0, 0, 0, 2, 0, 9, 0)))
        exports = layout["exports"] + 8
        original = (6, 2, 11)
        for index, marker in enumerate(original):
            machine.load(exports + index * 10, bytes((marker,)))
        for _ in range(2):
            machine.call("ordinal_publish_promote_entry", 0)
            marker = layout["typed_body_marker"]
            assert tuple(machine.read(exports + index * 10, 1)[0] for index in range(3)) == (
                marker, original[1], marker + 8,
            )
            assert machine.read(layout["header_low"], 3)[::2] == b"\x02\x21"
            assert machine.read(layout["header_high"], 3)[::2] == b"\x20\x30"
            assert machine.read(layout["body_argument_words"], 3)[::2] == b"\x01\x02"

        machine.call("ordinal_publish_lanes_entry", 0)
        lanes = machine.read(layout["ordinal_annex_lanes"], 128)
        assert {index: width for index, width in enumerate(lanes) if width} == {
            0: 0x81, 3: 0x82, 8: 0x82, 9: 0x81, 0x44: 0x81, 0x46: 0x82,
        }
        machine.load(PUBLISH_RAM, writer)
        expected = bytes((2, 6, 5)) + byte_range[2:] + bytes((5,)) + word_range[2:]
        expected += bytes((0, 1, 3, 2, 8, 2, 9, 1, 0x44, 1, 0x46, 2))
        masks = bytes((9, 0, 3, 0, 5))
        trailer = expected + masks + b"\x01" + pack("<H", len(expected) + len(masks))
        for cursor, initializer, fails in ((0xFA, 12, False), (0x1FF-len(trailer)-12, 12, False),
                                           (0x1FF-len(trailer)-12, 13, True)):
            original_object = b"\x91" * 512
            machine.put("object", original_object)
            machine.put("array_image_length", pack("<H", initializer))
            machine.put("code_page", bytes((cursor >> 8,)))
            machine.load(layout["put_byte"] + 2, bytes(((layout["object"] + cursor) >> 8,)))
            machine.load(layout["magic"] + 2, b"\x79")
            machine.put("ptr", b"\x44\x85\x20\x9d")
            _, failed, _ = machine.call("ordinal_publish_append_entry", 1, cursor & 0xFF)
            assert failed == fails
            assert machine.read(layout["ptr"], 4) == b"\x44\x85\x20\x9d"
            if failed:
                assert machine.read(layout["object"], 512) == original_object
                assert machine.read(layout["magic"] + 2, 1) == b"\x79"
            else:
                end = cursor + len(trailer)
                assert machine.read(layout["object"], 512) == original_object[:cursor] + trailer + original_object[end:]
                assert machine.read(layout["magic"] + 2, 1) == bytes((layout["object_ordinal_types"],))
                assert machine.read(layout["code_page"], 1) == bytes((end >> 8,))
        verify_control(machine, folder, images, stage / "src", layout, trailer)
    finally:
        machine.close()
    verify_public_headers(stage, library)


def verify_public_headers(stage, library):
    layout = read_symbols(stage / "ordinal-parse-worker.sym")
    assert layout["ordinal_public_headers"]
    stock = (stage / "ordinal-parse-stock.bin").read_bytes()
    blocks = 3 if layout["hosted"] else 1
    extent = 256 * blocks
    machine = Machine(library, b"\x00\x20\x60", layout)
    try:
        for position in range(0, len(stock), extent):
            packet = stock[position:position + extent]
            assert len(packet) == extent and rolling_sum(packet) == (0, 0)
            cursor = 0
            while cursor + 2 < extent - 2 and packet[cursor + 1]:
                address = int.from_bytes(packet[cursor:cursor + 2], "little")
                data, cursor = unpack_stream_block(packet, cursor + 2)
                gateway = layout.get("ordinal_public_term_gateway")
                if gateway is None and layout["hosted"]:
                    gateway = layout.get("call_extended_ordinal_parse")
                if address == gateway:
                    assert 0xFEE0 <= address < address + len(data) <= 0xFF00
                else:
                    assert 0xD000 <= address < address + len(data) <= 0xE000
                machine.load(address, bytes(data))
        machine.load(0x0330, bytes.fromhex("a2 3f 86 00 85 01 60"))
        machine.symbols["set_fixture_port"] = 0x0330
        machine.call("set_fixture_port", 0x34)
        machine.put("lookup_named_declaration", b"\x38\x60")  # no duplicate name
        machine.put("syntax_at_name", bytes((0xA9, 1, 0x8D, 0x3F, 0x03,
                                              0xA9, layout["err_syntax"], 0x38, 0x60)))
        machine.put("ordinal_buffer", bytes((5, 0, 2, 1, 0, 9, 0, 5, 0, 2, 1, 0, 20, 0)))
        machine.put("ordinal_header_refs", b"\x02\0\0\0")
        machine.put("m_exports", b"\0")
        machine.call("read_public_scalar_header", 0)
        assert machine.read(layout["ordinal_callable_rows"], 4) == b"\x02\0\0\0"
        machine.call("record_ordinal_callable_header", 6)
        assert machine.read(layout["body_types"], 1) == b"\x06"
        assert machine.read(0x033F, 1) == b"\0"
        machine.put("ordinal_header_refs", b"\x09\0\0\0")
        value, failed, _ = machine.call("record_ordinal_callable_header", 6)
        assert failed and value & 255 == layout["err_syntax"] and machine.read(0x033F, 1) == b"\1"

        machine.put("ordinal_header_refs", bytes(4))
        machine.put("m_exports", b"\1")
        machine.call("read_public_scalar_header", 0)
        assert machine.read(layout["ordinal_callable_seen"] + 1, 1) == b"\1"
        machine.put("ordinal_header_refs", b"\x02\0\0\0")
        machine.load(0x033F, b"\0")
        value, failed, _ = machine.call("record_ordinal_callable_header", 0x106)
        assert failed and value & 255 == layout["err_syntax"] and machine.read(0x033F, 1) == b"\1"
    finally:
        machine.close()


def mock_services(folder, host, native):
    """Use the native decoder and immediate physical DMA in the CPU fixture."""
    names = ("ptr", "aux", "declaration_names", "load_stage")
    constants = {name: host[name] for name in names}
    constants.update(dma_c64=0x3200, dma_reu=0x3202, dma_len=0x3205,
                     ordinal_stock_bank=0x3207 if host["hosted"] else 4)
    unpack = (native / "compilerunpack.asm").read_text().split("unpack_staged_block:\n", 1)[1]
    code, symbols = assemble(folder, "ordinal-public-control-fixture", definitions(constants) + f"""
* = $2000
set_fixture_port:
    ldx #$3f
    stx $00
    sta $01
    rts
read_fixture_port:
    lda $01
    ldx #0
    rts
source_reu_setup:
    sta dma_reu+1
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    sta dma_len+1
    rts
dma_zero_reu:
    lda #<.zero
    sta dma_c64
    lda #>.zero
    sta dma_c64+1
    lda #$80
    sta $df0a
    lda #$90
    jsr dma
    lda #0
    sta $df0a
    rts
.zero:
    !byte 0
dma:
    ora #$10
    pha
    stx .x+1
    ldx #6
-   lda dma_c64,x
    sta $df02,x
    dex
    bpl -
    pla
    sta $df01
.x:
    ldx #0
    rts
!source "{native / 'checksumseedloop.asm'}"
!source "{native / 'checkstagedseed.asm'}"
!source "{native / 'unpack.asm'}"
!zone unpack_staged
unpack_staged_block:
{unpack}
""", "acme")
    return code, constants | symbols


def verify_control(machine, folder, images, native, layout, trailer):
    host = read_symbols(images / "probe.sym")
    services, marks = mock_services(folder, host, native)
    entries = read_symbols(folder / "probe.ordinal-publish-entries")
    mock_names = {"set_fixture_port", "read_fixture_port", "dma_c64", "dma_reu", "dma_len",
                  "ordinal_stock_bank", "source_reu_setup", "dma", "checksum_through_page",
                  "unpack_staged_block", "dma_zero_reu"}
    service_marks = {name: marks[name] for name in mock_names}
    constants = {name: host[name] for name in ("hosted", "object_public_array", "emit_control_abi",
                                              "schema_initializer_tail", "append_array_initial",
                                              "magic", "object_record_annex", "err_reu", "err_limit")}
    constants.update({name: layout[name] for name in ("m_exports", "m_imports")})
    constants.update(entries | service_marks | {"stock_rpopub_page": 0x14})
    origin = 0xE000
    control = Path(__file__).with_name("ordinal-public-emit-control.asm").resolve()
    source = f"""
* = ${origin:x}
!source "{control}"
"""
    program, controls = assemble(folder, "ordinal-public-control",
                                 definitions(dict(constants, ordinal_public_imports_enabled=1)) + source, "acme")
    assert len(program) <= 288, len(program)
    machine.load(origin, program)
    machine.load(0x2000, services)
    machine.symbols.update(constants | controls)
    machine.call("set_fixture_port", 0x35)
    if host["hosted"]:
        machine.put("ordinal_stock_bank", b"\x04")
    machine.put("emit_control_abi", b"\x00")
    machine.put("ordinal_source_shadow", bytes((0xA6,)) * 512)
    record_page = (host["append_array_initial"] >> 8) + 1
    machine.load(host["schema_initializer_tail"] + 2, bytes((record_page,)))

    packet = (folder / "probe.ordinal-publish").read_bytes()

    def stock(contents):
        machine.load(0x3400, contents)
        machine.put("dma_c64", pack("<H", 0x3400))
        machine.put("dma_reu", pack("<HB", 0x1400, 4))
        machine.put("dma_len", pack("<H", len(contents)))
        machine.call("dma", 0x90)

    damaged = bytearray(packet)
    damaged[0] ^= 0x80
    stock(bytes(damaged))
    value, failed, _ = machine.call("prepare_public_ordinal_candidate", 7)
    assert failed and value & 255 == host["err_reu"]
    assert machine.read(host["emit_control_abi"], 1) == b"\0"
    assert machine.call("read_fixture_port", 0)[0] == 0x35

    stock(packet)
    value, failed, _ = machine.call("prepare_public_ordinal_candidate", 7)
    assert not failed and value & 255 == host["object_public_array"]
    assert machine.read(host["emit_control_abi"], 1) == b"\x80"
    assert machine.call("read_fixture_port", 0)[0] == 0x35

    cursor = 0xFC
    machine.put("array_image_length", b"\0\0")
    machine.load(host["magic"] + 2, bytes((host["object_record_annex"],)))
    machine.put("code_page", b"\0")
    machine.load(host["put_byte"] + 2, bytes((host["object"] >> 8,)))
    _, failed, _ = machine.call("append_public_ordinal_candidate", 0, cursor)
    assert not failed and machine.read(host["object"] + cursor, len(trailer)) == trailer
    assert machine.call("read_fixture_port", 0)[0] == 0x35
    assert machine.read(layout["ordinal_source_shadow"], 512) == bytes((0xA6,)) * 512
    plain = trailer[:-3] + b"\0" + trailer[-2:]
    machine.load(host["magic"] + 2, bytes((host["object_public_array"],)))
    machine.load(host["schema_initializer_tail"] + 2, bytes((record_page - 1,)))
    machine.put("code_page", b"\0")
    machine.load(host["put_byte"] + 2, bytes((host["object"] >> 8,)))
    _, failed, _ = machine.call("append_public_ordinal_candidate", 0, cursor)
    assert not failed and machine.read(host["object"] + cursor, len(plain)) == plain
    provider_only, controls = assemble(folder, "ordinal-public-provider-only",
                                       definitions(constants) + source, "acme")
    machine.load(origin, provider_only)
    machine.symbols.update(controls)
    machine.put("ordinal_callable_rows", bytes(12))
    machine.put("emit_control_abi", b"\0")
    value, failed, _ = machine.call("prepare_public_ordinal_candidate", 7)
    assert not failed and value & 255 == 7
    assert machine.read(host["emit_control_abi"], 1) == b"\0"
    verify_sidecar(machine, folder, constants)
    verify_consumer_calls(machine, folder, host, entries, service_marks)


def verify_sidecar(machine, folder, constants):
    origin = 0xE200
    store = Path(__file__).with_name("ordinal-public-compiler-lanes.asm").resolve()
    constants = dict(constants, ordinal_import_row=0x3210, ordinal_qualifier_calls=0x3220,
                     ordinal_qualifier_error=0x3221, ordinal_qualify_worker=0xE300,
                     ordinal_public_alias_rows=1, max_imports=13)
    code, symbols = assemble(folder, "ordinal-public-compiler-lanes", definitions(constants) + f"""
* = ${origin:x}
!source "{store}"
* = ordinal_qualify_worker
    inc ordinal_qualifier_calls
    lda ordinal_qualifier_error
    beq +
    sec
    rts
+   lda #9
    sta ordinal_import_row
    lda #0
    sta ordinal_import_row+1
    sta ordinal_import_row+2
    sta ordinal_import_row+3
    clc
    rts
""", "acme")
    machine.load(origin, code)
    machine.symbols.update(constants | symbols)
    machine.call("reset_ordinal_compiler_lanes", 0)
    for marker, value in ((4, b"\x02\x00\x09\x02"), (8, bytes(4)), (128, b"\x09\x02\0\0")):
        _, missing, _ = machine.call("read_ordinal_compiler_lanes", marker)
        assert missing
        machine.put("ordinal_import_row", value)
        _, rejected, _ = machine.call("save_ordinal_compiler_lanes", marker)
        assert not rejected
    for marker in (0, 1, 131, 132):
        _, rejected, _ = machine.call("save_ordinal_compiler_lanes", marker)
        assert rejected
    for marker, value in ((128, b"\x09\x02\0\0"), (8, bytes(4)), (4, b"\x02\x00\x09\x02")):
        _, missing, _ = machine.call("read_ordinal_compiler_lanes", marker)
        assert not missing
        assert machine.read(constants["ordinal_import_row"], 4) == value
    for index, marker in ((0, 4), (12, 128)):
        _, failed, _ = machine.call("save_ordinal_alias_gate", (marker << 8) | index)
        assert not failed
    machine.call("reset_ordinal_compiler_lanes", 0)
    for marker in (4, 8, 128):
        _, missing, _ = machine.call("read_ordinal_compiler_lanes", marker)
        assert missing
    for index, marker in ((0, 4), (12, 128)):
        value, failed, _ = machine.call("read_ordinal_alias_gate", index)
        assert not failed and value & 255 == marker
    for _ in range(2):
        machine.put("ordinal_import_row", b"\xff" * 4)
        value, rejected, _ = machine.call("qualify_ordinal_compiler_lanes", 12)
        assert value & 255 == 12 and not rejected
        assert machine.read(constants["ordinal_import_row"], 4) == b"\x09\0\0\0"
        assert machine.read(constants["ordinal_qualifier_calls"], 1) == b"\1"
    machine.put("ordinal_qualifier_error", b"\x1a")
    value, rejected, _ = machine.call("qualify_ordinal_compiler_lanes", 16)
    assert value & 255 == 0x1A and rejected
    _, missing, _ = machine.call("read_ordinal_compiler_lanes", 16)
    assert missing


def verify_consumer_calls(machine, folder, host, entries, services):
    names = (
        "err_reu", "err_syntax", "expression_depth", "compile_arg_words", "max_args", "max_bodies",
        "max_imports", "expression_type", "subscript_promotion", "type_word", "term_attributes",
        "term_arity_mask", "term_kind", "term_local", "term_external", "term_high", "term_low",
        "decoded_call_key", "typed_body_marker", "hosted", "max_expression_depth", "validation_work",
    )
    constants = {name: host[name] for name in names}
    constants.update(entries | services)
    constants.update(ordinal_buffer=0xDA00, ordinal_import_row=host["validation_work"],
                     ordinal_import_gate_by_depth=host["validation_work"]+6,
                     qualifier_visits=0x3230, fixture_width=0x3231, fixture_promotion=0x3232)
    here = Path(__file__).resolve().parent
    source = definitions(constants) + f"""
* = $2300
qualify_public_ordinal:
    inc qualifier_visits
    ldx #0
    cmp #4
    bne .no_actuals
    ldx #2
.no_actuals:
    stx ordinal_import_row
    lda #0
    sta ordinal_import_row+1
    stx ordinal_import_row+2
    stx ordinal_import_row+3
    clc
    rts
unpack_call_key:
    sta decoded_call_key+16
    rts
enter_expression:
    inc expression_depth
    rts
typed_scalar_argument:
    lda expression_type
    sta fixture_width
    lda subscript_promotion
    sta fixture_promotion
    rts
abort:
    sec
    rts
ordinal_compiler_scoped = ordinal_public_call_control
!source "{here / 'ordinal-public-typed-arguments.asm'}"
* = $E000
!source "{here / 'ordinal-public-call-control.asm'}"
!source "{here / 'ordinal-public-compiler-lanes.asm'}"
!source "{here / 'ordinal-public-enter-parse.asm'}"
!source "{here / 'ordinal-public-compiler-common.asm'}"
"""
    code, symbols = assemble(folder, "ordinal-public-consumer-calls", source, "acme")
    machine.load(0x2300, code)
    machine.symbols.update(constants | symbols)
    machine.call("set_fixture_port", 0x35)
    machine.put("expression_depth", b"\0")
    machine.put("compile_arg_words", b"\1\1")
    machine.put("ordinal_buffer", bytes((5, 0, 2, 1, 0, 9, 0)))
    machine.put("subscript_promotion", b"\0")
    machine.put("expression_type", b"\1")
    _, failed, _ = machine.call("enter_public_ordinal_arguments", 4 << 8)
    assert not failed and machine.read(symbols["ordinal_import_gate_by_depth"], 1) == b"\4"
    machine.call("parse_public_ordinal_actual", 0)
    assert machine.read(constants["fixture_width"], 2) == b"\2\1"
    assert machine.read(host["subscript_promotion"], 1) == b"\0"
    _, failed, _ = machine.call("enter_public_ordinal_arguments", 8 << 8)
    assert not failed and machine.read(symbols["ordinal_import_gate_by_depth"], 2) == b"\4\0"
    machine.put("expression_type", b"\1")
    machine.call("parse_public_ordinal_actual", 0)
    assert machine.read(constants["fixture_width"], 2) == b"\1\0"
    machine.put("expression_depth", b"\0")
    machine.call("enter_public_ordinal_arguments", 4 << 8)
    assert machine.read(constants["qualifier_visits"], 1) == b"\2"

    term = 7
    machine.load(host["term_kind"] + term, bytes((host["term_external"],)))
    machine.load(host["term_attributes"] + term, b"\3")
    machine.load(host["term_low"] + term, b"\4")
    for remaining, reference in ((3, 2), (2, 0), (1, 2)):
        value, failed, _ = machine.call("ordinal_public_call_control", (5 << 8) | term, remaining)
        assert not failed and value & 255 == reference
    value, failed, _ = machine.call("ordinal_public_call_control", (6 << 8) | term)
    assert not failed and value & 255 == 2
    machine.call("ordinal_public_call_control", 7 << 8)
    for index, marker in ((0, 4), (1, 8), (12, 4)):
        _, failed, _ = machine.call("ordinal_public_call_control", (3 << 8) | marker, index)
        assert not failed
    refs = constants["ordinal_publish_lane_refs"] + 0x40
    assert machine.read(refs, 52) == b"\2\0\2\2" + bytes(44) + b"\2\0\2\2"
    machine.call("ordinal_public_call_control", 7 << 8)
    assert machine.read(refs, 52) == bytes(52)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("--stages", type=Path, help="directory containing stage-standalone and stage-readyos")
    parser.add_argument("--peddle", type=Path, default=ROOT.parents[1] / "ZeroPageLang/third_party/peddle")
    options = parser.parse_args()
    stages = (options.stages or options.products).resolve()
    with TemporaryDirectory(prefix="rp-public-ordinal-emit-") as directory:
        folder = Path(directory)
        library = build_banked_peddle(folder, options.peddle, aperture=(0xD000, 0xE000))
        for host in ("standalone", "readyos"):
            verify(folder / host, options.products / host, stages / f"stage-{host}", library)
            print(f"{host} checked public headers, typed consumer lanes, boundary fit, rollback and stock loads.")


if __name__ == "__main__":
    main()
