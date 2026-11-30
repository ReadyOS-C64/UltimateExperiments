!zone save_fixed_array_signature
save_fixed_array_signature:
    jsr fixed_array_signature_row
    sta .shape+1
    sty .shape+2
    ldx #15
-   lda header_fixed_array_shapes,x
.shape:
    sta fixed_array_body_rows,x
    dex
    bpl -
    lda header_fixed_array_shapes+1
    ora header_fixed_array_shapes+5
    ora header_fixed_array_shapes+9
    ora header_fixed_array_shapes+13
    rts

!zone compare_fixed_array_signature
compare_fixed_array_signature:
    ldx lookup_index
    jsr fixed_array_signature_row
    sta .shape+1
    sty .shape+2
    ldx #15
-   lda header_fixed_array_shapes,x
.shape:
    cmp fixed_array_body_rows,x
    bne .different
    dex
    bpl -
    lda #0
    rts
.different:
    lda #1
    rts
