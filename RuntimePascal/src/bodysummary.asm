; Parse publishes two masks while the completed routine's lanes are live.
; Visit the final records so discarded or rewritten terms contribute only
; the uses visible to the emitter.
!zone summarize_body
summarize_body:
    lda #0
    sta body_calls,x
    sta body_variables,x
    lda body_end,x
    sta .end
    lda body_start,x
    tay
.term:
    cpy .end
    beq .statements
    lda term_kind,y
    cmp #term_local
    beq .call
    cmp #term_variable
    bne .next_term
    lda term_low,y
    jsr .mark
.next_term:
    iny
    bne .term
.call:
    lda term_low,y
    tax
    lda slot_bits,x
    ldx active_body
    ora body_calls,x
    sta body_calls,x
    jmp .next_term
.statements:
    lda has_initializer
    beq .done
    lda body_stmt_end,x
    sta .end
    ldy body_stmts,x
.statement:
    cpy .end
    beq .done
    lda statement_kind,y
    cmp #stmt_assign
    bne +
    lda statement_target,y
    jsr .mark
+   iny
    bne .statement
.done:
    jmp finish_body_records
.mark:
    bmi .return
    tax
    lda slot_bits,x
    ldx active_body
    ora body_variables,x
    sta body_variables,x
.return:
    rts
.end: !byte 0

; Clear values whose declarations are absent from the emitted closure.
!zone apply_live_initializers
apply_live_initializers:
    sta .mask
    ldx #0
.value:
    lsr .mask
    bcs .count
    lda #0
    sta initial_work,x
    sta initial_work+1,x
    sta initial_work+state_width,x
    sta initial_work+state_width+1,x
    beq .advance
.count:
    lda initial_work,x
    ora initial_work+1,x
    ora initial_work+state_width,x
    ora initial_work+state_width+1,x
    beq .advance
    inc has_initializer
.advance:
    inx
    inx
    cpx #state_width
    bne .value
    rts
.mask: !byte 0
