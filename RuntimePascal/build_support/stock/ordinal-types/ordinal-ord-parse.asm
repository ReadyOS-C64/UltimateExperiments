; Entry after the native scanner records the leading identifier. On a
; match, return a native literal or widened byte operand to parser_term.
!zone parse_ordinal_ord
parse_ordinal_ord:
!ifdef ordinal_ord_compact_lookup {
    jsr lookup_routine
    bcc .done
}
    ldx #3
.name:
    lda ident,x
    cmp .spelling,x
    bne .ordinary
    dex
    bpl .name
    jsr peek
    cmp #'('
    bne .ordinary
!ifndef ordinal_ord_compact_lookup {
    jsr lookup_routine
    bcc .ordinary
}
    jsr lookup_external
    bcc .ordinary
    jsr bump
    jsr read_nominal_ordinal_name
    bcs .bad
    tya
    pha
    lda #')'
    jsr expect_char
    pla
    beq .converted              ; literal already has a zero high byte
    pha
    lda #type_byte
    jsr require_operand_type
    pla
.converted:
!ifdef ordinal_ord_compact_lookup {
    ; The compact dispatcher has saved the original Parse stack marker,
    ; the abort return and the bank scope. Mark this successful operand
    ; to return directly from named_call_operand to parser_term.
    ldx parse_sp
    pha
    lda #1
    sta compact_ordinal_tail_slot,x
    pla
}
.done:
    rts
.ordinary:
!ifdef ordinal_ord_compact_lookup {
    sec                         ; continue the ordinary external lookup
    rts
} else {
    jmp ordinal_ord_native_operand
}
.bad:
    jmp syntax_at_name
.spelling:
    !text "ord",0
