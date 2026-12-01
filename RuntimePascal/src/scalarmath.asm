; Multiply two unsigned words, returning the low word in A/X. A byte
; caller supplies zero high bytes and uses the low result. Native Pascal
; calls are synchronous, and the helper invokes no Pascal code.
; A movable copy uses a fixed workspace and a nearby error handler.
!macro scalar_math ~.multiply, ~.divide, ~.modulo, ~.operands, .workspace, .error, .movable {
.multiply = *
    ldy #0
    beq .operands
.divide = *
    ldy #1
    bne .operands
.modulo = *
    ldy #2
.operands = *
    sty .mode
    sta .multiplier
    stx .multiplier+1
    pla
    tax                         ; save return address in X/Y
    pla
    tay
    pla
    sta .multiplicand+1
    pla
    sta .multiplicand
    tya
    pha
    txa
    pha
    lda #0
    sta .product
    sta .product+1
    ldy .mode
    bne .divide_words
.loop:
    lda .multiplier
    ora .multiplier+1
    beq .multiplied
    lsr .multiplier+1
    ror .multiplier
    bcc .shift
    lda .product
    clc
    adc .multiplicand
    sta .product
    lda .product+1
    adc .multiplicand+1
    sta .product+1
.shift:
    asl .multiplicand
    rol .multiplicand+1
    !if .movable {
        bcc .loop
        bcs .loop
    } else {
        jmp .loop
    }
.multiplied:
    lda .product
    ldx .product+1
    rts

    !if .movable {
        .multiplier = .workspace
        .multiplicand = .workspace+2
        .product = .workspace+4
        .mode = .workspace+6
    } else {
.multiplier: !word 0
.multiplicand: !word 0
.product: !word 0
.mode: !byte 0
    }

; Shift the dividend into the remainder and build the quotient in place.
; A carry out of the remainder represents bit 16 and forces subtraction.
.divide_words:
    lda .multiplier
    ora .multiplier+1
    bne .start
    lda #err_divide_zero
    !if .movable {
        bne .error
    } else {
        jmp .error
    }
.start:
    ldy #16
.bit:
    asl .multiplicand
    rol .multiplicand+1
    rol .product
    rol .product+1
    bcs .subtract
    lda .product+1
    cmp .multiplier+1
    bcc .next
    bne .subtract
    lda .product
    cmp .multiplier
    bcc .next
.subtract:
    lda .product
    sec
    sbc .multiplier
    sta .product
    lda .product+1
    sbc .multiplier+1
    sta .product+1
    inc .multiplicand
.next:
    dey
    bne .bit
    lda .mode
    cmp #2
    beq .remainder
    lda .multiplicand
    ldx .multiplicand+1
    rts
.remainder:
    lda .product
    ldx .product+1
    rts
}
