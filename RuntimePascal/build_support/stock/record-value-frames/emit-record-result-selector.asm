; The selector term wraps one ordinary Record call-snapshot term.
; Its low byte is the scalar leaf's ordinal in declaration order.
!zone emit_temporary_record_selector
emit_temporary_record_selector:
    lda term_low,x
    pha
    inx
    jsr emit_record_call_snapshot
    asl
    sta .drop_bytes
    pla
    asl
    eor #$ff
    sec
    adc .drop_bytes
    sta .leaf_low
    sbc #1
    sta .leaf_high
    ldx #0
.write:
    lda .code,x
    jsr put
    inx
    cpx #.end-.code
    bne .write
    jmp advance_term

.code:
    !byte $ba                    ; TSX
    !byte $bd                    ; LDA $0100+leaf low,X
.leaf_low: !byte 0,1
    !byte $85,aux                ; STA aux
    !byte $bc                    ; LDY $0100+leaf high,X
.leaf_high: !byte 0,1
    !byte $8a,$18,$69            ; TXA / CLC / ADC #result bytes
.drop_bytes: !byte 0
    !byte $aa,$9a,$98,$aa        ; TAX / TXS / TYA / TAX
    !byte $a5,aux                ; LDA aux
.end:
