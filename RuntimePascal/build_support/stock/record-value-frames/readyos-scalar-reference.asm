!ifdef ordinal_var_stock {
!source "readyos-private-var.asm"
} else {
; The checked Pascal Parse checkout installs this over the inactive
; Record selector Emit loan. A is the native reference kind.
!zone readyos_scalar_reference
* = readyos_scalar_reference
    tay
    lda scalar_reference_local_kinds-typed_argument_var_word,y
    sta expression_type
    jsr name
    jsr indexed_parse_var_actual
    cmp #'^'
    beq .pointer
!if public_pointer_var_calls {
    cmp #'('
    beq .pointer
}
    cmp #'.'
    beq .qualified
    jsr lookup_parameter
    bcs .owned
    lda parameter_kinds,x
    eor parser_scratch_end
    beq .forward
    cmp #8
    beq .frame
    jmp borrowed_element_argument
.forward:
    jmp reference_parameter_argument
.pointer:
    jmp pointer_reference_term
.qualified:
    jmp compile_qualified_reference
.owned:
    jmp compile_owned_reference
.frame:
    jmp readyos_frame_reference

!ifdef record_selector_emit_park {
    ; Set up the REU source before the Emit reader exchanges this row.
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
}
