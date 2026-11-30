; An archive phase supplies the validated schema starts and the bytes
; remaining in the descriptor table. Offsets are code-relative and
; include the length word of each schema. This check runs before a
; descriptor can reach the cache matcher.
signature_layout_available = signature_layout_work
signature_layout_root_count = signature_layout_available+1
signature_layout_next_anonymous = signature_layout_root_count+1
; The root packets are validated before this descriptor walk.
sl_next = rs_end
sl_length = rs_end+1
sl_low = rs_left
sl_high = rs_left+1
signature_layout_work_end = signature_layout_next_anonymous+1
signature_layout_max_roots = 16

; Y is the reference count from count_record_pointer_positions. On
; success A is the size of this descriptor including its references.
!zone validate_record_signature_layout
!ifdef native_fixed_array_signatures {
.header_bad:
    sec
    rts
} else {
    .header_bad = .bad
}
validate_record_signature_layout:
    cpy #0
    beq .header_bad
    tya
    asl
    adc #2
    cmp signature_layout_available
    bcc .size
    bne .header_bad
.size:
    sta sl_length
    ldx signature_layout_root_count
    cpx #signature_layout_max_roots+1
    bcs .bad
    lda signature_layout_next_anonymous
    sta sl_next
    ldy #2
.reference:
!ifdef native_string_signature_rows {
    lsr signature_capacity_modes
    bcs .capacity
}
    lda (signature_candidate),y
    sta sl_low
    iny
    lda (signature_candidate),y
    sta sl_high
    ldx signature_layout_root_count
.find:
    dex
    bmi .bad
    lda sl_low
    cmp signature_layout_roots_lo,x
    bne .find
    lda sl_high
    cmp signature_layout_roots_hi,x
    bne .find
    cpx sl_next
    bcc .claimed
    bne .bad                   ; anonymous roots appear in first-use order
    inc sl_next
.claimed:
!ifdef record_value_leaf_validation {
    lsr signature_value_modes
    bcc +
    lda signature_layout_leaf_counts,x
    cmp #8                       ; stored count excludes the first leaf
    bcs .bad
+
}
!ifdef native_string_signature_rows {
    jmp .following
.capacity:
!ifdef record_value_leaf_validation {
    lsr signature_value_modes
}
!ifdef native_fixed_array_signatures {
    iny
    lda (signature_candidate),y
    bne .fixed_array
    dey
    lda (signature_candidate),y
    beq .bad
    iny
    bne .following
.fixed_array:
    lda magic+2
    cmp #object_fixed_array_value
    bcc .bad
    ; A fixed array occupies one extra word. Extend the checked
    ; group before reading either byte of the lower bound.
    lda sl_length
    clc
    adc #2
    cmp signature_layout_available
    bcc .array_room
    bne .bad
.array_room:
    sta sl_length
    dey
    jsr fixed_array_extent_at
    bcs .bad
} else {
    lda (signature_candidate),y
    beq .bad
    iny
    lda (signature_candidate),y
    bne .bad
}
.following:
}
    iny
    cpy sl_length
    bcc .reference
    lda sl_next
    sta signature_layout_next_anonymous
    lda sl_length
    clc
    rts
.bad:
    sec
    rts

; After checking the complete descriptor table, require all of its
; unnamed schema packets to have been used.
finish_record_signature_layout:
    lda signature_layout_next_anonymous
    cmp signature_layout_root_count
    beq .complete
    sec
    rts
.complete:
    clc
    rts

; Feed the ordinary typed signature validator a one-word placeholder
; for each Record pointer position. The result preview also normalizes
; a high Record value nibble for this check. Exact matching uses the
; original descriptor and its roots. Input and output are A/X.
!zone normalize_record_pointer_signature
normalize_record_pointer_signature:
!ifndef public_record_result_abi {
    ldy #0
}
    pha
    txa
    jsr .byte
    tax
    pla
.byte:
    pha
    and #$0f
    cmp #record_pointer_nibble
    bne .low
!ifndef public_record_result_abi {
    iny
}
    lda #2
.low:
    sta .join+1
    pla
    and #$f0
    cmp #record_pointer_nibble*16
!ifdef public_record_result_abi {
    beq .nominal
    cmp #typed_record_value_result*16
}
    bne .join
.nominal:
!ifndef public_record_result_abi {
    iny
}
    lda #$20
.join:
    ora #0
    rts
