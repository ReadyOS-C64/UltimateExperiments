"""Exercise generated Succ and Pred against the signed ordinal Run guard."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack, unpack
from tempfile import TemporaryDirectory

from ordinal_callable_signed_emit import assemble, definitions, read_symbols
from schema_probe import Machine, ROOT, build_peddle


HERE = Path(__file__).resolve().parent
DESCRIPTOR = 2


def fixture(folder, layout):
    symbols = {name: layout[name] for name in (
        "aux", "ptr", "last_error", "type_byte", "type_word", "emit_type", "object",
        "object_ordinal_guard", "rel_ordinal_guard", "err_ordinal_range",
        "term_low", "term_high", "emit_term_index",
        "expression_type", "expression_depth", "value", "err_syntax",
        "cursor", "source_read", "lookup_index", "signature_type_mask", "var_string", "var_external",
    )}
    symbols |= {"ordinal_buffer": 0xDA00, "ordinal_lower": 1, "term_ordinal_step": 0xF5,
                "ordinal_assignment_owner": 0xDB00, "ordinal_step_shapes": 1,
                "ordinal_locals_parse_storage": 1, "ordinal_local_storage": symbols["var_external"],
                "ordinal_decl_refs": 0xDB10, "ordinal_var_refs": 0xDB20, "routine_local_types": 0xDB30,
                "routine_local_record_first": 0xDB40, "var_kinds": 0xDB50, "ordinal_callable_rows": 0xDB60}
    image, entries = assemble(folder, "step",
        definitions(symbols) + f"""
* = $7000
!source "{HERE / 'ordinal-step-emit.asm'}"
!source "{HERE / 'ordinal-step-parse.asm'}"
!source "{HERE / 'ordinal-guard-run.asm'}"
put_word:
    jsr put
    lda #0
put:
    sta object,y
    iny
emit_ordinal_open_data:
emit_ordinal_close_data:
    rts
record_operand:
    sta relocation_kind
    sty relocation_offset
    rts
require_control_version:
    sta version
    rts
runtime_value_error:
    sta last_error
    rts
emit_group_operand:
    lda #$20
    jsr put
    lda #<evaluate_operand
    jsr put
    lda #>evaluate_operand
    jsr put
    ldx #17
    stx emit_term_index
    rts
evaluate_operand:
    inc evaluations
    lda #1
    ldx #1
    rts

parse_fixture:
    stx .direction+1
    tsx
    stx parser_frame
.direction:
    ldx #0
    jmp parse_ordinal_step_operand
ordinal_scalar_width:
    lda ordinal_buffer,y
    cmp #3
    beq .word
    lda #type_byte
    rts
.word:
    lda #type_word
    rts
require_operand_type:
    cmp expression_type
    beq .matched
    cmp #type_byte
    bne syntax_at_name
    ldy expression_type
    cpy #type_word
    bne syntax_at_name
    inc widened
.matched:
    rts
enter_expression:
    inc expression_depth
    rts
bump:
    inc opening
    inc cursor
    rts
peek:
    lda named
    bne .suffix
    lda #'t'
    rts
.suffix:
    lda suffix
    rts
is_letter:
    cmp #'a'
    rts
name:
    inc named
    inc cursor
    inc source_read+2
    rts
probe_pointer_call_suffix:
    inc cursor
    lda #')'
    clc
    rts
lookup_parameter:
    lda #1
    bne match_shape
lookup_routine_local:
    lda #2
    bne match_shape
lookup_unit_variable:
    lda #3
    bne match_shape
lookup_constant:
    lda #4
    bne match_shape
lookup_routine:
    lda #5
match_shape:
    ldx #0
    stx lookup_index
    cmp selected_kind
    bne .absent
    lda selected_type
    clc
    rts
.absent:
    sec
    rts
select_ordinal_formal:
    lda formal_shape
    rts
reference_parameter_type:
    lda selected_type
compile_return_type:
    rts
parse_ordinal_flow_value:
    lda ordinal_assignment_owner
    sta child_root
    ; A nested expression can replace the shared owner scratch.
    lda #$a5
    sta ordinal_assignment_owner
parse_expression:
    inc parsed_child
    lda expression_type
    sta child_width
    rts
expect_char:
    sta closing
    rts
syntax_at_name:
    ldx parser_frame
    txs
    lda #err_syntax
    sec
    rts
parser_frame: !byte 0
widened: !byte 0
opening: !byte 0
closing: !byte 0
parsed_child: !byte 0
child_root: !byte 0
child_width: !byte 0
named: !byte 0
suffix: !byte 0
selected_kind: !byte 0
selected_type: !byte 0
formal_shape: !byte 0
evaluations: !byte 0
version: !byte 0
relocation_kind: !byte 0
relocation_offset: !byte 0
""", "acme")
    return pack("<H", 0x7000) + image, symbols | entries | {"generated": symbols["object"]}


def exercise(machine, layout, *, word, bounds, value, descending, expected, prior_error=0):
    ref = DESCRIPTOR if bounds is not None else 0
    if bounds is not None:
        machine.load(layout["ordinal_buffer"] + ref, pack("<BHH", 3, *bounds))
    else:
        bounds = (0, 0xFFFF if word else 0xFF)
    machine.put("emit_type", bytes((layout["type_word" if word else "type_byte"],)))
    machine.call("emit_ordinal_step", ref | (descending << 8))
    length = machine.api["regs"](machine.machine).y
    code = bytearray(machine.read(layout["object"], length))
    offset = machine.read(layout["relocation_offset"], 1)[0]
    assert machine.read(layout["relocation_kind"], 1) == bytes((layout["rel_ordinal_guard"],))
    assert machine.read(layout["version"], 1) == bytes((layout["object_ordinal_guard"],))
    assert code[offset - 1] == 0x20 and code[offset:offset + 2] == b"\x00\x00"
    minimum, maximum = unpack("<HH", code[offset + 2:offset + 6])
    low, high = bounds
    adjusted = (low + descending, high - (not descending))
    if adjusted[0] > 0xFFFF or adjusted[1] < 0:
        assert minimum > maximum
    else:
        assert (minimum, maximum) == adjusted
    code[offset:offset + 2] = pack("<H", layout["ordinal_guard"])
    machine.put("generated", bytes(code) + b"\x60")
    machine.put("last_error", bytes((prior_error,)))
    actual, _, _ = machine.call("generated", value)
    error = prior_error or (layout["err_ordinal_range"] if expected is None else 0)
    assert machine.read(layout["last_error"], 1) == bytes((error,))
    assert actual == (0 if expected is None or prior_error else expected), (value, descending, actual)


def exercise_group(machine, layout):
    machine.load(layout["ordinal_buffer"] + DESCRIPTOR, pack("<BHH", 3, 255, 258))
    machine.put("emit_type", bytes((layout["type_word"],)))
    machine.load(layout["term_low"] + 13, bytes((DESCRIPTOR,)))
    machine.load(layout["term_high"] + 13, b"\x01")
    machine.call("emit_ordinal_step_operand", 13 << 8)
    registers = machine.api["regs"](machine.machine)
    assert registers.x == 17
    code = bytearray(machine.read(layout["object"], registers.y))
    offset = machine.read(layout["relocation_offset"], 1)[0]
    code[offset:offset + 2] = pack("<H", layout["ordinal_guard"])
    machine.put("generated", bytes(code) + b"\x60")
    machine.put("last_error", b"\x00")
    machine.put("evaluations", b"\x00")
    assert machine.call("generated", 0)[0] == 256
    assert machine.read(layout["evaluations"], 1) == b"\x01"
    assert machine.read(layout["last_error"], 1) == b"\x00"


def exercise_parse(machine, layout):
    for ref, direction, root, desc_root, tag, width, natural, expected_width in (
        (0, 0, 0, 0, 0, "type_word", None, "type_word"),
        (0, 0, 0, 0, 0, "type_word", "type_byte", "type_byte"),
        (DESCRIPTOR, 1, 0, 0, 3, "type_word", None, "type_word"),
        (DESCRIPTOR, 0, 0, 0, 2, "type_word", None, "type_byte"),
        (DESCRIPTOR, 1, 0x37, 0x37, 1, "type_byte", None, "type_byte"),
        (DESCRIPTOR, 0, 0x38, 0x37, 1, "type_byte", None, None),
        (0, 1, 0x38, 0, 0, "type_byte", None, None),
    ):
        for name in ("widened", "opening", "closing", "parsed_child", "child_root", "child_width"):
            machine.put(name, b"\x00")
        machine.load(layout["ordinal_buffer"] + DESCRIPTOR - 1, bytes((desc_root, tag)))
        machine.put("ordinal_assignment_owner", bytes((root,)))
        machine.put("expression_type", bytes((layout[width],)))
        machine.put("expression_depth", b"\x03")
        actual, rejected, _ = machine.call("parse_fixture", ref | (direction << 8), layout.get(natural, 0))
        assert rejected == (expected_width is None)
        assert machine.read(layout["ordinal_assignment_owner"], 1) == bytes((root,))
        assert machine.read(layout["expression_type"], 1) == bytes((layout[width],))
        assert machine.read(layout["expression_depth"], 1) == b"\x03"
        if rejected:
            assert actual & 255 == layout["err_syntax"]
            assert machine.read(layout["parsed_child"], 1) == b"\x00"
        else:
            assert actual & 255 == layout["term_ordinal_step"]
            assert machine.read(layout["value"], 2) == bytes((ref, direction))
            assert machine.read(layout["opening"], 1) == b"\x01"
            assert machine.read(layout["closing"], 1) == b")"
            assert machine.read(layout["parsed_child"], 1) == b"\x01"
            assert machine.read(layout["child_root"], 1) == bytes((root,))
            assert machine.read(layout["child_width"], 1) == bytes((layout[expected_width],))
            assert machine.read(layout["widened"], 1) == bytes((width != expected_width,))


def exercise_shapes(machine, layout):
    byte, word = layout["type_byte"], layout["type_word"]
    for kind, suffix, descriptor, width in (
        (1, ")", DESCRIPTOR, 0),
        (1, ")", 0, word),
        (2, ")", DESCRIPTOR, 0),
        (3, ")", DESCRIPTOR, 0),
        (3, ")", 0, byte),
        (4, ")", DESCRIPTOR, 0),
        (5, "(", DESCRIPTOR, 0),
        (5, "(", 0, word),
        (3, "+", 0, 0),
    ):
        machine.put("named", b"\x00")
        machine.put("suffix", suffix.encode("ascii"))
        machine.put("cursor", b"\xff")
        machine.load(layout["source_read"] + 2, b"\x82")
        machine.put("selected_kind", bytes((kind,)))
        flags = layout["ordinal_local_storage"] | layout["var_string"] if kind == 2 else word
        machine.put("selected_type", bytes((flags,)))
        for name in ("formal_shape", "routine_local_record_first", "ordinal_var_refs", "ordinal_decl_refs"):
            machine.put(name, bytes((descriptor,)))
        machine.put("var_kinds", bytes((byte,)))
        machine.load(layout["ordinal_callable_rows"] + 3, bytes((descriptor,)))
        actual, _, _ = machine.call("probe_ordinal_step_shape", 0)
        assert actual & 255 == descriptor
        assert machine.api["regs"](machine.machine).y == width
        assert machine.read(layout["cursor"], 1) == b"\xff"
        assert machine.read(layout["source_read"] + 2, 1) == b"\x82"


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--peddle", type=Path, default=ROOT.parent.parent / "ZeroPageLang/third_party/peddle")
    args = cli.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-step-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        for host in ("standalone", "readyos"):
            layout = read_symbols(args.products / host / "probe.sym")
            raw, layout = fixture(folder, layout)
            machine = Machine(library, raw, layout)
            checks = (
                (False, None, 254, False, 255),
                (False, None, 255, False, None),
                (False, None, 0, True, None),
                (False, (1, 3), 1, False, 2),
                (False, (1, 3), 1, True, None),
                (False, (1, 3), 4, True, None),
                (False, (0, 0), 0, False, None),
                (False, (7, 7), 7, True, None),
                (True, (255, 258), 255, False, 256),
                (True, (255, 258), 256, True, 255),
                (True, (255, 258), 258, False, None),
                (True, (256, 258), 255, False, None),
                (True, None, 0xFFFE, False, 0xFFFF),
                (True, None, 0xFFFF, False, None),
                (True, (0xFFFF, 0xFFFF), 0xFFFF, True, None),
                (True, (0xFFFE, 0xFFFF), 0xFFFF, True, 0xFFFE),
            )
            try:
                for word, bounds, value, descending, expected in checks:
                    exercise(machine, layout, word=word, bounds=bounds, value=value,
                             descending=descending, expected=expected)
                exercise(machine, layout, word=True, bounds=(255, 258), value=256,
                         descending=False, expected=257, prior_error=0x17)
                exercise_group(machine, layout)
                exercise_parse(machine, layout)
                exercise_shapes(machine, layout)
            finally:
                machine.close()
            print(f"{host} passed {len(checks) + 2} generated ordinal-step checks and 16 Parse checks.")


if __name__ == "__main__":
    main()
