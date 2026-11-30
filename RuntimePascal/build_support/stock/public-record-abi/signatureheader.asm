; Read a routine's compiler descriptor and the packed nominal type IDs.
; Y is its body ordinal. Only call this for a nonsynthetic typed routine.
; Output is the wire descriptor and one declaration ID per record slot.
signature_group_descriptor = signature_header_work
signature_group_count = signature_group_descriptor+2
signature_group_roots = signature_group_count+1
signature_group_arguments = signature_group_roots+4
signature_group_shapes = signature_group_arguments+2
signature_header_work_end = signature_group_shapes+2

!zone read_record_signature_header
read_record_signature_header:
    lda header_low,y
    sta signature_group_descriptor
    sta signature_group_arguments
    lda header_high,y
    sta signature_group_descriptor+1
    sta signature_group_arguments+1
    lda body_record_low,y
    sta signature_group_shapes
    lda body_record_high,y
    sta signature_group_shapes+1
    pha
    ldy #0
    ldx #3
.argument:
    lda signature_group_arguments
    and #record_argument_kind_mask
    cmp #record_pointer_nibble
    bne .shift_argument
    lda signature_group_shapes
    and #15
    sta signature_group_roots,y
    iny
!ifdef native_assembly_record_results {
    lda #8                     ; four shifts of a one-bit counter
} else {
    lda #4
}
.shift_shape:
    lsr signature_group_shapes+1
    ror signature_group_shapes
!ifdef native_assembly_record_results {
    lsr
} else {
    sec
    sbc #1
}
    bne .shift_shape
.shift_argument:
!ifdef native_assembly_record_results {
    lda #8
} else {
    lda #4
}
.shift_descriptor:
    lsr signature_group_arguments+1
    ror signature_group_arguments
!ifdef native_assembly_record_results {
    lsr
} else {
    sec
    sbc #1
}
    bne .shift_descriptor
    dex
    bne .argument
    pla
    tax
    lda signature_group_arguments
!ifdef native_assembly_record_results {
    cmp #typed_record_value_result
    beq .result_root
}
    cmp #pointer_result_record
    bne .done
    lda signature_group_descriptor+1
    and #15
    ora #record_pointer_nibble*16
    sta signature_group_descriptor+1
.result_root:
    txa
    lsr
    lsr
    lsr
    lsr
    sta signature_group_roots,y
    iny
.done:
    sty signature_group_count
    rts
