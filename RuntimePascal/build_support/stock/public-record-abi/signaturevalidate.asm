; Validate the record groups in a counted typed table. The normal
; typed walk still checks markers, scalar signatures, and array shapes.
; Input: schema_extent ends immediately after the descriptor footer.
; The schema directory has supplied the exact root starts.
; The checked annex walk has released its cursor before this scan.
sv_words = rs_cursor
sv_seen = rs_cursor+1
signature_validate_work_end = signature_layout_work_end

!zone validate_signature_groups
validate_signature_groups:
    lda schema_extent
    sec
    sbc #1
    sta signature_candidate
    lda schema_extent+1
    sbc #0
    bcc .bad_header
    tax
    clc
    adc object_code_page
    sta signature_candidate+1
    ldy #0
    lda (signature_candidate),y
    beq .bad_header
    cmp #record_signature_max_words+1
    bcs .bad_header
    sta sv_words
    tay
    lda signature_candidate
    jsr typed_table_subtract
    bcs .bad_header
    sta signature_candidate
    txa
    adc object_code_page
    sta signature_candidate+1
    lda #0
    sta sv_seen
    beq .next
.bad_header:
    sec
    rts
.next:
    ldy #1
    lda (signature_candidate),y
    tax
    cmp #$50
    bcc .descriptor
    cmp #$70
    bcc .array
.descriptor:
    dey
    lda (signature_candidate),y
    jsr count_record_pointer_positions
    beq .ordinary
    lda sv_words
    asl
    sta signature_layout_available
    jsr validate_record_signature_layout
    bcs .bad
    inc sv_seen
    ldy #1
    lda (signature_candidate),y
    tax
    dey
    lda (signature_candidate),y
    jsr normalize_record_pointer_signature
    jsr typed_signature_check
    bcs .bad
    lda sl_length
    bne .advance
.array:
    lda #4
    bne .advance
.ordinary:
    lda #2
.advance:
    lsr
    sta signature_layout_available
    lda sv_words
    sec
    sbc signature_layout_available
    bcc .bad
    sta sv_words
    beq .finish
    lda signature_layout_available
    asl
    clc
    adc signature_candidate
    sta signature_candidate
    bcc .next
    inc signature_candidate+1
    bne .next
.finish:
    lda sv_seen
    beq .bad
    jmp finish_record_signature_layout
.bad:
    sec
    rts
