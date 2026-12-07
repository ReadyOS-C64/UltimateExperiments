; A is the enum owner associated with an owned array's full shape.
; A selected range uses its base enum owner. The normal array Run
; routine checks its own narrower numeric bounds.
!zone parse_nominal_array_index
parse_nominal_array_index:
    sta .owner+1
!ifdef ordinal_var_stock {
    ; A mutable formal expands to a native pointer term with arguments.
    ; Reserve its parent first and preserve the surrounding array operand.
    lda current_term
    pha
    lda array_reference_id
    pha
    lda actual_signature
    pha
    jsr reserve_term
    jsr read_scoped_nominal_ordinal_name
} else {
    jsr read_nominal_ordinal_name
}
    bcs .invalid
.owner:
    cmp #0
    bne .invalid
!ifdef ordinal_var_stock {
    pla
    sta actual_signature
    pla
    sta array_reference_id
    tya
} else {
    lda current_term
    pha
    tya
    pha
    jsr reserve_term
    pla
}
    ldx #term_widened
    jmp save_term
.invalid:
    jmp syntax_at_name

; Compare the index's nominal owner before producing the same index
; words used by an ordinary fixed array. Either storage backend records
; the native origin separately from the nominal identity.
!zone parse_nominal_array_subscript
parse_owned_nominal_subscript:
    ldx array_origin_hi,y
    stx .high_origin+1
    lda array_origin_lo,y
    sta .low_origin+1
    lda variable_source_lo,y
    jmp .selected

parse_frame_nominal_subscript:
    ldx routine_local_record_end,y
    stx .high_origin+1
    lda routine_local_record_first,y
    sta .low_origin+1
    lda ordinal_array_frame_axes,y

.selected:
    pha
    lda #1
    sta subscript_promotion
    lda #type_word
    sta expression_type
    lda #'['
    jsr expect_char
    pla
    ldx term_count
    stx .start+1
    jsr parse_nominal_array_index
    lda #']'
    jsr expect_char
.low_origin:
    lda #0
    sta value
.high_origin:
    lda #0
    sta value+1
    ora value
    beq .end
    jsr array_literal
.end:
.start:
    ldy #0
    lda term_count
    sta argument_end,y
    tya
    clc
    rts
