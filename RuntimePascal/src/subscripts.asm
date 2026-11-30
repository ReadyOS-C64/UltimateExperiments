; Byte leaves in a subscript are converted before any word arithmetic.
; Keep their natural kinds and import signatures for binding and pruning.
reserve_term:
    lda term_count
    cmp #max_terms
    bcc +
    jmp compiler_window_limit
+   sta current_term
    tay
    lda #0
    sta term_flags,y
    sta term_attributes,y
    inc term_count
    rts

