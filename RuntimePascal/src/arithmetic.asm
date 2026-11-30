set_term_arity:
    pha
    eor term_attributes,x
    and #term_arity_mask
    eor term_attributes,x
    sta term_attributes,x
    pla
    rts

set_term_page_bits:
    eor term_attributes,x
    and #$f8
    eor term_attributes,x
    sta term_attributes,x
    rts

term_page_of_x:
    lda term_attributes,x
    lsr
    lsr
    lsr
    rts

; Multiply two unsigned words, returning the low word in A/X. A byte
; caller supplies zero high bytes and uses the low result. Native Pascal
; calls are synchronous, and the helper invokes no Pascal code.
!zone scalar_multiply
scalar_multiply:
    ldy #0
    beq scalar_operands
scalar_divide:
    ldy #1
    bne scalar_operands
scalar_modulo:
    ldy #2
scalar_operands:
    sty scalar_mode
    sta multiplier
    stx multiplier+1
    pla
    tax                         ; save return address in X/Y
    pla
    tay
    pla
    sta multiplicand+1
    pla
    sta multiplicand
    tya
    pha
    txa
    pha
    lda #0
    sta product
    sta product+1
    ldy scalar_mode
    bne divide_words
.loop:
    lda multiplier
    ora multiplier+1
    beq .done
    lsr multiplier+1
    ror multiplier
    bcc .shift
    lda product
    clc
    adc multiplicand
    sta product
    lda product+1
    adc multiplicand+1
    sta product+1
.shift:
    asl multiplicand
    rol multiplicand+1
    jmp .loop
.done:
    lda product
    ldx product+1
    rts

multiplier: !word 0
multiplicand: !word 0
product: !word 0
scalar_mode: !byte 0

; Shift the dividend into the remainder and build the quotient in place.
; A carry out of the remainder represents bit 16 and forces subtraction.
!zone divide_words
divide_words:
    lda multiplier
    ora multiplier+1
    bne .start
    lda #err_divide_zero
    jmp runtime_value_error
.start:
    ldy #16
.bit:
    asl multiplicand
    rol multiplicand+1
    rol product
    rol product+1
    bcs .subtract
    lda product+1
    cmp multiplier+1
    bcc .next
    bne .subtract
    lda product
    cmp multiplier
    bcc .next
.subtract:
    lda product
    sec
    sbc multiplier
    sta product
    lda product+1
    sbc multiplier+1
    sta product+1
    inc multiplicand
.next:
    dey
    bne .bit
    lda scalar_mode
    cmp #2
    beq .remainder
    lda multiplicand
    ldx multiplicand+1
    rts
.remainder:
    lda product
    ldx product+1
    rts
