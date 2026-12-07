; The compiler has emitted the ordinary typed and optional Record
; prefix. Add the ordinal appendix, its masks and the V123 footer.
ordinal_signed_publish_capacity = ordinal_signed_publish_work
ordinal_signed_publish_emit = ordinal_signed_publish_capacity+2
ordinal_signed_publish_data = ordinal_signed_publish_emit+2
ordinal_signed_publish_exports = ordinal_signed_publish_data+2
ordinal_signed_publish_imports = ordinal_signed_publish_exports+1
ordinal_signed_publish_mask = ordinal_signed_publish_imports+1
ordinal_signed_publish_marked = ordinal_signed_publish_mask+1
ordinal_signed_publish_dest = ordinal_signed_publish_marked+1
ordinal_signed_publish_work_end = ordinal_signed_publish_dest+2

; A/X is the unused object area after reserving the array initializer.
; ordinal_target points there. The caller has chosen the Record prefix
; flag and will select parity from the final object extent.
!zone publish_signed_ordinal_trailer
publish_signed_ordinal_trailer:
    sta ordinal_signed_publish_capacity
    stx ordinal_signed_publish_capacity+1
    lda ordinal_wire_flags
    cmp #ordinal_wire_record+1
    bcs .bad
    jsr count_signed_ordinal_groups
    bcs .bad
    lda ordinal_target
    sta ordinal_signed_publish_dest
    lda ordinal_target+1
    sta ordinal_signed_publish_dest+1
    sec
    sbc #>object
    cmp #2
    bcs .bad
    tax
    lda ordinal_target
    clc
    adc ordinal_signed_publish_capacity
    txa
    adc ordinal_signed_publish_capacity+1
    cmp #2
    bcs .bad
    jsr plan_signed_ordinal_masks
    bcs .bad
    lda #ordinal_wire_footer_size
    ldx ordinal_signed_publish_marked
    beq .reserve
    clc
    adc ordinal_wire_groups
.reserve:
    eor #$ff
    sec
    adc ordinal_signed_publish_capacity
    pha
    lda ordinal_signed_publish_capacity+1
    adc #$ff
    tax
    pla
    bcc .bad
    jsr publish_ordinal_annex
    bcs .bad
    sta ordinal_signed_publish_emit
    stx ordinal_signed_publish_emit+1
    sta ordinal_signed_publish_data
    stx ordinal_signed_publish_data+1
    jsr append_signed_ordinal_masks
    jsr append_signed_ordinal_footer
    lda ordinal_signed_publish_dest
    sta ordinal_target
    lda ordinal_signed_publish_dest+1
    sta ordinal_target+1
    lda ordinal_signed_publish_emit
    ldx ordinal_signed_publish_emit+1
    clc
    rts
.bad:
    sec
    rts

!zone plan_signed_ordinal_masks
plan_signed_ordinal_masks:
    lda m_exports
    asl
    asl
    sta ordinal_signed_publish_exports
    lda m_imports
    asl
    asl
    ora #ordinal_annex_import_bit
    sta ordinal_signed_publish_imports
    ldx #0
    stx ordinal_signed_publish_marked
.next:
    lda ordinal_annex_lanes,x
    bpl .advance
    cpx ordinal_signed_publish_exports
    bcc .marked
    cpx #ordinal_annex_import_bit
    bcc .bad
    cpx ordinal_signed_publish_imports
    bcs .bad
.marked:
    inc ordinal_signed_publish_marked
.advance:
    inx
    bpl .next
    clc
    rts
.bad:
    sec
    rts

!zone append_signed_ordinal_masks
append_signed_ordinal_masks:
    lda ordinal_signed_publish_emit
    clc
    adc ordinal_target
    sta ordinal_target
    lda ordinal_signed_publish_emit+1
    adc ordinal_target+1
    sta ordinal_target+1
    lda ordinal_signed_publish_marked
    beq .finish
    ldx #0
.export:
    jsr append_signed_ordinal_mask
    cpx ordinal_signed_publish_exports
    bcc .export
    ldx #ordinal_annex_import_bit
.import:
    cpx ordinal_signed_publish_imports
    bcs .length
    jsr append_signed_ordinal_mask
    jmp .import
.length:
    lda ordinal_wire_groups
    clc
    adc ordinal_signed_publish_data
    sta ordinal_signed_publish_data
    bcc .finish
    inc ordinal_signed_publish_data+1
.finish:
    rts

; Four rotates pack the marks in parameter and result order.
append_signed_ordinal_mask:
    ldy #4
.lane:
    lda ordinal_annex_lanes,x
    asl
    ror ordinal_signed_publish_mask
    inx
    dey
    bne .lane
    lda ordinal_signed_publish_mask
    lsr
    lsr
    lsr
    lsr
    sta (ordinal_target),y
    inc ordinal_target
    bne +
    inc ordinal_target+1
+   rts

append_signed_ordinal_footer:
    ldy #0
    lda ordinal_wire_flags
    sta (ordinal_target),y
    iny
    lda ordinal_signed_publish_data
    sta (ordinal_target),y
    clc
    adc #ordinal_wire_footer_size
    sta ordinal_signed_publish_emit
    iny
    lda ordinal_signed_publish_data+1
    sta (ordinal_target),y
    adc #0
    sta ordinal_signed_publish_emit+1
    rts
