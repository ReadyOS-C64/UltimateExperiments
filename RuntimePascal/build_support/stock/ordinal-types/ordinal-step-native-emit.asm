; Complete the ordinary expression before mounting the step emitter.
; Only the final guard and arithmetic own the checked modal loan.
!zone emit_ordinal_step_group
emit_ordinal_step_group:
    lda term_low,x
    pha
    lda term_high,x
    pha
    jsr emit_group_operand
    pla
    sta emit_ordinal_step_direction
    pla
    ldx #$89
    jsr ordinal_compiler_scoped
    bcs .failed
    ldx emit_term_index
    rts
.failed:
    jmp abort_emit
emit_ordinal_step_direction: !byte 0
