!zone parse_saved_borrowed_value_impl
parse_saved_borrowed_value_impl:
    lda pointer_comparison
    bpl .mixed
    cmp #$81
    beq .mixed
    lda #$82
    sta pointer_comparison
    jmp load_saved_result_operand
.mixed:
    jmp pointer_syntax
