; The existing type reader leaves a negated lower bound and an inclusive
; element span. Capture an exact public-array shape without publishing
; any part of a rejected row. A is the marker from read_fixed_array_type.
!zone capture_fixed_array_shape
capture_fixed_array_shape:
    cmp #var_array|type_byte
    beq .byte
    cmp #var_array|type_word
    bne .bad
    lda #$60
    ldx array_span+1
    bne .bad
    beq .lower_bound
.byte:
    lda #$50
    ldx array_span+1
    cpx #2
    bcs .bad
.lower_bound:
    ora array_span+1
    sta .tag+1
    lda #0
    sec
    sbc array_lower
    sta .lower_low+1
    lda #0
    sbc array_lower+1
    sta .lower_high+1
    lda .lower_low+1
    clc
    adc array_span
    lda .lower_high+1
    adc array_span+1
    bcs .bad
    ldy #0
    lda array_span
    sta (ptr),y
    iny
.tag:
    lda #0
    sta (ptr),y
    iny
.lower_low:
    lda #0
    sta (ptr),y
    iny
.lower_high:
    lda #0
    sta (ptr),y
!ifdef fixed_array_capture_shape_only {
    clc
    rts
} else {
    jmp fixed_array_byte_extent
}
.bad:
    sec
    rts
