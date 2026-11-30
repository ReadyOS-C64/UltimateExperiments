expression_constant:
    eor expression_type
    bpl +
    jmp syntax_at_name
+
    lda expression_type
    sta literal_type
    jsr read_constant
    lda #term_literal
    rts
