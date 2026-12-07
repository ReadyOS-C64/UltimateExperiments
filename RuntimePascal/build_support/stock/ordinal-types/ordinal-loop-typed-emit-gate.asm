; Only the counted-loop Generate path checks out the KERNAL-shadow
; worker. Native error unwinding reaches this synthetic frame first.
!zone emit_checked_for_gateway
emit_checked_for_gateway:
    php
    sei
    lda $01
    pha
    lda #$35
    sta $01
    lda emit_sp
    pha
!ifdef ordinal_loop_shared_scope {
    ldx #$85
    jsr ordinal_compiler_scoped
    bcs .record_failure
} else { !ifdef ordinal_syntax_checked {
    jsr ordinal_syntax_open
    bcs .record_failure
} else {
    jsr ordinal_syntax_swap
}
}
    lda #>(.finish-1)
    pha
    lda #<(.finish-1)
    pha
    tsx
    stx emit_sp
    jmp ordinal_loop_emit_seed
.finish:
!ifdef ordinal_loop_shared_scope {
    ldx #$85
    jsr ordinal_compiler_scoped
} else {
    jsr ordinal_syntax_swap
}
.record_failure:
    tax
    pla
    sta emit_sp
    pla
    sta $01
    plp
    txa
    beq .done
    jmp abort_emit
.done:
    rts
