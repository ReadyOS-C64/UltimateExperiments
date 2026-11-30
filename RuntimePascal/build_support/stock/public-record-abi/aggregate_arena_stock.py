"""Check out the signed compiler's shared Record row and pointer overlay."""

from os import environ
from pathlib import Path
from subprocess import run

import aggregate_field_assignment_stock
from aggregate_fields import replace_once


HERE = Path(__file__).resolve().parent

ENTRIES = """native_record_string_expressions = 1
record_string_expression_ram = asm_bounded_worker_ram
try_record_string_operand = record_string_expression_ram
parse_record_string_assignment = record_string_expression_ram+3
probe_record_string_operand = record_string_expression_ram+6
record_string_expression_emit = $e580
select_record_string_operand = $e5c0
term_record_string_source = $f7
term_record_string_actual = $f6
bounded_parse_record_string_probe = $f0
record_arena_packet_ram = record_string_expression_ram
record_arena_compiler_ram = asm_bounded_stock_stage-$15
record_arena_pointer_kind = record_arena_compiler_ram+3
record_arena_pointer_mode = record_arena_pointer_kind+1
validate_arena_record_owner = record_arena_compiler_ram+$50
compile_scalar_frame_record_store = record_arena_compiler_ram+$88
append_checked_frame_record_index = record_arena_compiler_ram+$96
record_formal_owner_tag = local_stack_tag|$20
bounded_parse_record_result_field = $f2
bounded_parse_record_formal_field = $f3
record_field_copy_stock_pages = 3
record_arena_packet_pages = 4
record_arena_stock_pages = record_arena_packet_pages+record_field_copy_stock_pages
record_arena_stage_ram = asm_bounded_stock_stage
bounded_parse_record_row = $f4
bounded_parse_record_pointer = $f5
""" + aggregate_field_assignment_stock.ENTRIES


def configure(stage, readyos):
    src = stage / "src"
    for name, old in (("arrayoperand.asm" if readyos else "namedvariable.asm", "jmp "),
                      ("arrayparse.asm", "jsr ")):
        path = src / name
        path.write_text(replace_once(path.read_text(), old + "record_array_access\n",
                                    old + "record_arena_row_gate\n"))
    if readyos:
        path = src / "rowrecordcopy.asm"
        path.write_text(replace_once(path.read_text(), "select_record_array_store = record_array_access\n",
                                     "select_record_array_store = record_arena_row_gate\n"))
    pointer = src / "recordpointerparse.asm"
    text = pointer.read_text()
    start = text.index("parse_resolved_record_access:\n")
    end = text.index("    jmp prepare_pointer_operand\n", start) + len("    jmp prepare_pointer_operand\n")
    pointer.write_text(text[:start] + """parse_resolved_record_access:
    sta record_arena_pointer_kind
    pla
    sta record_arena_pointer_mode
    lda #bounded_parse_record_pointer
    jmp bounded_actual_veneer
!if hosted {
    !if * <> record_arena_row_gate { !error "Record row gate moved" }
} else {
record_arena_row_gate:
}
    sta literal_type
    stx array_reference_id
    lda #bounded_parse_record_row
    jmp bounded_actual_veneer
    !fill parse_resolved_record_access+29-*,0
""" + text[end:])
    actual = stage / "native-bounded-actual.asm"
    text = replace_once(actual.read_text(), "    cmp #bounded_parse_frame_record_read\n    bcc .ordinary_mode\n",
                        "    cmp #bounded_parse_record_field_copy\n    bcc .ordinary_mode\n")
    if not readyos:
        text = replace_once(text, "} else {\n    lda #signature_array", """    jmp mount_record_arena_compiler
} else {
    lda #signature_array""")
    actual.write_text(text)

    if readyos:
        reader = stage / "native-bounded-stock-read.asm"
        text = replace_once(reader.read_text(), "    ldy #3\n}", """    ldy #3
    jsr .part
    bcs .done
    ldy #4
    jsr .part
    bcs .done
    ldy #5
}""")
        for tail, arena in ((">aggregate_layout_packet_end", ">record_arena_packet_end"),
                            ("aggregate_layout_seal_low", "record_arena_seal_low"),
                            ("aggregate_layout_seal_high", "record_arena_seal_high")):
            field = arena.replace("record_arena_", "record_field_copy_")
            text = replace_once(text, f",{tail} }}", f",{tail},{arena},{field} }}")
        reader.write_text(text)
    else:
        configure_cold_stock(stage)
    aggregate_field_assignment_stock.configure(stage, readyos)


def configure_cold_stock(stage):
    src = stage / "src"
    main = src / "main.asm"
    text = replace_once(main.read_text(), "bounded_signature_stock_pages+fixed_array_compiler_pages\n",
                        "bounded_signature_stock_pages+fixed_array_compiler_pages+record_arena_stock_pages\n")
    text = replace_once(text, "record_loader_reu = $4fa0\n",
                        "record_loader_reu = boolean_tool_reu+boolean_tool_size\n")
    main.write_text(text)
    loader = src / "recordstockloader.asm"
    text = replace_once(loader.read_text(), "    jsr bounded_signature_stage\n",
                        "    jsr bounded_signature_stage\n    jsr .retain_record_arena\n")
    begin = text.index(".transfer_page:\n")
    end = text.index(".destination:\n", begin)
    text = text[:begin] + f'!source "{HERE / "aggregate-arena-cold-mapper.asm"}"\n' + text[end:]
    text = replace_once(text, ".page: !byte 0\n", """.park_record_arena_page:
    adc #(>record_arena_stage_ram)-(record_file_pages-record_arena_packet_pages)-1
    bne .park_page
.park_record_field_page:
    adc #(>record_field_copy_ram)-(record_file_pages-record_arena_stock_pages)-1
.park_page:
    sta .arena_byte+2
    ldy #0
-   lda load_stage,y
.arena_byte:
    sta record_arena_stage_ram,y
    iny
    bne -
    rts
.retain_record_arena:
    ; Park the checked arena packet and the raw field parser behind KERNAL.
    php
    sei
    dec $01
    lda #$90
    jsr transfer_record_arena_stock
    jsr transfer_record_publisher_bank
    inc $01
    plp
    rts
.page: !byte 0
""")
    loader.write_text(text)
    signatures = stage / "native-string-signatures.asm"
    text = signatures.read_text()
    insert = 'end_bounded_signature_worker:'
    signatures.write_text(replace_once(text, insert, f"""    !fill record_arena_mount_ram-*,0
    !source "{HERE / 'aggregate-arena-mount.asm'}"
{insert}"""))


def build_packet(stage, symbols, boot, string_emit):
    source = stage / "record-arena-compiler.asm"
    output = source.with_suffix(".bin")
    layout = source.with_suffix(".sym")
    definitions = "".join(f"{name} = ${value:x}\n" for name, value in sorted(symbols.items()))
    source.write_text(definitions + f"""* = record_string_expression_ram
!source "{HERE / 'aggregate-row-field-tags.asm'}"
!source "{HERE / 'aggregate-string-expression-parse.asm'}"
!if * > record_arena_compiler_ram {{ !error "Record string parser crosses the arena entry" }}
!fill record_arena_compiler_ram-*,0
""" + "".join(
        f'!source "{HERE / name}"\n' for name in (
            "aggregate-arena-compiler.asm",
            "aggregate-row-field-parse.asm", "aggregate-pointer-field-parse.asm",
            "aggregate-copy-variable.asm", "aggregate-field-copy-row.asm"))
        + '!if * > asm_bounded_stock_end { !error "Record arena worker crosses the Parse aperture" }\n')
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-l", layout, "-o", output, source],
        cwd=stage, check=True)
    raw = output.read_bytes()
    target = symbols["record_arena_packet_ram"]
    selector = stage / "record-string-operand-parse.asm"
    selector_image = selector.with_suffix(".bin")
    selector.write_text(definitions + f"""* = select_record_string_operand
!source "{HERE / 'aggregate-string-operand-parse.asm'}"
!if * > bounded_assignment_ram {{ !error "Record string selector crosses the assignment compiler" }}
""")
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", selector_image, selector],
        cwd=stage, check=True)
    selector_address = symbols["select_record_string_operand"]
    selector_code = selector_image.read_bytes()
    prefix = selector_address.to_bytes(2, "little") + boot["pack_block"](selector_code)
    if boot["unpack_stream_block"](prefix, 2) != (selector_code, len(prefix)):
        raise ValueError("Record string selector changes during packing")
    wire = target.to_bytes(2, "little") + boot["pack_block"](raw)
    if boot["unpack_stream_block"](wire, 2) != (raw, len(wire)):
        raise ValueError("Record arena compiler changes during packing")
    hosted = symbols["hosted"]
    preceding = string_emit if hosted else prefix
    wire = preceding + wire
    fields, field_wire = aggregate_field_assignment_stock.build_packet(stage, symbols, layout, definitions, boot)
    print(f"Record compiler uses {len(raw)} arena, {len(selector_code)} selector, and {len(fields)} "
          f"whole-field decoded bytes. Arena packet uses {len(wire)} packed bytes before its seal.")
    arena_pages = symbols["record_arena_packet_pages"]
    field_pages = symbols["record_field_copy_stock_pages"]
    if hosted:
        arena = boot["checked_header"](wire + bytes(2), arena_pages * 256, 0)
        return arena + boot["checked_header"](prefix + field_wire + bytes(2), field_pages * 256, 0)
    if symbols["record_arena_stage_ram"] + arena_pages * 256 > symbols["asm_bounded_stock_end"]:
        raise ValueError("Packed Record compiler crosses the Assembly worker aperture")
    decoded, end = boot["unpack_stream_block"](wire, len(prefix) + 2,
        input_address=symbols["record_arena_stage_ram"], output_address=target)
    if decoded != raw or end != len(wire):
        raise ValueError("In-place Record compiler changes during packing")
    return fields.ljust(field_pages * 256, b"\0") + boot["checked_header"](wire, arena_pages * 256, 0)
