; Fix the declaration IDs written by the typed trailer writer. Input A/X
; is the code-relative start of the annex, immediately after the counted
; descriptor table. The encoder's root offsets are relative to the annex.
; A failure discards the candidate before it is visible to Link.
signature_fixup_annex = signature_fixup_work
signature_fixup_left = signature_fixup_annex+2
signature_fixup_size = signature_fixup_left+1
signature_fixup_work_end = signature_fixup_size+1
!ifndef signature_emit_offsets_lo {
    signature_emit_offsets_lo = annex_offsets_lo
    signature_emit_offsets_hi = annex_offsets_hi
}

!zone fix_signature_root_offsets
fix_signature_root_offsets:
    cpx #2
    bcs .bad_header
    sta signature_fixup_annex
    stx signature_fixup_annex+1
    sec
    sbc #1
    sta signature_candidate
    txa
    sbc #0
    bcc .bad_header
    adc #signature_emit_code_page-1  ; the subtraction left carry set
    bcs .bad_header
    sta signature_candidate+1
    ldy #0
    lda (signature_candidate),y
    beq .bad_header
    cmp #record_signature_max_words+1
    bcs .bad_header
    asl
    sta signature_fixup_left
    lda signature_candidate
    sec
    sbc signature_fixup_left
    sta signature_candidate
    bcs .next
    dec signature_candidate+1
    lda signature_candidate+1
    cmp #signature_emit_code_page
    bcs .next
.bad_header:
    sec
    rts
.next:
    ldy #1
    lda (signature_candidate),y
    cmp #$50
    bcc .routine
    cmp #$70
    bcs .routine
    lda #4
    bne .advance
.routine:
    tax
    dey
    lda (signature_candidate),y
    jsr count_record_pointer_positions
    tya
    asl
    adc #2
    cmp signature_fixup_left
    bcc .refs
    bne .invalid
.refs:
    sta signature_fixup_size
    ldy #2
.reference:
    cpy signature_fixup_size
    beq .finished
!ifdef native_string_signature_rows {
    lsr signature_capacity_modes
    bcc .root
    iny
!ifdef native_fixed_array_signatures {
    lda (signature_candidate),y
    beq .next_word
    lda signature_fixup_size
    clc
    adc #2
    cmp signature_fixup_left
    bcc .array_room
    bne .invalid
.array_room:
    sta signature_fixup_size
    iny
    iny
    bne .next_word
} else {
    bcs .next_word
}
.root:
}
    lda (signature_candidate),y
    cmp #record_annex_max_entries
    bcs .invalid
    tax
    iny
    lda (signature_candidate),y
    bne .invalid
    lda signature_emit_offsets_lo,x
    clc
    adc signature_fixup_annex
    pha
    lda signature_emit_offsets_hi,x
    adc signature_fixup_annex+1
    bcs .discard
    cmp #2
    bcs .discard
    sta (signature_candidate),y
    dey
    pla
    sta (signature_candidate),y
    iny
.next_word:
    iny
    bne .reference
.finished:
    lda signature_fixup_size
.advance:
    sta signature_fixup_size
    lda signature_fixup_left
    sec
    sbc signature_fixup_size
    bcc .invalid
    beq .done
    sta signature_fixup_left
    lda signature_candidate
    clc
    adc signature_fixup_size
    sta signature_candidate
!ifdef native_fixed_array_signatures {
    bcc +
    inc signature_candidate+1
    beq .invalid
+   jmp .next
} else {
    bcc .next
    inc signature_candidate+1
    bne .next
}
.discard:
    pla
.invalid:
    sec
    rts
.done:
    clc
    rts
