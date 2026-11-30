    ; Select the copy format from the number of packed arena endpoints.
    ldx #0
    lda copy_kind
    beq +
    inx
+   lda copy_kind+1
    beq +
    inx
+   lda .copy_terms,x
    ldx #0
    jmp save_term
.copy_terms:
    !byte term_frame_array_copy,term_frame_record_copy,term_record_copy
