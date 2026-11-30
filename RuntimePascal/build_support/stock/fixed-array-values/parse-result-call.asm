; The source name is already read. Lookup resolves a local routine or
; an explicit alias, with the ordinary storage-shadowing rules applied
; by the caller. Qualified lookup can enter with its checked alias.
parse_named_fixed_array_call:
    jsr lookup_routine
    bcc parse_fixed_array_call
    jsr lookup_imported_routine
    bcs invalid_fixed_array_call

!zone parse_fixed_array_call
parse_fixed_array_call:
    jsr .term
    ldx current_term
    lda term_flags,x
    ora #term_has_bounded_actual
    sta term_flags,x
    rts
.term:
    cmp #typed_body_marker
    bcc .bad
    pha
    lsr
    lsr
    sec
    sbc #typed_body_marker/4
    tax
    cpx #max_bodies+max_imports
    bcs .bad
    stx lookup_index
    jsr fixed_array_signature_row
    ora #4*max_args
    sta .shape+1
    sty .shape+2
    ldy #3
-   jsr fixed_array_expected_byte
.shape:
    cmp fixed_array_body_rows,y
    bne .bad
    dey
    bpl -

    pla
    tay
    lda current_term
    pha
    tya
    pha
    jsr reserve_term
    jsr record_term_source
    pla
    tay
    lda fixed_array_expected_address
    pha
    lda fixed_array_expected_address+1
    pha
    lda expression_type
    pha
    lda #typed_bounded_string_result
    sta expression_type
    tya
    jsr append_managed_result_call
    pla
    sta expression_type
    pla
    sta fixed_array_expected_address+1
    pla
    sta fixed_array_expected_address
    lda #term_fixed_array_result_call
    jmp seal_fixed_array_span
.bad:
invalid_fixed_array_call:
    jmp syntax_at_name
