"""Link private Record workers into the signed standalone compiler stock."""

import re
from os import environ
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from subprocess import run


HERE = Path(__file__).resolve().parent
PARSE_ROUTES = (
    "declare_record_value_parameter", "note_record_value_parameter",
    "record_value_export_signature", "record_value_alias_signature",
    "record_value_marked_select", "read_selected_record_value",
    "select_record_value_argument", "stage_spill_key", "commit_spill_key",
    "sign_spill_key", "read_spill_key",
)
EMIT_ROUTES = ("record_value_emit_local_assignment", "record_value_call_arity",
               "emit_record_argument_kind", "emit_record_argument_span_bytes")
PACKED_PARSE_ROUTES = ("lower_record_copy_address", "parse_record_copy_subscript")
PUBLIC_PARSE_ROUTES = ("clear_record_call_term", "save_record_call_kind", "set_record_call_arity")
FORMAL_COPY_ROUTES = ("record_value_root", "describe_record_copy_frame",
                      "record_copy_root_widths", "raw_record_copy_offset",
                      "record_copy_formal_bias")
GUARD_ROUTE = "record_value_guard_count"
RESULT_PARSE_ROUTE = "parse_pascal_record_result"
RESULT_EMIT_ROUTE = "emit_pascal_record_result"
RESULT_ASSIGNMENT_ROUTES = ("parse_record_call_assignment", "save_record_result_term",
                            "emit_record_assignment_operand")
RESULT_FIELD_PARSE_ROUTES = ("select_result_or_unit_record", "verify_record_function_exit",
                             "classify_result_write")
RESULT_FIELD_EMIT_ROUTES = ("emit_nonlocal_frame_slot", "emit_record_result_initializer")
STANDALONE_ASSIGNMENT_ROUTES = RESULT_ASSIGNMENT_ROUTES + (
    "parse_private_record_assignments", "emit_pascal_record_guard",
    "swap_record_assignment_emit", "swap_record_assignment_parse",
    "record_assignment_transfer_descriptors", "emit_with_record_assignment_loan")
LINKED_FIELDS = ("record_value_emit_bytes", "record_stock_loader_bytes",
                 "record_stock_crc_lo", "record_stock_crc_hi", "record_stock_file_entry")


def edit(path, old, new, count=1):
    source = path.read_text()
    if source.count(old) != count:
        raise ValueError(f"Unexpected private Record hook in {path.name}: {old!r}")
    path.write_text(source.replace(old, new))


def read_symbols(path):
    return {key: int(value, 16) for key, value in re.findall(
        r"\b(\w+)(?:\+\d+)?\s*=\s*\$([0-9a-f]+)", path.read_text())}


def write_routes(stage, routes):
    (stage / "src/record-value-entries.asm").write_text("".join(
        f"{name} = ${address:02x}\n" for name, address in routes.items()))


def configure_call_keys(source, *, gateway_extent=None):
    helpers = source / "parsehelpers.asm"
    text = helpers.read_text()
    start = text.index("!zone prepare_call_key_space\n")
    end = text.index("\n!zone parse_comparison", start)
    gateway = '''!source "src/call-key-open.asm"
prepare_call_key_space = *
+open_call_spill
'''
    if gateway_extent is not None:
        gateway += f"!fill prepare_call_key_space+{gateway_extent}-*,0\n"
    helpers.write_text(text[:start] + gateway + text[end:])
    edit(source / "parsecallkey.asm", "    ldy call_write+2\n", "    jsr commit_spill_key\n")
    edit(source / "parsecallkey.asm", "    sta .get+1\n    sty .get+2\n", '''    jmp read_spill_key
resume_unpack_call_key:
    sty .get+2
''')
    edit(source / "parsecallkey.asm", ".get:\n    lda $ffff,y", "unpack_call_key_get = *\n.get:\n    lda $ffff,y")
    edit(source / "arrayparse.asm", '''store_call_signature:
    ldx #call_key_size-1
    lda actual_signature
''', '''store_call_signature:
    jmp sign_spill_key
    !fill 2,$ea
''')


def configure_emit_routes(source):
    edit(source / "emitflow.asm", "    jsr emit_local_assignment\n", "    jsr record_value_emit_local_assignment\n")
    emitter = source / "emitter.asm"
    edit(emitter, '''    lda term_attributes,x
    and #term_arity_mask
''', "    jsr record_value_call_arity\n", count=2)
    edit(emitter, '''.next:
    pha
    lda term_flags,x
    and #argument_byte
''', '''.next:
    pha
    jsr emit_record_argument_kind
    bcs .advance_argument
''')
    edit(emitter, '''.pushed:
    inc outer_stack
    inc outer_stack
    pla
    tax
    pla
    sec
    sbc #1
    bne .next
''', '''.pushed:
    pla
    tax
    lda #1
.advance_argument:
    sta .span_count+1
    asl
    adc outer_stack
    sta outer_stack
    pla
    sec
.span_count:
    sbc #1
    bne .next
''')
    edit(emitter, "    lda #0\n    sta .literal_live\n", "    lsr .literal_live\n", count=2)
    edit(emitter, "    lda #$ff\n    sta .literal_live\n", "    sec\n    ror .literal_live\n")
    edit(emitter, "    jmp .literal_high\n", "    bne .literal_high\n")
    edit(emitter, "    lda #$48                     ; Push low, then high\n    jsr put\n", "    jsr .push_byte             ; Push low, then high\n")
    edit(emitter, '''    jmp .push_high
.zero_high:
    lda #0
    jsr .push_literal
    jmp .pushed
.push_high:
    lda #$48
    jsr put
''', '''    jsr .push_byte
    bne .pushed                 ; put returns nonzero on either code page
.zero_high:
    lda #0
    jsr .push_literal
''')
    edit(emitter, ".literal_high:\n    jsr .push_literal\n    jmp .pushed\n",
         ".literal_high:\n    jsr .push_literal\n    bne .pushed\n")
    edit(emitter, ".literal_live: !byte 0\n", "emit_argument_literal_live = *\n.literal_live: !byte 0\n")
    edit(source / "emitlocals.asm", "emit_routine_enter:\n    lda emit_local_count\n",
         "emit_routine_enter:\n    jsr record_value_guard_count\n")


def configure_record_formals(source, *, hosted):
    edit(source / "parser.asm", '''parameter_kinds = parameter_names+max_args*8
declaration_names_count = parameter_kinds+max_args*2
''', '''; A formal starts after at most two flattened eight-word Records.
parameter_kind_slots = (max_args-1)*max_routine_locals+1
parameter_kinds = array_initial_work-parameter_kind_slots
parameter_kind_scratch = parameter_names+max_args*8
declaration_names_count = parameter_kind_scratch+max_args*2
''')
    main = source / "main.asm"
    edit(main, "term_mixed_word_array_copy = 27\n", '''term_mixed_word_array_copy = 27
term_record_argument_span = $ff
''')
    edit(main, "local_result_id = local_stack_tag|$10\n", '''; The result tag must be outside the 24 private argument word slots.
local_result_id = local_stack_tag|max_args*max_routine_locals
''')
    edit(main, "pointer_call_tag = $20 ", "pointer_call_tag = $28 ")
    edit(main, "pointer_borrowed_call_tag = $30\n", '''pointer_borrowed_call_tag = $30
!if pointer_call_tag+max_bodies > pointer_borrowed_call_tag { !error "private pointer call tags overlap" }
''')
    parameters = source / "recordparameters.asm"
    edit(parameters, "pointer_record_parameter_tag+2*max_args", "pointer_record_parameter_tag+parameter_kind_slots",
         count=2 if hosted else 1)
    edit(parameters, "    ora #pointer_record_parameter_tag\n", "    clc\n    adc #pointer_record_parameter_tag\n")
    edit(source / "recordpointeremit.asm", "    and #7\n", "    sbc #pointer_record_parameter_tag\n")
    if hosted:
        edit(parameters, "    bcc .project\n    and #7\n", "    bcc .project\n    sbc #pointer_record_parameter_tag\n")
        edit(parameters, "    txa\n    and #7\n", "    txa\n    sec\n    sbc #pointer_record_parameter_tag\n")
        edit(source / "recordscalarparse.asm", "pointer_record_parameter_tag+2*max_args",
             "pointer_record_parameter_tag+parameter_kind_slots")
        edit(source / "recordcopypath.asm", '''    and #$f8
    cmp #pointer_record_parameter_tag
    bne .ordinary
''', '''    cmp #pointer_record_parameter_tag
    bcc .ordinary
    cmp #pointer_record_parameter_tag+parameter_kind_slots
    bcs .ordinary
''')
    else:
        handle = source / "appendpointerhandle.asm"
        edit(handle, "pointer_record_parameter_tag+2*max_args", "pointer_record_parameter_tag+parameter_kind_slots", count=2)
        edit(handle, "    and #7\n", "    sec\n    sbc #pointer_record_parameter_tag\n")
        edit(source / "recordpublicstandalone.asm", "pointer_record_parameter_tag+2*max_args",
             "pointer_record_parameter_tag+parameter_kind_slots")
        edit(source / "recordparametergate.asm", "    and #7\n", "    sec\n    sbc #pointer_record_parameter_tag\n")


def configure_packed_arguments(source, *, hosted):
    main = source / "main.asm"
    edit(main, "native_record_values = 1\n",
         "native_record_values = 1\nrecord_packed_arguments = 1\n")
    edit(main, "frame_packed_ram = $4c00\n", '''frame_packed_ram = $4c00
record_snapshot_error = frame_packed_ram+$80
record_snapshot_tag = $a7
record_snapshot_error_bytes = $11
''')
    edit(main, "frame_packed_size = $80\n", "frame_packed_size = $80+record_snapshot_error_bytes\n")
    if hosted:
        edit(main, "run_string_tools_capacity = $210\n",
             "run_string_tools_capacity = $210-record_snapshot_error_bytes\n")
        edit(source / "loadcomparison.asm", "    jmp unpack_two_staged_blocks\n",
             "    jmp unpack_staged_block\n")
        edit(source.parent / "tools/pack_boot.py", '''        for target, code in ((symbols["comparison_tool_ram"], code_image("comparison_tool")),
                             (symbols["frame_string_pair_ram"], frame_string_pair)):
            wire = struct.pack("<H", target) + pack_block(code)
            if unpack_stream_block(wire, 2) != (code, len(wire)):
                raise ValueError("Run string overlay changes decoded bytes")
            run_tools += wire
''', '''        target = symbols["frame_string_pair_ram"]
        if target + len(frame_string_pair) != symbols["comparison_tool_ram"]:
            raise ValueError("Run string workers must share a contiguous destination")
        code = frame_string_pair + code_image("comparison_tool")
        wire = struct.pack("<H", target) + pack_block(code)
        if unpack_stream_block(wire, 2) != (code, len(wire)):
            raise ValueError("Run string overlay changes decoded bytes")
        run_tools += wire
''')
    copyfile(HERE / "record-snapshot-error.asm", source / "record-snapshot-error.asm")
    edit(source / "framepackedseed.asm", "!if * > frame_packed_ram+frame_packed_size",
         '''!if * <> record_snapshot_error { !error "frame support moved the snapshot error entry" }
!source "src/record-snapshot-error.asm"
!if * > frame_packed_ram+frame_packed_size''')
    frame = source / "framearenarun.asm"
    for label in (".fail", ".invalid"):
        edit(frame, f"{label}:\n    jmp string_range_error\n",
             f"{label}:\n    jmp record_snapshot_error\n")
    edit(source / "runner.asm", "    beq .result\n    ldx run_stack\n",
         "    beq .result\nrecord_snapshot_return = *\n    ldx run_stack\n")
    providers = source / "provider-gate-address.asm"
    edit(providers, "(<indexed_run_ram <> $80)", "(<indexed_run_ram <> $91)")
    edit(providers, "    ora #<indexed_run_ram\n", "    ora #$50                     ; $91 after two ASLs and ADC\n")
    edit(providers, "    ; The indexed base contributes $80 after the low-byte multiply by five.\n", "")
    copy = source / "rowrecordcopy.asm"
    edit(copy, ".term:\n    lda current_term\n",
         "record_copy_term = *\n.term:\n    lda current_term\n")
    edit(copy, "    jsr .address\n", "    jsr lower_record_copy_address\n")
    edit(copy, ".address:\n    lda current_term\n",
         "record_copy_address = *\n.address:\n    lda current_term\n")
    edit(copy, "copy_index_page: !word 0\n",
         "copy_index_page: !word 0\nrecord_copy_scratch_last = *-1\n")
    if hosted:
        edit(source / "recordparameterhooks.asm", "record_row_index_hook,$20,parse_record_subscript",
             "record_row_index_hook,$20,parse_record_copy_subscript")
    else:
        edit(source / "recordindex.asm", "    jsr parse_record_subscript\n",
             "    jsr parse_record_copy_subscript\n")


def configure_result_routes(source, *, hosted):
    flow = source / "emitflow.asm"
    edit(flow, ".result:\n    lda result_type\n    sta emit_type\n    jsr emit_statement_expression\n",
         ".result:\n    lda result_type\n    sta emit_type\n    jsr emit_pascal_record_result\n")
    edit(flow, "    jsr emit_saved_result_store\n", "    jsr emit_pascal_record_result\n")
    edit(source / "localarrayemit.asm", "emit_packed_frame_handle:\n",
         "packed_frame_epilogue_bytes = .end-.code\n\nemit_packed_frame_handle:\n")
    if hosted:
        edit(source / "recordparameterhooks.asm", ",parse_saved_pointer_result\n",
             ",parse_pascal_record_result\n", count=2)
    else:
        for name in ("parseexit.asm", "parseflow.asm"):
            edit(source / name, "    jsr parse_saved_pointer_result\n",
                 "    jsr parse_pascal_record_result\n")

    copy = source / "rowrecordcopy.asm"
    edit(copy, ".bad:\n    jmp syntax_at_name\n",
         ".bad:\n    jmp parse_record_call_assignment\n")
    edit(copy, ".operand:\n    ldy #0\n", "record_copy_operand = *\n.operand:\n    ldy #0\n")
    edit(source / "localarrayemit.asm", "    sta parameter_offset\n    rts\n",
         "    sta parameter_offset\n    rts\nrecord_assignment_parse_limit = *\n")

    path = source / "recordcopypath.asm"
    kind = "copy_path_kind" if hosted else ".kind"
    owner = "copy_path_owner" if hosted else ".owner"
    edit(path, "    cmp #typed_argument_record_pointer\n    bne .miss\n",
         "    cmp #typed_argument_record_pointer\n    bne .value_parameter\n")
    edit(path, ".frame:\n    ldy #record_copy_frame\n", """.frame:
    lda routine_local_record_widths,x
    sta record_copy_root_widths
    ldy #record_copy_frame
""")
    edit(path, ".not_record:\n    sec\n    rts\n", f""".not_record:
    sec
    rts
.value_parameter:
    cmp #typed_argument_record_pointer+1
    bne .miss
    jsr record_value_root
    sta record_copy_root_widths
    ldx array_reference_id
    stx {owner}
    lda #record_copy_frame
    sta {kind}
    sta array_reference_id
    beq .shape
""")
    start = ".frame_shape:\n    jsr describe_frame_record\n"
    end = "    sta copy_owner,y\n    clc\n    rts\n"
    text = path.read_text()
    first = text.index(start)
    last = text.index(end, first) + len(end)
    edit(path, text[first:last], ".frame_shape:\n    jmp describe_record_copy_frame\n")
    edit(source / "localarray.asm", """    lda routine_packed_bytes
    clc
    adc #1
    and #$fe
    ora routine_has_frame_strings ; the even frame size leaves bit zero free
    sta body_packed_frame_bytes,x
""", """    lda routine_packed_bytes
    lsr
    adc #0
    asl
    ora routine_has_frame_strings ; the even frame size leaves bit zero free
    sta body_packed_frame_bytes,x
    ; Bias raw formal spans above the packed locals, return address and arguments.
    and #$fe
    adc body_argument_words,x
    adc body_argument_words,x
    adc #3
    sta record_copy_formal_bias
""")


def configure_result_fields(source, *, hosted):
    edit(source / "parseflow.asm", "    jmp verify_function_exit\n",
         "    jmp verify_record_function_exit\n")
    edit(source / "parseexit.asm", "    lda statement_kind,x\n",
         "    jsr classify_result_write\n")
    edit(source / "emitlocals.asm", "    jmp emit_result_initializer\n",
         "    jmp emit_record_result_initializer\n")
    if hosted:
        edit(source / "emitter.asm", """    cmp #local_result_id
    bne +
    lda #1
    bne .offset
+   and #max_routine_locals-1
""", """    cmp #record_result_leaf_tag
    bcc regular_local_offset
    jmp emit_nonlocal_frame_slot
    nop
regular_local_offset:
    and #max_routine_locals-1
""")
        edit(source / "emitter.asm", ".offset:\n    clc\n    adc argument_stack\n",
             "frame_offset_add_temps:\n    clc\n    adc argument_stack\n")


def configure(stage, *, record_results=False):
    source = stage / "src"
    placeholders = dict.fromkeys(PARSE_ROUTES + PACKED_PARSE_ROUTES + EMIT_ROUTES + (GUARD_ROUTE,), 0x6000)
    placeholders.update(zip(LINKED_FIELDS, (103, 0x120, 0x5100, 0x5100, 0x5100)))
    if record_results:
        placeholders.update(dict.fromkeys((RESULT_EMIT_ROUTE, "restore_record_build_loans"), 0x6000))
        placeholders.update(dict.fromkeys(STANDALONE_ASSIGNMENT_ROUTES, 0x6000))
        placeholders["record_assignment_emit_bytes"] = 173
        placeholders.update(dict.fromkeys(RESULT_FIELD_PARSE_ROUTES + RESULT_FIELD_EMIT_ROUTES, 0x6000))
        placeholders.update(dict.fromkeys(FORMAL_COPY_ROUTES, 0x6000))
        placeholders["record_result_fields_bytes"] = 144
        configure_result_routes(source, hosted=False)
        configure_result_fields(source, hosted=False)
    write_routes(stage, placeholders)
    copyfile(HERE / "call-key-open.asm", source / "call-key-open.asm")
    edit(source / "resident.asm", "    inc standalone_seeded\n",
         '''!ifdef native_ordinal_parse_stock {
    jsr preload_compiler_stock
} else {
    inc standalone_seeded
}
''')
    with (source / "standalone-claim.asm").open("a") as claim:
        claim.write('\n!ifdef native_ordinal_parse_stock {\n'
                    '    !source "src/compilerpreload.asm"\n}\n')
    main = source / "main.asm"
    edit(main, 'record_file_pages = record_qualifier_file_end+schema_publisher_stock_pages',
         '''native_record_values = 1
record_value_stock_reu = $2200
record_value_file_start = record_qualifier_file_end+schema_publisher_stock_pages
!ifdef native_pascal_record_results {
    native_record_result_fields = 1
    record_result_leaf_tag = local_result_id-max_routine_locals
    record_result_fields_ram = catalog_native_link_ram
    regular_local_offset = saved_result_emit_ram+$85
    frame_offset_add_temps = saved_result_emit_ram+$91
    record_result_parse_ram = provider_ram
    parse_pascal_record_result = record_result_parse_ram
    parse_pascal_record_value = record_result_parse_ram+16
    record_value_base_pages = 6
    record_value_file_pages = record_value_base_pages+3
    record_assignment_stock_reu = schema_import_meta_reu+$300
    record_assignment_parse_ram = packed_parameter_count
    record_assignment_emit_ram = try_record_copy_statement
    !if record_assignment_stock_reu+$300 > asm_graph_cache_reu {
        !error "Record assignment stock crosses the Assembly graph cache"
    }
} else {
    record_value_file_pages = 5
    record_value_base_pages = record_value_file_pages
}
record_file_pages = record_value_file_start+record_value_file_pages
!source "src/record-value-entries.asm"''')
    edit(main, "indexed_boot_stock_reu = $2000\n", '''indexed_boot_stock_reu = $2000
!if indexed_boot_stock_reu+$200 > record_value_stock_reu {
    !error "private Record stock crosses the indexed Run seed"
}
!if record_value_stock_reu+record_value_base_pages*$100 > schema_qualifier_reu {
    !error "private Record stock crosses the bank-one qualifier"
}
!if (array_initial_work-module_ram <> $300) | (record_value_emit_bytes > $200) {
    !error "private Record phases require a three-page loan and two Emit stock pages"
}
''')
    edit(main, "\n}\nend_placement:\n", '''
park_record_value_pages:
    lda #>module_ram
    ldy #>array_initial_work
    jmp park_execution_range
}
end_placement:
''')
    edit(main, "\n}\nend_local_record_tool:\n", '''
parse_private_record_values:
    jsr park_record_value_pages
    ldx #phase_transfer_record_value_parse
    lda #$91
    jsr transfer_phase_data
    jmp parse_loaded
}
end_local_record_tool:
''')
    edit(main, '''seed_record_stock_loader:
!pseudopc record_loader_ram {
    !source "src/recordstockloader.asm"
}
end_record_stock_loader:
''', '''; The separately linked loader does not occupy raw launch address space.
seed_record_stock_loader:
    !byte 0
end_record_stock_loader:
''')
    edit(main, "record_stock_loader_bytes = end_record_stock_loader-seed_record_stock_loader\n", "")
    edit(source / "bootmanifest.asm", "seed_record_stock_loader, record_stock_loader_bytes",
         "seed_record_stock_loader, end_record_stock_loader-seed_record_stock_loader")
    edit(source / "recordstockloader.asm", '''    txa
    cpx #record_stock_pages
''', '''    txa
    cpx #record_value_file_start
    bcc +
    adc #(>record_value_stock_reu)-record_value_file_start-1
    bne .destination
+   cpx #record_stock_pages
''')
    edit(source / "localrecordloan.asm", "    jsr parse_loaded\n", "    jsr parse_private_record_values\n")
    if record_results:
        edit(source / "recordstockloader.asm", "    cpx #record_value_file_start\n",
             """    cpx #record_value_file_start+record_value_base_pages
    bcc +
    adc #(>record_assignment_stock_reu)-record_value_file_start-record_value_base_pages-1
    bne .destination
+   cpx #record_value_file_start
""")
        edit(main, "    jmp parse_loaded\n}\nend_local_record_tool:",
             """    ldx #phase_transfer_record_result_parse
    lda #$92
    jsr transfer_phase_data
    jmp parse_private_record_assignments
}
end_local_record_tool:""")
        edit(source / "localrecordloan.asm", "    jsr transfer_local_record_tool\n    pla\n",
             "    jsr restore_record_build_loans\n    pla\n")
        edit(source / "phasetransferdata.asm", "phase_transfer_local_records = *-phase_transfer_descriptors",
             """phase_transfer_record_result_parse = *-phase_transfer_descriptors
    !word record_result_parse_ram,record_value_stock_reu+$500
    +phase_transfer_bank 1
    !word $100
phase_transfer_local_records = *-phase_transfer_descriptors""")
    edit(source / "phasetransferdata.asm", "phase_transfer_local_records = *-phase_transfer_descriptors", '''phase_transfer_record_value_parse = *-phase_transfer_descriptors
    !word module_ram,record_value_stock_reu
    +phase_transfer_bank 1
    !word array_initial_work-module_ram
phase_transfer_record_value_emit = *-phase_transfer_descriptors
    !word module_ram,record_value_stock_reu+$300
    +phase_transfer_bank 1
    !word record_value_emit_bytes
phase_transfer_local_records = *-phase_transfer_descriptors''')

    configure_call_keys(source)
    configure_record_formals(source, hosted=False)
    configure_packed_arguments(source, hosted=False)
    edit(source / "parser.asm", "    jsr declaration_parameter_kind\n", "    jsr declare_record_value_parameter\n")
    edit(source / "parser.asm", "+   ldx #typed_argument_boolean\n", '''+
original_by_value_parameter_kind:
    ldx #typed_argument_boolean
''')
    edit(source / "parser.asm", "    jsr save_standalone_record_alias\n", "    jsr record_value_alias_signature\n")
    edit(source / "parseexport.asm", "    jsr save_record_parameters\n", "    jsr record_value_export_signature\n")
    edit(source / "refparse.asm", "    jsr note_record_parameter\n", "    jsr note_record_value_parameter\n")
    edit(source / "recordparameters.asm", "    jmp compile_reference_argument\n", "    jmp select_record_value_argument\n")
    edit(source / "localrecordvalue.asm", '''select_stack_or_unit_record:
    jsr lookup_frame_record
    bcs resolve_stack_record_field
    jmp select_record_field
''', '''select_stack_or_unit_record:
    jmp record_value_marked_select
''')
    edit(source / "localrecordvalue.asm", '''read_stack_or_unit_record:
    cpx #local_stack_tag
    bcc .unit
    jsr require_operand_type
    jmp stack_local_term
.unit:
    jmp record_read_operand
''', '''read_stack_or_unit_record:
    jmp read_selected_record_value
''')
    configure_emit_routes(source)
    if record_results:
        edit(source / "emitflow.asm", "    jsr record_value_emit_local_assignment\n",
             "    jsr emit_local_assignment\n")
        edit(source / "emitlocals.asm", "    lda statement_target,x\nemit_frame_store:\n",
             "    lda statement_target,x\n    and #$ff-local_word_tag\nemit_frame_store:\n")
    edit(source / "emitter.asm", "    ; Reclaim the metadata tail", '''    ldx #phase_transfer_record_value_emit
    lda #$91
    jsr transfer_phase_data
!ifdef native_pascal_record_results {
    jmp emit_with_record_assignment_loan
emit_pascal_continue:
}
    ; Reclaim the metadata tail''')
    edit(stage / "tools/pack_boot.py", '''                        packet = padded[256:] + parameter_tool + qualifier + publisher + padded[:256]
''', '''                        value_stock = b""
                        if "native_record_values" in symbols:
                            value_stock = (Path(__file__).resolve().parents[1] / "record-value-stock.bin").read_bytes()
                            if len(value_stock) != symbols["record_value_file_pages"] * 256:
                                raise ValueError("Private Record stock does not match the checked loader")
                        packet = padded[256:] + parameter_tool + qualifier + publisher + value_stock + padded[:256]
''')
    edit(stage / "tools/pack_boot.py", "                        loader = bytearray(raw[first:last])\n", '''                        if "native_record_values" in symbols:
                            loader = bytearray((Path(__file__).resolve().parents[1] / "record-value-loader.bin").read_bytes())
                        else:
                            loader = bytearray(raw[first:last])
                        if len(loader) != symbols["record_stock_loader_bytes"]:
                            raise ValueError("Record stock loader has an unexpected length")
''')


def build_workers(stage):
    symbols = read_symbols(stage / "app.sym")
    public = PUBLIC_PARSE_ROUTES if "public_record_value_abi" in symbols else ()
    parse_routes = PARSE_ROUTES + PACKED_PARSE_ROUTES + public
    emit_routes = EMIT_ROUTES + (GUARD_ROUTE,)
    record_results = "native_pascal_record_results" in symbols
    if record_results:
        parse_routes += FORMAL_COPY_ROUTES + ("parse_record_storage_value", "swap_record_assignment_emit",
                         "swap_record_assignment_parse")
        emit_routes = tuple(label for label in emit_routes if label != "record_value_emit_local_assignment")
        emit_routes += (RESULT_EMIT_ROUTE, "emit_with_record_assignment_loan")
    parse_suffix = '!source "call-key-spill.asm"\n'
    if record_results:
        parse_suffix += '!source "standalone-assignment-transfer.asm"\n'
    phases = (
        ("parse", 1, parse_routes, 768, parse_suffix),
        ("emit", 2, emit_routes, 512,
         '!source "standalone-assignment-emit.asm"\n' if record_results else ""),
    )
    routes = {}
    stock = bytearray()
    spill_address = None
    app = (stage / "app.sym").read_text()
    local_names = set(parse_routes + emit_routes + EMIT_ROUTES + LINKED_FIELDS
                      + ("restore_record_build_loans", "parse_private_record_assignments"))
    # Exported labels are rebased by the worker assembly in each pass.
    (stage / "record-value-layout.sym").write_text("\n".join(
        line for line in app.splitlines() if line.strip() and line.split()[0].split("+", 1)[0] not in local_names
    ) + "\n")
    for phase, mode, labels, capacity, suffix in phases:
        source = stage / f"record-value-{phase}.asm"
        image = source.with_suffix(".bin")
        layout = source.with_suffix(".sym")
        dependency = (f'swap_record_assignment_emit = ${routes["swap_record_assignment_emit"]:04x}\n'
                      if record_results and phase == "emit" else "")
        source.write_text('!source "record-value-layout.sym"\n'
                          + dependency +
                          'record_value_canonical = declare_record_parameter\n'
                          f'record_value_pass = {mode}\n'
                          'call_spill_split = 1\n'
                          '!source "private-value-worker.asm"\n'
                          'call_spill_ram = *\n' + suffix)
        run([environ.get("ACME", "acme"), "-I", HERE, "-f", "plain", "--strict-segments",
             "-l", layout, "-o", image, source], cwd=stage, check=True)
        payload = image.read_bytes()
        live_limit = (symbols["parameter_kinds"] - symbols["module_ram"]
                      if record_results and phase == "parse" else capacity)
        if not 0 < len(payload) <= live_limit:
            raise ValueError(f"Private Record {phase} escaped its compiler loan")
        stock.extend(payload.ljust(capacity, b"\0"))
        symbols = read_symbols(layout)
        if phase == "parse":
            spill_address = symbols["call_spill_ram"]
        routes.update({name: symbols[name] for name in labels})
        if phase == "emit":
            if symbols["record_value_worker_ram"] + len(payload) > spill_address:
                raise ValueError("Private Record Emit worker overlaps the active call-key codec")
            routes["record_value_emit_bytes"] = len(payload)
    if record_results:
        result_source = routes.pop("parse_record_storage_value")
        source = stage / "record-result-parse.asm"
        layout_source = stage / "record-result-parse-layout.sym"
        provider_routes = ("record_assignment_transfer_descriptors", "emit_nonlocal_frame_slot")
        layout_source.write_text("".join(
            line + "\n" for line in (stage / "record-value-layout.sym").read_text().splitlines()
            if line.split()[0] not in provider_routes))
        parse_entry = "parse_bounded_program" if "native_string_signature_rows" in symbols else "parse_loaded"
        source.write_text(f'!source "{layout_source.name}"\n'
                          f'parse_record_storage_value = ${result_source:04x}\n'
                          f'swap_record_assignment_parse = ${routes["swap_record_assignment_parse"]:04x}\n'
                          '* = record_result_parse_ram\n'
                          '!source "parse-record-result.asm"\n'
                          '!source "parse-record-call-child.asm"\n'
                          'restore_record_build_loans:\n'
                          '    ; Both transfers use the same exchange command.\n'
                          '    jsr transfer_local_record_tool\n'
                          '    ldx #phase_transfer_record_result_parse\n'
                          '    jmp transfer_phase_data\n'
                          '!zone parse_private_record_assignments\n'
                          'parse_private_record_assignments:\n'
                          '    jsr swap_record_assignment_parse\n'
                          f'    jsr {parse_entry}\n'
                          '    php\n'
                          '    pha\n'
                          '    jsr swap_record_assignment_parse\n'
                          '    pla\n'
                          '    plp\n'
                          '    rts\n'
                          '!source "standalone-assignment-descriptors.asm"\n'
                          '!source "emit-record-result-offset.asm"\n')
        image = source.with_suffix(".bin")
        layout = source.with_suffix(".sym")
        run([environ.get("ACME", "acme"), "-I", HERE, "-f", "plain", "--strict-segments",
             "-l", layout, "-o", image, source], cwd=stage, check=True)
        payload = image.read_bytes()
        symbols = read_symbols(layout)
        if not 0 < len(payload) <= 256:
            raise ValueError("Record result parser crosses the standalone provider loan")
        stock.extend(payload.ljust(256, b"\0"))
        for name in ("restore_record_build_loans", "parse_private_record_assignments") + provider_routes:
            routes[name] = symbols[name]
        for phase, origin, limit, names, extra in (
                ("parse", "record_assignment_parse_ram", "record_assignment_parse_limit",
                 RESULT_ASSIGNMENT_ROUTES[:2], ""),
                ("emit", "record_assignment_emit_ram", "checked_record_pointer",
                 (RESULT_ASSIGNMENT_ROUTES[2], "emit_pascal_record_guard", "emit_record_result_initializer"),
                 '!source "emit-record-result-guard.asm"\n'
                 '!source "emit-record-result-fields.asm"\n'),
                ("fields", "record_result_fields_ram", "saved_result_parse_ram",
                 RESULT_FIELD_PARSE_ROUTES, "")):
            source = stage / f"record-assignment-{phase}.asm"
            image = source.with_suffix(".bin")
            layout = source.with_suffix(".sym")
            app = read_symbols(stage / "app.sym")
            if phase == "fields" and "record_whole_result_fields" in app:
                names += ("check_record_result_owner", "mark_record_field_write")
            dependencies = (f"emit_record_call_snapshot = ${read_symbols(stage / 'record-value-emit.sym')['emit_record_call_snapshot']:04x}\n"
                            if phase == "emit" else "")
            source.write_text("".join(line + "\n" for line in (stage / "app.sym").read_text().splitlines()
                                      if line.strip() and line.split()[0] not in names)
                              + dependencies + f"* = {origin}\n"
                              + ('!source "parse-record-result-fields.asm"\n' if phase == "fields"
                                 else f'!source "{phase}-record-result-assignment.asm"\n') + extra)
            run([environ.get("ACME", "acme"), "-I", HERE, "-f", "plain", "--strict-segments",
                 "-l", layout, "-o", image, source], cwd=stage, check=True)
            payload = image.read_bytes()
            worker_bytes = len(payload)
            if not 0 < worker_bytes <= min(256, app[limit] - app[origin]):
                raise ValueError(f"Record assignment {phase} crosses its inactive compiler loan ({worker_bytes} bytes)")
            if phase == "fields" and "native_string_header_stock" in app:
                worker = stage / "string-header.asm"
                worker.write_text('!source "app.sym"\n!source "native-string-header.asm"\n')
                binary = worker.with_suffix(".bin")
                run([environ.get("ACME", "acme"), "-I", stage, "-f", "plain", "--strict-segments",
                     "-o", binary, worker], cwd=stage, check=True)
                header = binary.read_bytes()
                extent = app["heap_state"] - app["string_compare_ram"]
                if worker_bytes + extent > 256 or len(header) > extent:
                    raise ValueError("Bounded string header stock crosses the standalone assignment page")
                payload = payload.ljust(256 - extent, b"\0") + header.ljust(extent, b"\0")
            stock.extend(payload.ljust(256, b"\0"))
            symbols = read_symbols(layout)
            routes.update({name: symbols[name] for name in names})
            if phase == "emit":
                routes["record_assignment_emit_bytes"] = worker_bytes
            elif phase == "fields":
                routes["record_result_fields_bytes"] = worker_bytes
    app = read_symbols(stage / "app.sym")
    if "native_string_signature_rows" in app:
        source = stage / "string-signature-stock.asm"
        image = source.with_suffix(".bin")
        layout = source.with_suffix(".sym")
        names = ("bounded_signature_mismatch", "end_bounded_signature_worker")
        bindings = (line for line in (stage / "app.sym").read_text().splitlines()
                    if line.strip() and line.split()[0] not in names)
        source.write_text("\n".join(bindings) + '\n!source "native-string-signatures.asm"\n')
        run([environ.get("ACME", "acme"), "-I", stage, "-f", "plain", "--strict-segments",
             "-l", layout, "-o", image, source], cwd=stage, check=True)
        worker = image.read_bytes()
        prefix = app["bounded_signature_ram"] - app["bounded_signature_rows"]
        decoded = bytes(prefix) + worker
        boot = run_path(str(stage / "tools" / "pack_boot.py"))
        bank = app["bounded_signature_rows"]
        split = app["bounded_compiler_split_ram"] - bank
        middle_pages = app.get("bounded_signature_middle_pages", 0)
        boundaries = (0, split, len(decoded))
        if middle_pages:
            boundaries = (0, split, app["bounded_compiler_tail_ram"] - bank, len(decoded))
        blocks = []
        for start, end in zip(boundaries, boundaries[1:]):
            address = bank + start
            data = decoded[start:end]
            packed = address.to_bytes(2, "little") + boot["pack_block"](data)
            if boot["unpack_stream_block"](packed, 2) != (data, len(packed)):
                raise ValueError("Bounded string compiler changes during packing")
            blocks.append(packed)
        mount = stage / "bounded-signature-mount.asm"
        mount.write_text('!source "app.sym"\n!source "standalone-bounded-stock-mount.asm"\n')
        mount_image = mount.with_suffix(".bin")
        run([environ.get("ACME", "acme"), "-I", stage, "-f", "plain", "--strict-segments",
             "-o", mount_image, mount], cwd=stage, check=True)
        installer = mount_image.read_bytes()
        head_bytes = app["bounded_signature_head_pages"] * 256
        middle_bytes = middle_pages * 256
        tail_bytes = app["bounded_signature_stock_pages"] * 256 - head_bytes - middle_bytes
        if len(installer) + len(blocks[0]) > head_bytes or len(blocks[-1]) > tail_bytes:
            raise ValueError(f"Bounded compiler head needs {len(installer) + len(blocks[0])}/{head_bytes} bytes "
                             f"and its tail needs {len(blocks[-1])}/{tail_bytes} bytes")
        stock.extend((installer + blocks[0]).ljust(head_bytes, b"\0"))
        if middle_bytes:
            if len(blocks[1]) > middle_bytes:
                raise ValueError("Bounded compiler middle block crosses its standalone stock pages")
            stock.extend(blocks[1].ljust(middle_bytes, b"\0"))
        stock.extend(blocks[-1].ljust(tail_bytes, b"\0"))
        routes["bounded_signature_stream_offset"] = len(installer)
        symbols = read_symbols(layout)
        routes.update({name: symbols[name] for name in names})
        if "native_fixed_array_compiler" in app:
            compiler = run_path(str(HERE.parent / "fixed-array-values" / "compiler_stock.py"))
            bindings = symbols | routes if "record_arena_compiler_ram" in symbols else symbols
            compiled = compiler["build_compiler_stock"](stage, bindings, boot)
            if "ordinal_loop_ram" in app:
                ordinal = run_path(str(HERE.parent / "ordinal-types/counted_step_stock.py"))
                compiled = ordinal["standalone_ordinal_packet"](stage, app, compiled)
            if "native_ordinal_parse_stock" in app:
                ordinal_parse = run_path(str(HERE.parent / "ordinal-types/ordinal_parse_stock.py"))
                compiled = ordinal_parse["standalone_packet"](stage, app, compiled)
            stock.extend(compiled)
    (stage / "record-value-stock.bin").write_bytes(stock)
    source = stage / "record-value-loader.asm"
    image = source.with_suffix(".bin")
    layout = source.with_suffix(".sym")
    source.write_text('!source "record-value-layout.sym"\n'
                      '* = record_loader_ram\n'
                      '!source "src/recordstockloader.asm"\n')
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
         "-l", layout, "-o", image, source], cwd=stage, check=True)
    loader = image.read_bytes()
    if "record_arena_compiler_ram" in app:
        print(f"Standalone checked Record loader uses {len(loader)} bytes.")
    symbols = read_symbols(layout)
    routes.update(record_stock_loader_bytes=len(loader), record_stock_crc_lo=symbols["record_stock_crc_lo"],
                  record_stock_crc_hi=symbols["record_stock_crc_hi"],
                  record_stock_file_entry=symbols.get("read_standalone_record_stock", symbols["record_loader_ram"]))
    return routes, bytes(stock) + loader
