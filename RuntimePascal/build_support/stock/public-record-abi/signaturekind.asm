record_pointer_nibble = $c
!ifdef public_record_value_abi {
    record_value_nibble = $d
    record_argument_kind_mask = $0e
} else {
    record_argument_kind_mask = $0f
}
!ifndef signature_kind_in_typed_abi {
    signature_kind_in_typed_abi = 0
}
; A/X holds the word. Return the minimum trailer word count in Y.
!zone count_record_pointer_positions
!ifdef native_string_signature_rows {
    .count_capacity_words = 1
!ifdef record_signature_annex {
    .count_capacity_modes = 1
} else {
!ifdef native_fixed_array_link {
    .count_capacity_modes = 1
}
}
}

!ifdef record_signature_annex {
count_record_pointer_positions:
} else {
!if signature_kind_in_typed_abi {
typed_count_record_pointer_positions:
} else {
count_record_pointer_positions:
}
}
!ifdef .count_capacity_modes {
    ; Each extended position starts with one trailer word. The low bit
    ; of each flag byte describes the next position in wire order.
    ldy #0
    sty .capacity_modes
!ifdef record_value_leaf_validation {
    sty signature_value_modes
}
    pha
    txa
    jsr .byte
    pla
    jsr .byte
    cpy #0
    rts
.byte:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr .nibble
    pla
.nibble:
    pha
    and #$0f
    cmp #typed_bounded_string_argument
    beq .extended
    and #record_argument_kind_mask
    cmp #record_pointer_nibble
    bne .other
    clc
.extended:
    rol .capacity_modes
    pla
!ifdef record_value_leaf_validation {
    lsr
    rol signature_value_modes
}
    iny
    rts
.other:
    pla
    rts
!ifdef record_signature_annex {
signature_capacity_modes = *
} else {
typed_signature_capacity_modes = *
}
.capacity_modes: !byte 0
!ifdef record_value_leaf_validation {
signature_value_modes: !byte 0
}
} else {
!ifdef .count_capacity_words {
    ldy #0
    pha
    txa
    jsr .byte
    pla
.byte:
    pha
    and #$0f
    jsr .kind
    pla
    lsr
    lsr
    lsr
    lsr
.kind:
    cmp #typed_bounded_string_argument-1 ; the word-pointer result uses this nibble
    beq +
    cmp #record_pointer_nibble
    bcc +
    iny
+   cpy #0
    rts
} else {
!ifdef record_value_leaf_validation {
; Build the value-mode bits in reverse wire order. Bit zero then
; describes the first reference in the descriptor's root list.
    ldy #0
    sty signature_value_modes
    pha
    txa
    jsr .byte
    pla
    jsr .byte
    cpy #0
    rts
.byte:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr .nibble
    pla
.nibble:
    pha
    and #record_argument_kind_mask
    cmp #record_pointer_nibble
    bne .other
    pla
    lsr
    rol signature_value_modes
    iny
    rts
.other:
    pla
    rts
signature_value_modes: !byte 0
} else {
    ldy #0
    pha
    txa
    jsr .byte
    pla
.byte:
    pha
    and #record_argument_kind_mask
    cmp #record_pointer_nibble
    bne +
    iny
+   pla
    and #record_argument_kind_mask*16
    cmp #record_pointer_nibble*16
    bne +
    iny
+   cpy #0
    rts
}
}
}
