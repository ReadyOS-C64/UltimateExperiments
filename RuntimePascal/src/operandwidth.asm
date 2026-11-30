!zone require_operand_type
require_operand_type:
    cmp expression_type
    beq .matched
    cmp #type_byte
    bne .bad
    ldy subscript_promotion
    beq .bad
    ldy expression_type
    cpy #type_word
    bne .bad
    jsr mark_widened_operand
    lda #type_byte
.matched:
    rts
.bad:
    jmp syntax



mark_widened_operand:
    lda current_term
    tay
    lda term_flags,y
    ora #term_widened
    sta term_flags,y
    rts

record_store_term:
    tay
    lda current_term
    pha
    tya
    ora #$80|record_access_signature
    pha
    jsr reserve_term
    jsr record_term_source
    pla
    ldx array_reference_id
    jmp array_store_resolved
