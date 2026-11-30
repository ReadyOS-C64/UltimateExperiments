; Reuse the two-word public array shape. The first word contains the
; inclusive span and width tag; the second contains the unsigned lower
; bound. Placement in a routine signature is separate.
fixed_array_shape_bytes = 4
!ifndef fixed_array_shape_pointer {
    fixed_array_shape_pointer = ptr
}

!ifdef fixed_array_validate_only {
; The schema overlay needs the checked endpoint and final cursor only.
!zone fixed_array_extent_at
fixed_array_extent_at:
    lda (fixed_array_shape_pointer),y
    tax
    iny
    lda (fixed_array_shape_pointer),y
    cmp #$60
    beq .bounds
    cmp #$50
    beq .bounds
    cmp #$51
    bne .bad
.bounds:
    and #1
    pha
    iny
    txa
    clc
    adc (fixed_array_shape_pointer),y
    iny
    pla
    adc (fixed_array_shape_pointer),y
    rts
.bad:
    sec
    rts
} else {
!zone fixed_array_byte_extent
fixed_array_byte_extent:
    ldy #0
; Y selects the first byte of a shape in a checked descriptor span.
; Return Y at the final byte so a signature walker can advance once.
fixed_array_extent_at:
    lda (fixed_array_shape_pointer),y
    sta .span_low+1
    iny
    lda (fixed_array_shape_pointer),y
    tax
    and #$fe
    cmp #$50
    beq .bounds
    cpx #$60
    bne .bad
.bounds:
    txa
    and #1
    sta .span_high+1
    ; Check the declared endpoint before turning the span into bytes.
    iny
    lda .span_low+1
    clc
    adc (fixed_array_shape_pointer),y
    iny
    lda (fixed_array_shape_pointer),y
    adc .span_high+1
    bcs .bad
    cpx #$60
    bne .byte
    lda .span_low+1
    asl
    rol .span_high+1
    ora #1
    ldx .span_high+1
    clc
    rts
.byte:
.span_low:
    lda #0
.span_high:
    ldx #0
    clc
    rts
.bad:
    sec
    rts

; Both addresses reference normalized shapes. Matching checks bounds
; as well as width, even when two arrays occupy the same byte count.
!zone compare_fixed_array_shapes
compare_fixed_array_shapes:
    ldy #fixed_array_shape_bytes-1
-   lda (fixed_array_shape_pointer),y
    cmp (aux),y
    bne .different
    dey
    bpl -
    clc
    rts
.different:
    sec
    rts
}
