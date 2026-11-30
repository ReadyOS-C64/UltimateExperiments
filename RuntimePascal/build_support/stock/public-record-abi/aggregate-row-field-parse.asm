; Inspect the suffix and rewind before emitting either kind of access.
!zone record_array_or_field_access
record_array_or_field_access:
    pha
    and #array_element_address
    bne .legacy
    stx array_reference_id
    txa
    pha
    lda cursor
    pha
    lda source_read+2
    pha
    jsr scan_record_subscript
    ldx array_reference_id
    jsr load_record_row_shape
    jsr select_record_path
    pla
    sta source_read+2
    pla
    sta cursor
    pla
    tax
    ldy record_selected_aggregate
    beq .legacy
!ifdef record_arena_compiler_ram {
    jsr mark_record_run_use
}
    pla
    jmp indexed_record_row_access
.legacy:
    pla
    jmp record_scalar_array_access

!zone indexed_record_row_access
indexed_record_row_access:
    pha                          ; keep the operation across the row expression
    lda expression_type
    pha
    lda subscript_promotion
    pha
    stx array_reference_id
    jsr enter_expression
    jsr append_aggregate_row_handle
    pla
    sta subscript_promotion
    pla
    sta expression_type
    pla
    ora record_selected_aggregate
    ; The row call leaves the field's shape intact for the outer call.
    jmp finish_record_arena_index

!zone append_aggregate_row_handle
append_aggregate_row_handle:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldy #19*8                    ; Array.WriteXW uses the four-word wide gate
    jsr reserve_array_key
    pha
    tya
    pha
    ldx array_reference_id
    lda array_base_by_var,x
    sta value
    lda array_base_hi,x
    and #1
    ora #record_row_projection_mode
    sta value+1
    jsr array_literal_argument
    ldx array_reference_id
    jsr record_array_layout_index
    lda declaration_shapes+2,y
    ora #record_projection_bound
    sta value+1
    lda array_span_by_var,x
    sta value
    jsr array_literal_argument
    lda array_reference_id
    pha
    jsr parse_record_copy_subscript
    pla
    tax
    stx array_reference_id
    jsr load_record_row_shape
    jsr select_record_path
    lda record_selected_aggregate
    beq invalid_record_arena_projection
    jsr record_schema_aggregate_width
    bcs invalid_record_arena_projection
    sec
    sbc #1
    sta value+1
    lda record_offset
    sta value
    jsr array_literal_argument
seal_record_arena_projection:
    lda #4*4+type_word
    sta actual_signature
    ldx current_term
    lda term_count
    sta argument_end,x
    lda #4
    jsr set_term_arity
    pla
    sta value+1
    pla
    sta value
    jsr seal_reserved_call
    lda #term_strided_record
    ldx #0
    jmp save_term
invalid_record_arena_projection:
    jmp syntax_at_name

; Finish a wide Array call whose first argument produces the field base.
; A carries the schema field kind and the high-bit write flag.
!zone finish_record_arena_index
finish_record_arena_index:
    tay
    and #$7f
    cmp #record_schema_field_word_array
    lda #type_byte
    bcc +
    lda #type_word
+   tax
    tya
    bpl .read
    txa
    ora #4
    bne .signature
.read:
    txa
    jsr require_operand_type
.signature:
    tay
    lda expression_type
    pha
    lda subscript_promotion
    pha
    tya
    pha
    lsr
    ora #record_arena_index_bound
    ldx record_selected_aggregate
    cpx #record_schema_field_string
    bne .tag
    ora #record_arena_index_string
.tag:
    sta value+1
    lda array_span
    sta value
    jsr array_literal_argument
    lda array_lower+1
    ldy array_lower
    jsr parse_array_subscript_origin
    pla
    pha
    and #4
    beq .pad
    pla
    pha
    and #signature_type_mask
    jsr parse_array_value
    jmp .key
.pad:
    jsr record_zero_argument
.key:
    pla
    pha
    sec
    sbc #1                       ; read byte and word use adjacent gates
    cmp #4
    bcc +
    sbc #2                       ; writes follow the two read gates
+   asl
    asl
    asl
    ora #16*8
    tay
    jsr reserve_array_key
    sta value
    sty value+1
    pla
    and #signature_type_mask
    ora #4*4
    sta actual_signature
    pla
    sta subscript_promotion
    pla
    sta expression_type
    dec expression_depth
    ldx current_term
    lda #4
    jsr set_term_arity
    jmp seal_reserved_call
