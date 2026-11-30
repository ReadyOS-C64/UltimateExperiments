; A nominal Record descriptor keeps the ordinary four logical nibbles.
; Each Record pointer or value adds a little-endian schema reference
; after the descriptor, in argument order followed by result order.
; The reference points to a canonical root's length word, relative to code.

; The includer supplies two ZP pointers: signature_candidate (input)
; and signature_root_pointer (scratch). X is the published slot and
; signature_provider_offset identifies its descriptor. Candidate sizes
; and offsets exclude its metadata page and use signature_candidate_page.
!ifndef signature_bind_zp {
    signature_bind_zp = signature_bind_work
}
signature_provider_offset = signature_bind_zp
signature_candidate_page = signature_provider_offset+2
signature_candidate_size = signature_candidate_page+1
sb_slot = signature_candidate_size+2
sb_remaining = sb_slot+1
!if signature_bind_zp = signature_bind_work {
    sb_lane = sb_remaining+1
sb_reference = sb_lane+1
sb_provider = sb_reference+2
} else {
    sb_lane = signature_bind_work
    sb_reference = signature_root_pointer
    sb_provider = sb_lane+1
    !if sb_remaining >= record_schema_zp+schema_zp_bytes {
        !error "record matcher exceeds the saved zero-page range"
    }
}
!ifdef native_fixed_array_signatures {
    signature_bind_work_end = sb_provider+18
} else {
    signature_bind_work_end = sb_provider+10
}

!zone compare_cached_record_signature
compare_cached_record_signature:
    stx sb_slot
    ldy #0
    lda (signature_candidate),y
    pha
    iny
    lda (signature_candidate),y
    tax
    pla
    jsr count_record_pointer_positions
    sty sb_remaining
    beq .bad
!ifdef native_fixed_array_signatures {
    jsr measure_managed_signature_size
} else {
    tya
    asl
    adc #2
}
    sta cache_span_length
    lda #0
    sta cache_span_length+1
    lda #<sb_provider
    sta cache_span_address
    lda #>sb_provider
    sta cache_span_address+1
    lda signature_provider_offset
    sta cache_span_offset
    lda signature_provider_offset+1
    sta cache_span_offset+1
    ldx sb_slot
    jsr read_cached_code_span
    bcs .bad
    ldy #1
.descriptor:
    lda (signature_candidate),y
    cmp sb_provider,y
    bne .bad
    dey
    bpl .descriptor
    lda #2
    sta sb_lane
.next:
!ifdef native_string_signature_rows {
    lsr signature_capacity_modes
    bcc .root
    ldy sb_lane
    lda (signature_candidate),y
    cmp sb_provider,y
    bne .bad
    iny
!ifdef native_fixed_array_signatures {
    lda (signature_candidate),y
    cmp sb_provider,y
    bne .bad
    cmp #0
    beq +
    ; The candidate is checked. A nonzero tag identifies a four-byte
    ; array shape, so compare its explicit lower bound as well.
    iny
    lda (signature_candidate),y
    cmp sb_provider,y
    bne .bad
    iny
    lda (signature_candidate),y
    cmp sb_provider,y
    bne .bad
    inc sb_lane
    inc sb_lane
+   clc
    bcc .advance
} else {
    lda sb_provider,y
    bne .bad
    clc
    beq .advance
}
.root:
}
    jsr compare_signature_root
    bcs .bad
.advance:
    inc sb_lane
    inc sb_lane
    dec sb_remaining
    bne .next
    rts
.bad:
    sec
    rts

!ifdef native_fixed_array_signatures {
; The candidate has passed the checked table walk. Read its group from
; REU in one block, including any lower bounds after array shape words.
; Leave the lane mask intact for the comparison that follows.
!zone measure_managed_signature_size
measure_managed_signature_size:
    lda signature_capacity_modes
    beq .ordinary
    sta .managed
    tya
    tax
    ldy #3                       ; high byte of the first reference
.reference:
    lsr .managed
    bcc .advance
    lda (signature_candidate),y
    beq .advance
    iny
    iny
.advance:
    iny
    iny
    dex
    bne .reference
    dey
    tya
    rts
.ordinary:
    tya
    asl
    adc #2
    rts
.managed: !byte 0
}

!zone compare_signature_root
compare_signature_root:
    ldy sb_lane
    lda (signature_candidate),y
    sta sb_reference
    lda sb_provider,y
    sta cache_span_offset
    iny
    lda sb_provider,y
    sta cache_span_offset+1
    lda (signature_candidate),y
    sta sb_reference+1
    lda #2
    sta cache_span_length
    lda #0
    sta cache_span_length+1
    jsr candidate_root_bound
    bcs .bad
    lda sb_reference
    sta cache_span_address
!if signature_bind_zp = signature_bind_work {
    sta signature_root_pointer
}
    lda sb_reference+1
    clc
    adc signature_candidate_page
    sta cache_span_address+1
!if signature_bind_zp = signature_bind_work {
    sta signature_root_pointer+1
    sb_length_pointer = signature_root_pointer
} else {
    sb_length_pointer = cache_span_address
}
    ldy #1
    lda (sb_length_pointer),y
    cmp #2
    bcs .bad
    tax
    dey
    lda (sb_length_pointer),y
    bne .nonempty
    cpx #0
    beq .bad
.nonempty:
    clc
    adc #2
    sta cache_span_length
    bcc +
    inx
+   stx cache_span_length+1
    jsr candidate_root_bound
    bcs .bad
    ldx sb_slot
    jmp verify_cached_code_span
.bad:
    sec
    rts

; Reject a truncated length word or schema before touching candidate
; bytes beyond its checked object extent. The compiler supplies a code
; page that holds the entire candidate.
!zone candidate_root_bound
candidate_root_bound:
    lda sb_reference+1
    cmp #2
    bcs .bad
    lda sb_reference
    clc
    adc cache_span_length
    tay
    lda sb_reference+1
    adc cache_span_length+1
    cmp signature_candidate_size+1
    bne .different_page
    tya
    cmp signature_candidate_size
    beq .equal
.different_page:
    rts
.equal:
    clc
    rts
.bad:
    sec
    rts

