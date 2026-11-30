"""Install the mixed Record declaration path in the checked Pascal stock."""

from pathlib import Path
from os import environ
from runpy import run_path
from shutil import copyfile
from subprocess import run

import aggregate_arena_stock
from aggregate_fields import replace_once


HERE = Path(__file__).resolve().parent


def configure(stage, readyos):
    src = stage / "src"
    layout = src / ("nestedrecord.asm" if readyos else "recordlayout.asm")
    text = layout.read_text()
    start = text.index("!zone read_record_field_type\n")
    end = text.index("; X is the exclusive" if readyos else "; Resolve each selector", start)
    text = text[:start] + '''!source "src/aggregate-native-gate.asm"
    !fill read_record_field_type+$7b-*,0

''' + text[end:]
    start = text.index("!zone packed_record_last_byte\n")
    end = text.index("record_group_child: !byte 0\n", start) + len("record_group_child: !byte 0\n")
    pad = "$0f" if readyos else "$18"  # Save room for the frame backpatch address.
    text = text[:start] + f"""!zone packed_record_last_byte
packed_record_last_byte:
    sty .identity+1
    ldy #<aggregate_record_tail_extent
    jsr bank_record_layout
.identity:
    ldy #0
    rts
    !fill packed_record_last_byte+{pad}-*,0
""" + text[end:]
    # A mixed row marker is a shape-table index, never a nominal child.
    text = replace_once(text, """.child:
    lda .field
""", """.child:
    cpy #aggregate_parse_field_marker
    bcc +
    jsr parse_aggregate_record_initializer
    jmp .delimiter
+   lda .field
""")
    layout.write_text(text)
    copyfile(HERE / "aggregate-native-gate.asm", src / "aggregate-native-gate.asm")
    frame = src / ("localrecordvalue.asm" if readyos else "recordlayout.asm")
    text = frame.read_text()
    start = text.index("!zone describe_frame_record\n")
    end = len(text) if readyos else text.index("!zone packed_record_last_byte\n", start)
    # The 80-byte ReadyOS slice precedes fixed checkout addresses.
    frame_padding = "    !fill describe_frame_record+$50-*,0\n" if readyos else ""
    frame.write_text(text[:start] + """!zone describe_frame_record
describe_frame_record:
    ldy #<aggregate_describe_record_frame
    jsr bank_record_layout
    bcc +
    jmp abort
+   rts

!zone select_record_child
select_record_child:
    cpy #aggregate_parse_field_marker
    bcs .atomic
    lda declaration_shapes,y
    sta array_lower+1
    lda declaration_shapes-1,y
    sta array_lower
    rts
.atomic:
    jmp select_owned_mixed_record_field

""" + '!source "src/aggregate-native-initializer.asm"\n' + frame_padding + text[end:])
    path = src / ("recordpathselect.asm" if readyos else "recordlayout.asm")
    path_text = replace_once(path.read_text(), """.nested:
    lda declaration_shapes,y
    sta array_lower+1
    lda declaration_shapes-1,y
    sta array_lower
    jmp .more
""", """.nested:
    jsr select_record_child
    bcc .more
    clc
    rts
""")
    path_text = replace_once(path_text, "    bne .nested\n    lda record_names,x\n",
                             "    bne .nested\n    sty record_selected_aggregate\n    lda record_names,x\n")
    path_text = replace_once(path_text, ".aggregate:\n    ldx array_reference_id\n",
                             ".aggregate:\n    lda #0\n    sta record_selected_aggregate\n    ldx array_reference_id\n")
    path.write_text(path_text)

    entries = src / "fixed-array-compiler-entries.asm"
    text = replace_once(entries.read_text(), "fixed_array_compiler_limit = $f500\n",
                        "fixed_array_compiler_limit = $f700\n")
    text = replace_once(text, "fixed_array_compiler_pages = 4\n", """fixed_array_compiler_main_pages = 4
aggregate_layout_stock_pages = 3
fixed_array_compiler_pages = fixed_array_compiler_main_pages+aggregate_layout_stock_pages
aggregate_layout_vectors_ram = $f500
aggregate_prepare_record_group = aggregate_layout_vectors_ram
aggregate_commit_record_group = aggregate_prepare_record_group+3
aggregate_record_tail_extent = aggregate_commit_record_group+3
aggregate_describe_record_frame = aggregate_record_tail_extent+3
aggregate_initializer_shape = aggregate_describe_record_frame+3
aggregate_initializer_finish = aggregate_initializer_shape+3
aggregate_field_select = aggregate_initializer_finish+3
aggregate_field_base = aggregate_field_select+3
aggregate_initializer_ram = record_schema_parse_aggregate_shapes_end
aggregate_parse_field_marker = $40
aggregate_string_field = $20
aggregate_word_array_field = $22
record_selected_aggregate = record_group_width
record_frame_compiler_ram = $eea9
record_frame_bound_entry = $ffe4
bounded_parse_frame_record_read = $f6
bounded_parse_frame_record_store = $f7
bounded_parse_frame_record_subscript = $f8
frame_record_index_bound = $d8
frame_record_index_string = 4
record_run_requested = assembly_source-1
""")
    text += aggregate_arena_stock.ENTRIES
    if readyos:
        text += """write_record_initializer_scalar = nested_record_ram+$129
write_record_initializer_byte = nested_record_ram+$143
frame_record_initial_bytes = $7234
aggregate_prepare_quoted_entry = local_record_tool_ram+$3c1
aggregate_record_bank_entry = nested_record_ram+$4a
append_mixed_record_subscript = nested_record_ram+$156
selected_record_index_origin = append_mixed_record_subscript+3
record_arena_row_gate = $b42a
"""
    else:
        text += """aggregate_prepare_quoted_entry = prepare_quoted_string_initializer
aggregate_record_bank_entry = bank_record_layout
record_arena_stock_reu = bounded_signature_stock_reu
record_arena_mount_ram = $ebdd
transfer_record_arena_stock = record_arena_mount_ram+12
transfer_record_publisher_bank = record_frame_compiler_ram+$3d
"""
    entries.write_text(text)
    configure_initializers(src, readyos)
    configure_owned_access(src, readyos)
    configure_frame_access(stage, readyos)
    if readyos:
        main = src / "main.asm"
        text = replace_once(main.read_text(),
            "bounded_compiler_split_ram = bounded_string_emit_ram+$2e0-$220*hosted",
            "bounded_compiler_split_ram = bounded_string_emit_ram+$6c")
        text = replace_once(text, "bounded_compiler_tail_ram = bounded_signature_rows+$880",
                            "bounded_compiler_tail_ram = bounded_signature_rows+$838")
        main.write_text(text)
        reader = stage / "native-bounded-stock-read.asm"
        text = replace_once(reader.read_text(), """    ldy #2
}
""", """    ldy #2
    jsr .part
    bcs .done
    ldy #3
}
""")
        for symbol, aggregate in ((">fixed_array_compiler_packet_end", ">aggregate_layout_packet_end"),
                                  ("fixed_array_compiler_seal_low", "aggregate_layout_seal_low"),
                                  ("fixed_array_compiler_seal_high", "aggregate_layout_seal_high")):
            text = replace_once(text, f"!byte {symbol} }}", f"!byte {symbol},{aggregate} }}")
        text = replace_once(text, "    sta dma_c64\n", "    sta dma_c64\n    sta record_run_requested\n")
        reader.write_text(text)
        decoder = stage / "native-string-signature-mount.asm"
        decoder.write_text(replace_once(decoder.read_text(), "    jsr unpack_staged_block\n",
                                       "    lda #3\n    jsr unpack_staged\n"))
    else:
        main = src / "main.asm"
        text = replace_once(main.read_text(), "fixed_array_compiler_pages*$100 > asm_graph_cache_end",
                            "fixed_array_compiler_pages*$100 > boolean_tool_reu")
        text = replace_once(text, "bounded_compiler_split_ram = bounded_signature_rows+$560",
                            "bounded_compiler_split_ram = bounded_signature_rows+$500")
        text = replace_once(text, "bounded_compiler_tail_ram = bounded_signature_rows+$700",
                            "bounded_compiler_tail_ram = bounded_signature_rows+$740")
        text = replace_once(text, "    bounded_signature_middle_pages = 1\n", "    bounded_signature_middle_pages = 2\n")
        text = replace_once(text, "    bounded_signature_stock_pages = 9\n", "    bounded_signature_stock_pages = 10\n")
        text = replace_once(text, "    fixed_array_compiler_cold_reu = bounded_signature_stock_reu+bounded_signature_stock_pages*$100\n",
                            """    ; This loan is used before the publisher starts exchanging the body archive.
    bounded_signature_cold_middle_reu = schema_publisher_archive_tail_reu
    bounded_signature_cold_tail_reu = bounded_signature_stock_reu+(bounded_signature_head_pages+1)*$100
    fixed_array_compiler_cold_reu = bounded_signature_cold_tail_reu+(bounded_signature_stock_pages-bounded_signature_head_pages-bounded_signature_middle_pages)*$100
""")
        marker = "bounded_signature_stock_reu = record_assignment_stock_reu+$300\n"
        text = replace_once(text, marker, marker + """record_publisher_backup_reu = bounded_signature_stock_reu+record_arena_packet_pages*$100
!if (record_arena_packet_pages+3) > bounded_signature_stock_pages {
    !error "Record arena packet and publisher backup cross spent signature stock"
}
!if record_publisher_backup_reu+$300 > asm_graph_cache_reu {
    !error "Record publisher backup crosses the Assembly graph cache"
}
""")
        main.write_text(text)
        mount = stage / "standalone-bounded-stock-mount.asm"
        for old, new in (("    lda #>(bounded_signature_stock_reu+bounded_signature_head_pages*$100)\n    ldx #bounded_signature_middle_pages\n",
                          "    lda #>bounded_signature_cold_middle_reu\n    ldx #bounded_signature_middle_pages\n"),
                         ("    lda #>(bounded_signature_stock_reu+(bounded_signature_head_pages+bounded_signature_middle_pages)*$100)\n",
                          "    lda #>bounded_signature_cold_tail_reu\n")):
            text = replace_once(mount.read_text(), old, new)
            mount.write_text(text)
        text = replace_once(mount.read_text(), """    lda #>bounded_signature_input
    sta dma_c64+1
""", "")
        text = replace_once(text, "bounded_signature_input:\n", """bounded_signature_input:
    !if >bounded_signature_input <> >bounded_signature_stage { !error "Cold Record stock header crosses its DMA page" }
""")
        text = replace_once(text, """    lda #>fixed_array_compiler_cold_reu
    ldx #fixed_array_compiler_pages
""", """    lda #>fixed_array_compiler_cold_reu
    ldx #fixed_array_compiler_main_pages
    jsr .read_block
    lda #4
    sta bounded_tail_unpack_count+1
    lda #>(fixed_array_compiler_cold_reu+fixed_array_compiler_main_pages*$100)
    ldx #aggregate_layout_stock_pages
""")
        text = replace_once(text, "bounded_signature_stage+fixed_array_compiler_pages*$100",
                            "bounded_signature_stage+fixed_array_compiler_main_pages*$100")
        start = text.index("\ndecode_bounded_compiler_block:\n")
        end = text.index("\nbounded_tail_loader:\n", start)
        text = text[:start] + """
; Run the same bank switch directly from the staged tail before copying it.
decode_bounded_compiler_block = bounded_tail_loader+bounded_tail_decode-load_stage
""" + text[end:]
        text = replace_once(text, "    jsr dma\n    php\n", "    jsr dma\nbounded_tail_decode:\n    php\n")
        text = replace_once(text, "    jsr unpack_staged_block\n",
                            "bounded_tail_unpack_count:\n    lda #1\n    jsr unpack_staged\n")
        mount.write_text(text)
    aggregate_arena_stock.configure(stage, readyos)
    ordinal = run_path(str(HERE.parent / "ordinal-types/counted_step_stock.py"))
    ordinal["configure"](stage, readyos)


def configure_initializers(src, readyos):
    driver = (HERE / "aggregate-native-initializer.asm").read_text()
    if readyos:
        driver = replace_once(driver, "prepare_quoted_string_initializer:\n", """prepare_quoted_string_initializer:
    !if * <> aggregate_prepare_quoted_entry { !error "Quoted initializer entry moved" }
""")
    (src / "aggregate-native-initializer.asm").write_text(driver)
    frames = src / "localrecordvalue.asm"
    text = frames.read_text()
    if readyos:
        text = replace_once(text, "frame_initial_values = .initial\n", """frame_initial_values = .initial
!if .initial <> frame_record_initial_bytes { !error "Frame Record initializer moved" }
""")
        initializer = src / "nestedrecord.asm"
        nested = initializer.read_text()
        for name in ("write_record_initializer_scalar", "write_record_initializer_byte"):
            nested = replace_once(nested, f"{name}:\n",
                                  f'!if * <> {name} {{ !error "Record initializer moved" }}\n')
        initializer.write_text(nested)
        arrays = src / "arrayinit.asm"
        arrays.write_text(replace_once(arrays.read_text(), """+   sta literal_type
    jsr parse_scalar_value
    lda value
    jsr array_initializer_put
    lda literal_type
    cmp #type_word
    bne +
    lda value+1
    jsr array_initializer_put
+   jsr peek
""", """+   jsr write_record_initializer_scalar
    jsr peek
"""))
    else:
        text = replace_once(text, ".initial: !fill 2*max_routine_locals,0\n",
                            ".initial: !fill 2*max_routine_locals,0\nframe_record_initial_bytes = .initial\n")
    text = replace_once(text, ".initial: !fill 2*max_routine_locals,0\n", """    !if (<*)+2*max_routine_locals > $100 { !error "Frame Record initializers cross a header backpatch page" }
.initial: !fill 2*max_routine_locals,0
""")
    frames.write_text(text)

    writer = src / ("nestedrecord.asm" if readyos else "localrecordvalue.asm")
    text = writer.read_text()
    first = text.index("write_frame_record_byte:\n")
    last = text.index("    rts\n", first)
    writer.write_text(text[:last] + """    txa
    clc
    adc #<frame_record_initial_bytes
    tax
    ldy #2
""" + text[last:])

    writer = src / "arraywork.asm"
    writer.write_text(replace_once(
        writer.read_text(), "array_work_pages: !byte >array_initial_work,>array_initial_upper\n",
        "array_work_pages: !byte >array_initial_work,>array_initial_upper,>frame_record_initial_bytes\n"))
    strings = src / "stringparse.asm"
    text = replace_once(strings.read_text(), "    jsr prepare_array_initializer\n",
                        "    jsr aggregate_prepare_quoted_entry\n")
    if text.count("    jsr array_initializer_put\n") != 2:
        raise ValueError("Record quoted initializer writer moved")
    strings.write_text(text.replace("    jsr array_initializer_put\n", "    jsr write_record_initializer_byte\n"))


def configure_owned_access(src, readyos):
    shape = src / "recordshape.asm"
    text = shape.read_text()
    start = text.index("record_field_shape:\n")
    end = text.index("record_zero_argument:\n", start)
    text = text[:start] + """record_field_shape:
    ldy #<aggregate_field_base
    jsr aggregate_record_bank_entry
    jsr array_literal_argument
    lda array_span
    ldy record_selected_aggregate
    beq .scalar
    jmp append_mixed_record_subscript
.scalar:
    jsr record_zero_argument
""" + text[end:]
    shape.write_text(replace_once(text, "record_zero_argument:\n    lda #0\n    sta value\n",
                                  "record_zero_argument:\n    lda #0\nrecord_extent_argument:\n"
                                  "    sta value\n    lda #0\n"))
    string = src / "stringparse.asm"
    string.write_text(replace_once(string.read_text(), "    and #var_string\n    beq +\n    lda value+1\n",
                                   "    and #var_string\n    beq +\nmark_string_index_shape:\n    lda value+1\n"))
    append = """    jsr record_extent_argument
selected_record_index_origin:
    lda array_lower+1
    ldy array_lower
    jmp parse_array_subscript_origin
"""
    if readyos:
        append = append.replace("selected_record_index_origin:\n",
                                '    !if * <> selected_record_index_origin { !error "Record index origin moved" }\n')
        worker = src / "nestedrecord.asm"
        text = worker.read_text()
        start = text.index("!zone read_stack_or_unit_record\n")
        end = text.index("; Frame declarations", start)
        worker.write_text(text[:start] + """    !if * <> append_mixed_record_subscript { !error "Record subscript entry moved" }
""" + append + "    !fill append_mixed_record_subscript+$d-*,0\n\n" + text[end:])
    else:
        worker = src / "recordlayout.asm"
        worker.write_text(replace_once(worker.read_text(), "    !fill packed_record_last_byte+$18-*,0\n",
                                       "append_mixed_record_subscript:\n" + append
                                       + "    !fill packed_record_last_byte+$18-*,0\n"))


def configure_frame_access(stage, readyos):
    src = stage / "src"
    if not readyos:
        parser = src / "parser.asm"
        parser.write_text(replace_once(parser.read_text(),
            "    ldx #parse_reset_end-assembly_source-1\n-   sta assembly_source,x\n",
            "    ldx #parse_reset_end-record_run_requested-1\n-   sta record_run_requested,x\n"))
    arrays = src / "arrayparse.asm"
    text = arrays.read_text()
    start = text.index("array_parameter_shape_hook:\n")
    end = text.index(".index_complete:\n", start)
    text = text[:start] + """    lda #bounded_parse_frame_record_subscript
array_parameter_shape_hook:
    jsr bounded_actual_veneer
""" + text[end:]
    arrays.write_text(replace_once(text, ".index_complete:\n    lda #0\n    sta subscript_promotion\n",
                                  ".index_complete:\n    lsr subscript_promotion ; clear the 0/1 flag\n"))
    if readyos:
        hooks = src / "recordparameterhooks.asm"
        hooks.write_text(replace_once(hooks.read_text(),
            "    +record_patch array_parameter_shape_hook,$20,named_index_arguments\n",
            "    +record_patch array_parameter_shape_hook,$20,bounded_actual_veneer\n"))
    locals_code = src / "localrecordvalue.asm"
    text = replace_once(locals_code.read_text(), """    jsr encode_local_target
    stx destination
    sta expression_type
    lda #stmt_assign
    jmp local_record_assignment_target
.unit:
    jmp record_store_statement
""", """    stx array_reference_id
    sta literal_type
    lda #bounded_parse_frame_record_store
    jmp bounded_actual_veneer
.unit:
    jmp record_store_statement
    !fill store_stack_or_unit_record+$15-*,0
""")
    locals_code.write_text(text)
    worker = stage / "native-bounded-actual.asm"
    text = replace_once(worker.read_text(), "    lda bounded_parse_mode\n    cmp #bounded_parse_assignment\n",
        """    lda bounded_parse_mode
    cmp #bounded_parse_frame_record_read
    bcc .ordinary_mode
    cmp #bounded_parse_frame_record_subscript+1
    bcs .ordinary_mode
    jsr record_frame_compiler_ram
    clc
    rts
.ordinary_mode:
    cmp #bounded_parse_assignment
""")
    if readyos:
        text = replace_once(text, "    ora bounded_runtime_requested\n",
                            "    ora bounded_runtime_requested\n    ora record_run_requested\n")
    worker.write_text(text)


def frame_compiler_block(stage, symbols, boot):
    if "record_frame_compiler_ram" not in symbols:
        return b""
    source = stage / "frame-record-compiler.asm"
    output = source.with_suffix(".bin")
    definitions = "".join(f"{name} = ${value:x}\n" for name, value in sorted(symbols.items()))
    source.write_text(definitions + f'!source "{HERE / "aggregate-frame-compiler.asm"}"\n')
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", output, source], check=True)
    raw = output.read_bytes()
    wire = symbols["record_frame_compiler_ram"].to_bytes(2, "little") + boot["pack_block"](raw)
    if boot["unpack_stream_block"](wire, 2) != (raw, len(wire)):
        raise ValueError("Frame Record compiler changes during packing")
    return wire


def string_expression_emit_block(stage, symbols, boot):
    source = stage / "record-string-expression-emit.asm"
    output = source.with_suffix(".bin")
    target = symbols["record_string_expression_emit"]
    definitions = "".join(f"{name} = ${value:x}\n" for name, value in sorted(symbols.items()))
    source.write_text(definitions + f"""* = record_string_expression_emit
!source "{HERE / 'aggregate-string-expression-emit.asm'}"
!if * > select_record_string_operand {{ !error "Record string Emit crosses the Parse selector" }}
""")
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", output, source], check=True)
    code = output.read_bytes()
    wire = target.to_bytes(2, "little") + boot["pack_block"](code)
    if boot["unpack_stream_block"](wire, 2) != (code, len(wire)):
        raise ValueError("Record string Emit changes during packing")
    return wire


def compiler_source():
    schema = (HERE / "schema.asm").read_text()
    constants = schema.split("!ifdef record_schema_aggregate_fields {\n", 1)[1].split("\n}", 1)[0]
    width = schema.split("!zone record_schema_aggregate_width\n", 1)[1].split(
        "; A is the byte offset", 1)[0]
    slot = schema.split("\nrecord_schema_aggregate_slot:\n", 1)[1].split("\n}", 1)[0]
    return f"""
record_schema_max_width = record_pointer_projection
record_schema_field_bytes = record_field_child
{constants}
!if record_schema_parse_field_bytes <> record_field_size {{ !error "Record Parse rows changed stride" }}
!if record_schema_parse_aggregate <> aggregate_parse_field_marker {{ !error "Record field marker changed" }}
!if record_schema_field_string <> aggregate_string_field | record_schema_field_word_array <> aggregate_word_array_field {{ !error "Record initializer field kinds changed" }}
!source "{HERE / 'aggregate-owned-field-base.asm'}"
!if * > aggregate_layout_vectors_ram {{ !error "Record field base crosses the layout vectors" }}
!fill aggregate_layout_vectors_ram-*,0
    jmp prepare_record_group
    jmp commit_record_group
    jmp record_tail_extent
    jmp describe_mixed_record_frame
    jmp prepare_mixed_initializer
    jmp finish_mixed_initializer
    jmp select_mixed_record_field
!if * <> aggregate_field_base {{ !error "Record base entry moved" }}
    jsr prepare_wide_array_mode
    jsr add_owned_record_field_offset
    jmp mark_owned_record_field_mode
!source "{HERE / 'aggregate-native-layout.asm'}"
!zone record_schema_aggregate_width
{width}
record_schema_aggregate_slot:
{slot}
"""


def initializer_source():
    return f"""
!fill fixed_array_compiler_limit-*,0
aggregate_initializer_payload:
!pseudopc aggregate_initializer_ram {{
    !source "{HERE / 'aggregate-initializer-state.asm'}"
}}
!if *-aggregate_initializer_payload > $fffa-aggregate_initializer_ram {{ !error "Record compiler state crosses the RAM vectors" }}
"""
