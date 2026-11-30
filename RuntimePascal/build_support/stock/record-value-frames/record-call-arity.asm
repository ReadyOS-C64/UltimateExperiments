; Local Record-value calls get their physical width from the declared
; callee frame. The term can keep its original small arity field.
!zone record_value_call_arity
record_value_call_arity:
    lda term_kind,x
!ifdef public_record_value_abi {
    bmi .external
}
    cmp #term_local
    bne .ordinary
    sty .ready+1
    ldy term_low,x
    lda body_types,y
    and #signature_type_mask
    bne .restore_ordinary
!ifdef parameter_kind_scratch {
    lda body_argument_words,y
} else {
    lda header_low,y
    and #15
    cmp #typed_argument_record_value
    beq .wide
    lda header_low,y
    lsr
    lsr
    lsr
    lsr
    cmp #typed_argument_record_value
    beq .wide
    lda header_high,y
    and #15
    cmp #typed_argument_record_value
    bne .restore_ordinary
.wide:
    lda body_argument_words,y
}
.ready:
    ldy #0
    cmp #0                       ; Z describes the arity, even at code offset zero.
    rts
.restore_ordinary:
    ldy .ready+1
.ordinary:
    lda term_attributes,x
    and #term_arity_mask
    rts
!ifdef public_record_value_abi {
.external:
    and #record_argument_ordinal-1
    rts
}
