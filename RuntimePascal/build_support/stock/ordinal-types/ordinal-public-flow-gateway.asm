!ifdef ordinal_public_nominal_result {
!zone parse_extended_ordinal_flow
parse_public_nominal_actual:
    sta ordinal_assignment_owner
parse_extended_ordinal_flow:
    ldx #$82
    jsr call_extended_ordinal_parse
    bcs .failed
    cmp #1
    beq .done
    bcs .public_call
    jsr probe_ordinal_result_call
    bcs .ordinary
.call:
!ifdef ordinal_step_stock {
    nop
    nop
    jmp ordinal_step_invoke_native_parse
} else {
    lda #0
    jmp term
}
.ordinary:
    jmp parse_nominal_ordinal_value
.failed:
    jmp abort
.done:
    rts
.public_call:
!ifdef ordinal_step_stock {
ordinal_step_invoke_native_parse:
}
    lda parse_sp
    pha
    tsx
    txa
    sec
    sbc #5                      ; gate return, saved port, native term return
    sta parse_sp
    ldx #0
    jsr ordinal_public_term_gateway
    pla
    sta parse_sp
    lda last_error
    bne .failed
    rts
}
