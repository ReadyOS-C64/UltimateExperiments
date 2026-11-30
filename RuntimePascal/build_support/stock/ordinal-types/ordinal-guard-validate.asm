; The ordinary relocation walker has verified the page and offset.
!ifndef ordinal_guard_reserve_page {
validate_ordinal_or_image:
    cmp #rel_ordinal_guard
    beq .ordinal
    jmp ordinal_fixture_image_relocation
.ordinal:
    jsr validate_ordinal_guard
    bcc .advance
    rts
.advance:
    jmp ordinal_fixture_next_relocation
}

; Reserve the whole six-byte operand and data interval before reading.
!zone validate_ordinal_guard
validate_ordinal_guard:
    lda magic+2
    cmp #object_ordinal_guard
    bcc .bad
    lda ptr
    ora operand_page
    beq .bad
    lda #6
!ifdef ordinal_guard_reserve_page {
    ; Plain and Catalog validators pass their local entry's low byte.
    sty .reserve+1
.reserve:
    jsr ordinal_guard_reserve_page
} else {
    jsr reserve_operand
}
    bcs .bad

    lda ptr
    sec
    sbc #1
    sta aux
    lda ptr+1
    sbc #0
    sta aux+1
    ldy #0
    lda (aux),y
    cmp #$20
    bne .bad
    lda (ptr),y
    iny
    ora (ptr),y
    bne .bad
    ldy #3
    lda (ptr),y
    ldy #5
    cmp (ptr),y
    bcc .valid
    bne .bad
    ldy #2
    lda (ptr),y
    ldy #4
    cmp (ptr),y
    beq .valid
    bcs .bad
.valid:
    clc
    rts
.bad:
    sec
    rts
