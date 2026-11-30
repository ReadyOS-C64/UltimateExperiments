.raw_frame:
!ifdef native_pascal_record_results {
    jsr raw_record_copy_offset
} else {
    ; Stack slots descend in address order. Start at the high byte of
    ; the last slot and copy both bytes of every slot. ASL drops the
    ; owner's stack tag and sets carry for the two's-complement offset.
    lda copy_owner,x
    clc
    adc copy_bound,x
    asl
    eor #$ff
    adc #0
    tax
}
    ldy copy_side
    lda .raw_shapes,y
    jsr reference_parameter_argument
    ldx copy_side
    lda copy_bound,x
    asl
    sbc #0                      ; ASL cleared carry. The bound is inclusive.
    ldy #frame_string_bound
    bne .literal_bound
.raw_shapes:
    !byte array_record_copy|1,array_reference|1
