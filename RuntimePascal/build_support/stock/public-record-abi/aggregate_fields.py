"""Connect aggregate field shapes to the signed Record declaration workers."""


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Signed aggregate Record hook moved at {old.splitlines()[0]}")
    return text.replace(old, new)


def configure_declaration_worker(source):
    source = replace_once(source, "    jsr named_kind\n    ldy #0\n",
                          "    jsr read_record_field_kind\n    ldy #0\n")
    source = replace_once(source, """    cmp #type_word+1
    bcs .invalid
    bcc .shape
""", """    cmp #type_word+1
    bcc .shape
    jsr capture_aggregate_record_field
    ldy #record_schema_parse_aggregate
    bne .shape
""")
    source = replace_once(source, """    lda record_group_child
    sta record_names+record_field_child,x
""", """    lda record_group_child
    cmp #record_schema_parse_aggregate
    bcc +
    jsr save_aggregate_record_field
+   sta record_names+record_field_child,x
""")
    source = replace_once(source, """    sty .identity
    tay
    lda record_names-2,x
""", """    sty .identity
    cmp #record_schema_parse_aggregate
    bcs .aggregate
    tay
    lda record_names-2,x
""")
    return replace_once(source, """.identity: !byte 0
""", """.aggregate:
    txa
    pha
    lda record_names-1,x
    jsr aggregate_record_field_width
    sec
    sbc #1
    sta rs_aggregate_span
    pla
    tax
    lda record_names-2,x
    clc
    adc rs_aggregate_span
    ldy .identity
    rts
.identity: !byte 0
""")


def configure_frame_worker(source):
    source = replace_once(source, """.child:
    txa
    pha
    lda .first+1
""", """.child:
    cpy #record_schema_parse_aggregate
    bcs .aggregate
    txa
    pha
    lda .first+1
""")
    return replace_once(source, """.limit:
    jmp limit
""", """.aggregate:
    txa
    pha
    tya
    jsr aggregate_record_field_width
    lsr
    tax
    bcc .pairs
    dec aux+1
    bmi .limit
    clc
    rol aux
.pairs:
    cpx #0
    beq .resume
    dec aux+1
    bmi .limit
    sec
    rol aux
    dex
    bne .pairs
.resume:
    pla
    tax
    jmp .first
.limit:
    jmp limit
""")


def configure_path_worker(source):
    old = "    lda #0\n    sta record_offset\n"
    entries = 2 if "resolve_nested_record_field:" in source else 1
    if source.count(old) != entries:
        raise ValueError("Signed Record path reset moved")
    source = source.replace(old, old + "    sta record_selected_aggregate\n")
    return replace_once(source, """.nested:
    lda declaration_shapes,y
""", """.nested:
    cpy #record_schema_parse_aggregate
    bcc +
    jmp select_record_aggregate_shape
+   lda declaration_shapes,y
""")


def configure_owned_record_shape(source):
    source = replace_once(source, """    inc value+1
+   jsr array_literal_argument
""", """    inc value+1
+   lda record_selected_aggregate
    beq +
    jmp append_owned_record_subscript
+   jsr array_literal_argument
""")
    return replace_once(source, """record_read_operand:
    jsr require_operand_type
""", """record_read_operand:
    and #signature_type_mask
    jsr require_operand_type
""")


def configure_record_indexed_store(source):
    return replace_once(source, """record_store_term:
    tay
""", """record_store_term:
    and #signature_type_mask
    tay
""")


def configure_frame_record_array_call(source):
    return replace_once(source, """    ldx array_reference_id
    bmi .parameter_shape
    bit actual_signature
""", """    ldx array_reference_id
    bpl .owned_shape
    bit actual_signature
    bvc .parameter_shape
    jsr append_frame_record_subscript
    jmp .index_complete
.owned_shape:
    bit actual_signature
""")


def configure_record_index_comparison(source):
    return replace_once(source, """    bcc .known
    jsr qualified_tail
""", """    bcs +
    jmp record_index_comparison_width
+   jsr qualified_tail
""")


def configure_aggregate_row_access(source):
    source = replace_once(source, "record_array_access:\n", """record_array_access:
    jmp record_array_or_field_access
record_scalar_array_access:
""")
    if "record_row_shape_hook:" in source:
        source = replace_once(source, """    pla
    tax
    ; Restore the enclosing type and access mode before resolving fields.
""", """    pla
    tax
    stx array_reference_id
    ; Restore the enclosing type and access mode before resolving fields.
""")
    return replace_once(source, "    jmp parse_record_array_field\n", """    jsr parse_record_array_field
    jmp record_index_comparison_width
""")


def configure_aggregate_pointer_access(source):
    return replace_once(source, """parse_resolved_record_access:
    tay
    pla
""", """parse_resolved_record_access:
    tay
    lda record_selected_aggregate
    beq .scalar
    pla
    jmp indexed_record_pointer_access
.scalar:
    pla
""")


def configure_aggregate_pointer_width(source):
    return replace_once(source, "    jmp read_record_pointer_field\n",
                        "    jmp record_pointer_index_width\n")


def configure_frame_record_read(source):
    return replace_once(source, """    cpx #local_stack_tag
    bcc .unit
    jsr require_operand_type
""", """    cpx #local_stack_tag
    bcc .unit
    ldy record_selected_aggregate
    beq .scalar
    stx array_reference_id
    jmp record_read_operand
.scalar:
    jsr require_operand_type
""")


def configure_frame_record_store(source):
    return replace_once(source, """    cpx #local_stack_tag
    bcc .unit
    jsr encode_local_target
""", """    cpx #local_stack_tag
    bcc .unit
    ldy record_selected_aggregate
    beq .scalar
    stx array_reference_id
    jmp record_store_statement
.scalar:
    jsr encode_local_target
""")


def configure_formal_record_access(source):
    source = replace_once(source, """read_record_value_word:
!ifdef record_arena_compiler_ram {
    ldy record_selected_aggregate
    bne .indexed
}
    jsr require_operand_type
""", """read_record_value_word:
    ldy record_selected_aggregate
    beq +
    jmp read_indexed_record_formal
+   jsr require_operand_type
""")
    return replace_once(source, """record_value_width:
    jsr is_record_value_parameter
    beq record_value_field
    jmp record_parameter_width
""", """record_value_width:
    jsr is_record_value_parameter
    beq +
    jmp record_parameter_width
+   jsr record_value_field
    jmp record_index_comparison_width
""")


def configure_aggregate_copy_path(source):
    source = replace_once(source, "read_copy_path:\n", """read_copy_path:
    lda #0
record_copy_path_mode:
    sta copy_accept_whole_field
""")
    source = replace_once(source, """.shape:
    jsr select_record_path
    cmp #var_record|type_byte
""", """.shape:
    jsr select_record_path
    ldy record_selected_aggregate
    beq .record
    lda copy_accept_whole_field
    beq .indexed
    jsr peek
    cmp #'['
    beq .indexed
    jmp stage_record_field_copy
.indexed:
    lda #1                      ; the ordinary parser must rewind the path
    jmp .not_record
.record:
    cmp #var_record|type_byte
""")
    if ".owner: !byte 0" in source:
        source = replace_once(source, ".owner: !byte 0\n", """.owner: !byte 0
copy_path_owner = .owner
copy_path_kind = .kind
""")
    return source


def configure_aggregate_copy_statement(source):
    source = replace_once(source, """    sta copy_side
    jsr read_copy_path
    bcc .destination
""", """    sta copy_side
    jsr read_assignment_copy_path
    bcc .destination
""")
    return replace_once(source, """    inc copy_side
    jsr read_copy_path
    bcs .bad
""", """    inc copy_side
    jsr read_assignment_copy_path
    lda copy_field_kind
    ora copy_field_kind+1
    beq .nominal
    bcc +
    jmp invalid_field_assignment
+   jmp finish_record_field_assignment
.nominal:
    bcs .bad
""")


def configure_initializer_worker(source):
    return replace_once(source, """.child:
    lda .field
""", """.child:
    cpy #record_schema_parse_aggregate
    bcc +
    jsr parse_aggregate_record_initializer
    jmp .delimiter
+   lda .field
""")


def configure_readyos_array_initializer(source):
    return replace_once(source, """+   sta literal_type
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
""")


def configure_quoted_initializer(source):
    source = replace_once(source, """    jsr prepare_array_initializer
    lda #0
    sta string_length
    jsr array_initializer_put
    ; The first write returns the length byte's offset in X and page in Y.
    stx .write_length+1
    lda array_work_pages,y
    sta .write_length+2
""", """    bit array_initializer_cursor+1
    bmi .prepared
    jsr prepare_array_initializer
.prepared:
    lda #0
    sta string_length
    jsr .put
    ; The first write returns the length byte's offset in X.
    stx .write_length+1
    bit array_initializer_cursor+1
    bmi .next
    lda array_work_pages,y
    sta .write_length+2
""")
    return replace_once(source, """    inc string_length
    jsr array_initializer_put
    jmp .next
.close:
    lda string_length
.write_length:
    sta array_initial_work
    rts
.limit:
    jmp limit
""", """    inc string_length
    jsr .put
    jmp .next
.close:
    lda string_length
    bit array_initializer_cursor+1
    bmi .frame_length
.write_length:
    sta array_initial_work
    rts
.frame_length:
    ldx .write_length+1
    sta frame_record_initializer_bytes,x
    rts
.put:
    bit array_initializer_cursor+1
    bmi .frame
    jmp array_initializer_put
.frame:
    jmp write_frame_record_byte
.limit:
    jmp limit
""")
