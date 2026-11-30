; Zero the caller area once. Byte stores then leave its high bytes zero,
; and an expression can read the current value of any result leaf.
!zone emit_record_result_initializer
emit_record_result_initializer:
    jsr emit_result_initializer
    lda emit_result_slot
    bpl .done
    ldx body_index
    lda header_high,x
    and #$f0
    cmp #typed_record_value_result*16
    bne .done
    lda emit_result_slot
    and #$70
    lsr
    lsr
    lsr
    adc #2
    sta .bytes
    lda emit_arity
    asl
    adc #3
    sta .offset
    ldx #0
.next:
    lda .code,x
    jsr put
    inx
    cpx #.end-.code
    bne .next
.done:
    rts

.code:
    !byte $ba,$8a,$18,$69       ; TSX / TXA / CLC / ADC #first result high
.offset: !byte 0
    !byte $aa,$a0               ; TAX / LDY #byte count
.bytes: !byte 0
    !byte $a9,0                 ; LDA #0
.loop:
    !byte $9d,0,1,$e8,$88       ; STA $0100,X / INX / DEY
    !byte $d0,.loop-.end
.end:
