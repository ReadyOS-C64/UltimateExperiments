; During Parse the native bridge occupies the inactive selector Emit row.
!zone readyos_scalar_reference
* = readyos_scalar_reference
    tay
    lda scalar_reference_local_kinds-typed_argument_var_word,y
    sta expression_type
    jsr name
    tsx
    lda $0103,x
    ldy #0
    ldx #$8a
    jsr ordinal_compiler_scoped
    bcs .error
    pha
    tya
    tax
    pla
    jmp (ordinal_import_row)
.error:
    jmp abort

!if * <> private_ordinal_var_return { !error "Private ordinal reference return moved" }
    rts

!if * <> parse_private_ordinal_reference_rhs { !error "Private ordinal reference RHS moved" }
    ldy #$f8
    ldx #$8a
    jsr ordinal_compiler_scoped
    bcs .error
    jmp parse_array_value

!ifdef record_selector_emit_park {
    !fill record_selector_emit_address_setup-*,0
    lda #record_selector_emit_park
    jsr source_reu_setup
    lda ordinal_stock_bank
    sta dma_reu+2
    lda #$80
    sta dma_reu
    rts
}

!if * > readyos_scalar_reference+$50 {
    !error "ReadyOS scalar reference Parse crosses the low compiler loan"
}
