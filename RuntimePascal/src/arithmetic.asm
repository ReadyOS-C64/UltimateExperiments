set_term_arity:
    pha
    eor term_attributes,x
    and #term_arity_mask
    eor term_attributes,x
    sta term_attributes,x
    pla
    rts

set_term_page_bits:
    eor term_attributes,x
    and #$f8
    eor term_attributes,x
    sta term_attributes,x
    rts

term_page_of_x:
    lda term_attributes,x
    lsr
    lsr
    lsr
    rts

!zone scalar_multiply
!source "src/scalarmath.asm"
+scalar_math ~scalar_multiply, ~scalar_divide, ~scalar_modulo, ~scalar_operands, 0, runtime_value_error, 0
