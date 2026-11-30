; Lower a result selector to the existing checked Array.ReadXB gate.
; Tagged external calls keep the producer's result live through the
; read, then release the pool checkpoint while retaining the read value.
!zone parse_bounded_consumer
parse_bounded_index:
    tya
    pha
    lda #type_byte
    jsr require_operand_type
    pla
    jsr parse_known_bounded_result_operand
    lda expression_type
    pha
    jsr enter_expression
    lda #'['
    jsr expect_char
    lda #type_word
    sta expression_type
    jsr argument_expression
    lda #']'
    jsr expect_char
    dec expression_depth
    pla
    sta expression_type
    jmp .finish

parse_bounded_length:
    lda term_count
    pha
    jsr try_copy_bounded_source
    pla
    tax
    bcs .ordinary_length
    lda term_kind,x
!ifdef record_string_expression_ram {
    cmp #term_record_string_source
    bcc .borrowed
} else {
    cmp #term_bounded_string_result
    bne .borrowed
}
    lda #emit_string_header_reference
    bne .mode
.borrowed:
    lda #$40
.mode:
    sta term_high,x
    lda #0
    sta value
    sta value+1
    jsr array_literal_argument
.finish:
    lda #0
    sta value
    sta value+1
    jsr array_literal_argument
    ldy #16*8
    jsr reserve_array_key
    sta value
    sty value+1
    lda #4*4+type_byte
    sta actual_signature
    jsr seal_reserved_call
!if hosted {
    inc bounded_runtime_requested
}
    lda #term_bounded_external|4
    clc
    rts
.ordinary_length:
    jsr parse_length_byte
    clc
    rts

; A comparison append copies the value into the existing comparison
; scratch. Scope the producer only through that append.
!zone parse_bounded_compare_operand
parse_bounded_compare_operand:
    tya
    pha
    lda #$ff
    sta array_span
    jsr peek
    jsr parse_string_assignment_source
    bcc .shape
    jsr try_copy_bounded_source
    pla
    bcs .character
    ldx current_term
    lda #term_bounded_external|4
    sta term_kind,x
!if hosted {
    inc bounded_runtime_requested
}
    clc
    rts
.shape:
    pla
    lda #0
    jsr append_string_operand
    clc
    rts
.character:
    cmp #0
    beq .scalar
    jsr append_bounded_character
    jmp .bound
.scalar:
    lda #type_byte
    sta expression_type
    jsr typed_scalar_argument
.bound:
    lda #0
    sta value
    lda #string_character_bound
    sta value+1
    jsr array_literal_argument
    clc
    rts

; A call followed by a subscript is a byte fragment. Leave the cursor
; before the arguments for the real parser in either case.
!zone bounded_call_has_index
bounded_call_has_index:
    tay
    lda cursor
    pha
    lda source_read+2
    pha
    tya
    cmp #'('
    bne .check
    jsr scan_ordinal_suffix
!if hosted {
    bcs .restore
}
    jsr peek
.check:
    cmp #'['
    beq .restore
    clc
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
    rts

; The comparison probe has already identified the routine. Skip the
; argument list. A following subscript belongs to the scalar scanner.
!zone scan_bounded_comparison_suffix
scan_bounded_comparison_suffix:
    jsr peek
    cmp #'('
    bne .selector
    jsr scan_ordinal_suffix
!if hosted {
    bcs .scalar
}
    jsr peek
.selector:
    cmp #'['
    beq .scalar
    lda #1
    bne .done
.scalar:
    lda #0
.done:
    clc
    rts
