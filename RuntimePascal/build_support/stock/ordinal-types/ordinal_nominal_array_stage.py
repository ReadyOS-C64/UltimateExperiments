"""Place private nominal array hooks without growing the Record tool loans."""

from ordinal_parse_stock import edit
from ordinal_signed_link_stock import bindings


ARRAY_ACTIONS = {
    "array_read_bounds": 0,
    "array_write_alias": 1,
    "array_read_alias": 2,
    "array_unit_index": 3,
    "array_record_unit": 4,
    "array_check_actual": 5,
    "array_normalize_geometry": 6,
    "array_record_frame": 7,
    "array_frame_index": 8,
    "array_restore_frame": 9,
}


def configure_nominal_array_domains(stage):
    """Keep the existing Record tool entries at their checked widths."""
    source = stage / "src"
    main = source / "main.asm"
    with main.open("a") as declarations:
        declarations.write(bindings(ARRAY_ACTIONS) + """
ordinal_array_nominal = 1
ordinal_array_axis = $dbfd
ordinal_array_context = routine_local_count+1
; This row is dead before return-flow reuses the branch work area.
ordinal_array_frame_axes = routine_packed_bytes+1
ordinal_frame_callback_ram = ordinal_array_frame_axes+max_routine_locals
finish_nominal_local_type = ordinal_frame_callback_ram
read_checked_frame_origin = ordinal_frame_callback_ram+9
prepare_checked_frame_copy = ordinal_frame_callback_ram+27
guard_nominal_frame_copy = ordinal_frame_callback_ram+37
!if ordinal_frame_callback_ram+46 > branch_mode+max_statements {
    !error "Nominal frame scope crosses the Parse local lifetime"
}
!if ordinal_array_context >= parse_reset_end {
    !error "Ordinal array context crosses Parse reset scratch"
}
""")
    edit(source / "parser.asm", '    +kw key_implementation\n',
         '    ldx #key_implementation-keywords\n    jsr mark_private_array_section\n')
    host = "readyos" if "stock_rpcmpz_page" in (source / "stock-cache-layout.asm").read_text() else "standalone"
    edit(source / "localrecordvalue.asm", '''local_declared_kind:
    jsr read_inline_aggregate
    bcs +
    rts
+   jmp pointer_named_kind
''', '''local_declared_kind:
    jsr begin_owned_array_type
    jsr finish_nominal_local_type
    rts
    !fill 2,$ea
''')
    declaration = "localarraydecl.asm" if host == "readyos" else "localarray.asm"
    edit(source / declaration, '.array:\n    sty local_group_type\n',
         '.array:\n    jsr install_ordinal_frame_axis\n')
    frame_parser = "localarray.asm" if host == "readyos" else "frameelementargument.asm"
    edit(source / frame_parser, '''parse_frame_subscript:
    lda routine_local_record_end,x
    ldy routine_local_record_first,x
    jmp parse_array_subscript_origin
''', '''parse_frame_subscript:
    jsr read_checked_frame_origin
    lda routine_local_record_end,x
    jmp parse_array_subscript_origin
''')
    edit(source / "localarray.asm", '''    lda #0
    sta routine_packed_bytes
''', '''    lda #9
    jsr ordinal_array_action
''')
    edit(source / "stringcompiler.asm", '''append_packed_shape:
    sta .shape+1
    sty .bound+1
    txa
    and #max_routine_locals-1
    tay
    lda routine_local_packed_count,y
''', '''append_packed_shape:
    sta .shape+1
    sty .bound+1
    txa
    and #max_routine_locals-1
    tay
    jsr read_checked_frame_array_count
''')
    edit(source / "stringcompiler.asm", '.bound:\n    lda #0\n    sta value+1\n    jmp array_literal_argument\n',
         '''.bound:
    lda #0
    sta value+1
    jmp array_literal_argument
ordinal_frame_bound_mode = .bound+1
''')
    local_assignments = source / "localarrayinitializer.asm"
    edit(local_assignments, '''parse_local_array_assignment:
    tay
    txa
    ora #frame_string_slot
    tax
    tya
''', '''parse_local_array_assignment:
    jsr prepare_checked_frame_copy
    !fill 3,$ea
''')
    edit(local_assignments, '''    jsr lookup_routine_local
    bcs .unit_source
    cmp local_group_type
''', '''    jsr lookup_routine_local
    bcs .unit_source
    jsr compare_nominal_frame_copy
''')
    variables = source / "stateexports.asm"
    edit(variables, '+   jsr read_inline_aggregate\n', '+   jsr begin_owned_array_type\n')
    edit(variables, '''.aggregate:
    jmp declare_named_aggregate
.scalar:
    sta declared_type
''', '''.aggregate:
    jmp finish_owned_array_type
.scalar:
    jsr finish_owned_scalar_type
''')
    arrays = source / "arraydecl.asm"
    edit(arrays, 'allocate_aggregate:\n    ldx variable_first\n', '''allocate_aggregate:
    lda #array_record_unit
    jsr ordinal_array_action
    ldx variable_first
''')
    start = '''read_type_declaration:
    jsr read_inline_aggregate
    bcc .kind
    jsr pointer_named_kind
.kind:
    pha
    and #var_array|var_string
    beq .saved
    lda declaration_count
    asl
    asl
    tay
    ldx #0
-   lda array_lower,x
    sta declaration_shapes,y
    iny
    inx
    cpx #4
    bne -
.saved:
    pla
    rts
'''
    edit(arrays, start, '''read_type_declaration:
    inc ordinal_array_context
    jsr read_inline_aggregate
    bcc .kind
    jsr pointer_named_kind
.kind:
    dec ordinal_array_context
    pha
    tay
    and #var_array|var_string
    beq .saved
    lda #array_write_alias
    jsr ordinal_array_action
.saved:
    pla
    rts
''')
    edit(arrays, '    jsr read_record_type\n.found:\n', '''    dec ordinal_array_context
    jsr read_record_type
    inc ordinal_array_context
.found:
''')
    edit(arrays, '''    txa
    asl
    asl
    tay
    ldx #0
-   lda declaration_shapes,y
    sta array_lower,x
    iny
    inx
    cpx #4
    bne -
.read:
    pla
    rts
''', '''    txa
    tay
    lda #array_read_alias
    jsr ordinal_array_action
.read:
    pla
    rts
''')
    arrayparse = source / "arrayparse.asm"
    edit(arrayparse, """    +punctuation '['
    ldx #$86
    jsr ordinal_compiler_scoped
    bcc .first_bound
    jmp abort
.first_bound:
""", """    +punctuation '['
    lda #array_read_bounds
    jsr ordinal_array_action
""")
    edit(arrayparse, """    bmi .subtract_lower
    jsr word_bound
.subtract_lower:
    lda value
    sec
    sbc array_lower
    sta array_span
    lda value+1
    sbc array_lower+1
    bcs .span_high
.invalid_range:
    jmp limit
.span_high:
    cmp #2
    bcs .invalid_range
    sta array_span+1
""", """    bmi .item
    jsr word_bound
    lda #array_normalize_geometry
    jsr ordinal_array_action
.item:
""")
    edit(arrayparse, """    bne .invalid_range
+
!ifdef native_fixed_array_signatures {
""", """    beq +
    jmp limit
+
!ifdef native_fixed_array_signatures {
""")
    edit(arrayparse, """    lda #0
    sec
    sbc array_lower
    sta array_lower
    lda #0
    sbc array_lower+1
    sta array_lower+1
""", "")
    edit(arrayparse, """    lda array_origin_hi,x
    ldy array_origin_lo,x
.origin:
""", """    lda variable_source_lo,x
    beq .numeric_origin
    txa
    tay
    lda #array_unit_index
    jmp ordinal_array_action
.numeric_origin:
    lda array_origin_hi,x
    ldy array_origin_lo,x
.origin:
""")
    edit(source / "localarrayinitializer.asm",
         '.match_unit:\n    lda var_kinds,y\n',
         '.match_unit:\n    jsr guard_ordinal_initializer_kind\n')
    edit(source / "refparse.asm", 'capture_array_term:\n    lda current_term\n',
         'capture_array_term:\n    jsr guard_ordinal_array_capture\n')
    with arrayparse.open("a") as module:
        module.write("""
!zone guard_ordinal_initializer_kind
guard_ordinal_initializer_kind:
    lda variable_source_lo,y
    bne .bad
    lda var_kinds,y
    rts
.bad:
    jmp syntax_at_name

mark_private_array_section:
    inc ordinal_array_context
    jmp expect_word
begin_owned_array_type:
    inc ordinal_array_context
    jmp read_inline_aggregate
finish_owned_array_type:
    dec ordinal_array_context
    jmp declare_named_aggregate
finish_owned_scalar_type:
    dec ordinal_array_context
    sta declared_type
    rts

!zone ordinal_array_action
ordinal_array_action:
    ldx #$86
    jsr ordinal_compiler_scoped
    bcs .error
    rts
.error:
    jmp abort

""")
    arrays_code = source / "arrays.asm"
    with arrays_code.open("a") as module:
        module.write("""
guard_ordinal_array_capture:
    lda #array_check_actual
    jmp ordinal_array_action
""")
    handlers = """
!zone read_checked_frame_array_count
read_checked_frame_array_count:
    lda ordinal_frame_bound_mode
    cmp #frame_array_bound
    bne .load
    lda ordinal_array_frame_axes,y
    bne .bad
.load:
    lda routine_local_packed_count,y
    rts
.bad:
    jmp syntax_at_name
"""
    frame_install = """
install_ordinal_frame_axis:
    lda #array_record_frame
    jmp ordinal_array_action
"""
    with arrayparse.open("a") as module:
        module.write(handlers)
        if host == "readyos":
            module.write(frame_install)
    with arrays.open("a") as module:
        if host == "standalone":
            module.write(frame_install)
        module.write("""
compare_nominal_frame_copy:
    jsr guard_nominal_frame_copy
    cmp local_group_type
    rts
""")
    if host == "readyos":
        edit(main, "host_provider_token_bytes = $29e\n", "host_provider_token_bytes = $2a2\n")
        body = main.read_text()
        setting = next(line for line in body.splitlines() if line.startswith("    host_banked_token_bytes = "))
        edit(main, setting + "\n", setting + "+16\n")
        setting = next(line for line in body.splitlines() if line.startswith("    asm_typed_schema_bytes = "))
        edit(main, setting + "\n", setting + "+20\n")
    if host == "standalone":
        resident = source / "resident.asm"
        raw = resident.read_text()
        if "!source \"src/stringindex.asm\"\n; The cold reader" in raw:
            edit(resident, """!source "src/stateexports.asm"
!source "src/stringindex.asm"
; The cold reader and initial DMA parameters must remain in the raw prefix.
!if hosted = 0 { boot_resident_tail = * }
""", """; The compiler state declarations and Run string checks start after boot.
!if hosted = 0 { boot_resident_tail = * }
!source "src/stateexports.asm"
!source "src/stringindex.asm"
""")
        setting = next(line for line in main.read_text().splitlines() if line.startswith("phase_token_budget = "))
        edit(main, setting + "\n", setting + "+1\n")


def nominal_array_bindings(layout, reader):
    """Resolve the checked reader against this exact native Parse layout."""
    if reader is None or not layout["ordinal_parse_worker_ram"] <= reader < layout["ordinal_parse_worker_end"]:
        raise ValueError("Nominal array operand reader is outside the mounted Parse worker")
    names = (
        "ordinal_array_nominal", "ordinal_array_context", "ordinal_array_axis", "assembly_source",
        "var_array", "var_record", "var_record_array", "type_byte", "type_word",
        "declaration_count", "constant_values", "declaration_shapes", "declared_type",
        "variable_first", "var_count", "variable_source_lo", "array_reference_id",
        "current_term", "reserve_term", "save_term", "term_widened", "array_span", "limit",
        "term_count", "subscript_promotion", "expression_type", "array_origin_hi", "array_origin_lo",
        "array_literal", "argument_end", "ordinal_array_frame_axes", "local_group_type",
        "local_group_first", "routine_local_count", "routine_local_record_first",
        "routine_local_record_end", "ordinal_frame_callback_ram", "pointer_named_kind",
        "ordinal_array_action", "frame_string_slot", "max_routine_locals", "routine_packed_bytes",
        "branch_mode", "max_statements",
    )
    return ARRAY_ACTIONS | {name: layout[name] for name in names} | {
        "read_nominal_ordinal_name": reader,
    }
