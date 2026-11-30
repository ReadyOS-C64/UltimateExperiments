; The ordinary copy parser has resolved the destination and reached a
; right-hand name that was not a storage operand.
!zone parse_record_call_assignment
parse_record_call_assignment:
    beq +
    jmp syntax_at_name
+   lda name_source
    sta .source+1
    lda name_source+1
    ora #>source
    sta .page+1
    lda #stmt_call
    jsr add_statement
    txa
    pha
    jsr .copy_expression
    pla
    tax
    jsr finish_statement_terms
    lda #stmt_call
    clc
    rts
.copy_expression:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr .arguments
    ldx #0
    jmp save_term
.arguments:
    ldy #18*8                     ; Array.WriteXB
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    lda #0
    sta copy_side
    sta copy_kind+1               ; a frame destination uses the raw frame shape
    jsr record_copy_operand
.source:
    lda #0
    sta cursor
.page:
    lda #0
    sta source_read+2
    lda copy_kind
    sta .arena+1
    lda term_count
    pha
    lda copy_type
    jsr parse_pascal_record_value
    pla
    tax
    lda term_high,x
    cmp #record_call_snapshot
    bcc .bad
    and #$0f
    pha
    ldy #record_assignment_frame-record_call_snapshot
.arena:
    lda #0
    beq +
    ldy #record_assignment_arena-record_call_snapshot
+   tya
    ora term_high,x
    sta term_high,x
    pla
    pha
    ldy .arena+1
    beq .frame
    clc
    adc #frame_record_metadata-1
    sta value+1
    lda term_low,x
    jmp .descriptor
.frame:
    asl
    sec
    sbc #1
    ldy #frame_string_bound
    sty value+1
.descriptor:
    sta value
    jsr array_literal_argument
    pla
    clc
    adc #6                       ; two saved words, the result, and four gate words
    ora #$80
    ldx current_term
    sta term_kind,x
    lda #4*4+type_byte
    sta actual_signature
    jmp finish_reserved_call
.bad:
    jmp syntax_at_name

; The nested parser can replace aux. In a call span the low byte can
; hold the original result widths because the key lives in its child.
!zone save_record_result_term
save_record_result_term:
    pla
    sta expression_type
    pla
    sta value
    pla
    ora #record_call_snapshot
    sta value+1
    lda #term_record_argument_span
    ldx #0
    jmp save_term
