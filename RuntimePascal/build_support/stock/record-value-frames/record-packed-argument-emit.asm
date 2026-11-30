; Lower the checked copy after reserving its outgoing argument words.
!zone emit_record_snapshot
emit_record_snapshot:
    lda term_high,x
    bmi .packed
    jmp emit_record_argument_span
.packed:
!ifdef native_pascal_record_results {
    cmp #record_call_snapshot
    bcc +
    cmp #record_assignment_arena
    bcc emit_record_call_snapshot
    jmp emit_record_assignment_operand
emit_record_call_snapshot = *
    jsr emit_pascal_record_guard
    lda term_high,x
+
}
    and #$0f
    pha
    asl
    sta argument_stack
    lda expr_end
    pha
    lda term_next,x
    sta expr_end
    lda emit_type
    pha
    lda outer_stack
    pha
    lda emit_term_index
    pha

!ifdef native_pascal_record_results {
    ; A call already knows how to fill the reserved words. Storage
    ; needs the synthetic destination of its Array.WriteXB expression.
    lda term_high,x
    and #$40
    bne .reserve_init
}
    ; The nested copy's first argument is a synthetic frame address.
    ; Cancel existing locals and spills so the offset becomes exactly
    ; the new reservation, pointing at the first word's low byte.
    lda emit_local_count
    asl
    adc outer_stack
    eor #$ff
    sta term_low+2,x
    lda #packed_frame_reference
    sta term_high+2,x
    ; The next argument follows the pointer term and its mode bias.
    lda #record_snapshot_tag
    sta term_high+4,x

.reserve_init:
    lda #$a9                     ; LDA #0
    jsr put
    lda #0
    jsr put
    lda argument_stack
    clc
    adc outer_stack
    sta outer_stack
    lda #$48                     ; PHA
.reserve:
    jsr put
    dec argument_stack
    bne .reserve

    lda #type_procedure
    sta emit_type
    inx
    txa
    ; Emit returns X at the expression endpoint, the next actual.
    jsr emit_expression
    lsr emit_argument_literal_live
    pla
    sta emit_term_index
    pla
    sta outer_stack
    pla
    sta emit_type
    pla
    sta expr_end
    pla
    sec
    rts
