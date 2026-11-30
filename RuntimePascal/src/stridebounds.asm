; Arg 2 packs the inclusive last row and stride minus one. Bound the
; original row before multiplying so a wrapped index cannot alias a field.
!zone strided_array_access
strided_array_access:
    ldy #12
    jsr read_word_arg
    sta wide_array_bound
    txa
    bmi .range
    inx
    stx .stride+1
    ldy #10
    jsr read_word_arg
    cpx #0
    bne .range
    cmp wide_array_bound
    bcc .scale
    bne .range
.scale:
    pha
    txa
    pha
.stride:
    lda #0
    jsr scalar_multiply
    jmp checked_strided_offset
.range:
    jmp wide_array_range_error
