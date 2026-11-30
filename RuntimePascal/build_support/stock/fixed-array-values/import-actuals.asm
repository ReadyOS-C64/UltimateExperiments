; Rebuild the three compiler nibbles. The checked qualification has
; retained the exact shapes separately for later calls and publication.
!zone lower_managed_import_formals
lower_managed_import_formals:
    ldx #0
    lda qualified_import_wire
    and #$0f
    jsr .lower
    sta .first+1
    inx
    lda qualified_import_wire
    lsr
    lsr
    lsr
    lsr
    jsr .lower
    asl
    asl
    asl
    asl
.first:
    ora #0
    sta qualified_import_wire
    inx
    lda qualified_import_wire+1
    and #$0f
    jsr .lower
    sta .third+1
    lda qualified_import_wire+1
    and #$f0
.third:
    ora #0
    sta qualified_import_wire+1
    rts

.lower:
    cmp #typed_bounded_string_argument
    bne .done
    ldy .array_tag,x
    lda header_fixed_array_shapes,y
    beq .string
    cmp #$60
    lda #typed_argument_byte_array
    adc #0
    rts
.string:
    lda #typed_argument_string
.done:
    rts
.array_tag: !byte 1,5,9
