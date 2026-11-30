; Start at the high byte of the first source word.
    lda outer_stack
    sta argument_stack
    lda term_low,x
    jsr parameter_stack_offset
    jsr emit_stack_index
    lda #$a0                     ; LDY #span length
    jsr put
    lda term_high,x
    jmp emit_record_argument_span_bytes
