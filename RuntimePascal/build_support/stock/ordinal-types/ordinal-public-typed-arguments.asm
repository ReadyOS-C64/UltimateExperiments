; These veneers execute in the checked typed Parse image. The ordinal
; coordinator returns before any nested native expression is parsed.
!zone ordinal_public_parse_arguments
enter_public_ordinal_arguments:
    jsr enter_expression
    txa
    pha
    ldx #1
    jsr ordinal_compiler_scoped
    bcs .error
    pla
    tax
    rts

parse_public_ordinal_actual:
    ldy expression_depth
    lda ordinal_import_gate_by_depth-1,y
    beq .ordinary
    tax
    lda subscript_promotion
    pha
    txa
!ifdef ordinal_var_stock {
    ldy #$f9
    ldx #$8a
} else {
    ldx #4
}
    jsr ordinal_compiler_scoped
    bcs .error
    jsr typed_scalar_argument
    pla
    sta subscript_promotion
    rts
.ordinary:
    jmp typed_scalar_argument
.error:
    jmp abort

ordinal_parse_lane_started: !byte 0
