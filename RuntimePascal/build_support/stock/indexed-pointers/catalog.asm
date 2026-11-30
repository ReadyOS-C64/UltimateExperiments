; Scalar array ranges are sorted by physical arena offset. Each row has
; base low, exclusive end low, and packed pages and width. Bits 0 and
; 1–2 hold the base and end pages. Bit 3 selects word elements.
pointer_catalog_row_bytes = 3
pointer_catalog_max_rows = 8
pointer_catalog_max_bytes = pointer_catalog_max_rows*pointer_catalog_row_bytes
pointer_catalog_prefix_offset = 3
pointer_catalog_records_offset = pointer_catalog_prefix_offset+1
pointer_catalog_provider = $08
pointer_catalog_marker = $80
pointer_catalog_byte = 0
pointer_catalog_word = 8
pointer_catalog_size = pointer_catalog_work
pointer_row_base = pointer_catalog_work+1
pointer_row_end = pointer_catalog_work+3
pointer_row_flags = pointer_catalog_work+5
pointer_origin = pointer_catalog_work+6
pointer_previous_end = pointer_origin
pointer_target = pointer_catalog_work+8
pointer_subscript = pointer_catalog_work+10
pointer_kind = pointer_catalog_work+12
pointer_catalog_work_bytes = 13

!ifndef pointer_catalog_emitter_only {
!ifndef pointer_catalog_runtime_only {
; A is the catalog size, and pointer_catalog_source addresses its first
; byte. Carry clear means validated. The size is retained for lookup.
!zone validate_pointer_catalog
validate_pointer_catalog:
    cmp #pointer_catalog_max_bytes+1
    bcs .bad
    sta pointer_catalog_size
    tax
    beq .valid
    clc
    adc pointer_catalog_source
    lda pointer_catalog_source+1
    adc #0
    bcs .bad
    ldx #0
    stx pointer_previous_end
    stx pointer_previous_end+1
    ldy #0
.next:
    tya
    clc
    adc #pointer_catalog_row_bytes
    cmp pointer_catalog_size
    beq .read
    bcs .bad
.read:
    jsr read_pointer_catalog_row
    lda pointer_row_flags
    and #$f0
    bne .bad
    lda pointer_row_end+1
    cmp #2
    bcc .check_range
    bne .bad
    lda pointer_row_end
    bne .bad
.check_range:
    lda pointer_row_base
    cmp pointer_previous_end
    lda pointer_row_base+1
    sbc pointer_previous_end+1
    bcc .bad
    lda pointer_row_base
    cmp pointer_row_end
    lda pointer_row_base+1
    sbc pointer_row_end+1
    bcs .bad
    lda pointer_row_flags
    and #pointer_catalog_word
    beq .advance
    lda pointer_row_base
    eor pointer_row_end
    and #1
    bne .bad
.advance:
    lda pointer_row_end
    sta pointer_previous_end
    lda pointer_row_end+1
    sta pointer_previous_end+1
    cpy pointer_catalog_size
    bcc .next
.valid:
    clc
    rts
.bad:
    sec
    rts
}

!ifndef pointer_catalog_validator_only {
; A/X is the existing arena offset, Y is the requested width flag,
; and pointer_subscript holds a 16-bit unsigned element displacement.
; Use only a validated, immutable catalog. Carry clear returns the new
; arena offset in A/X. Carry set returns zero and leaves storage alone.
!zone index_array_pointer
index_array_pointer:
    cpx #2
    bcs .bad
    cpy #pointer_catalog_word
    beq .width
    cpy #pointer_catalog_byte
    bne .bad
.width:
    sta pointer_origin
    stx pointer_origin+1
    sty pointer_kind
index_saved_array_pointer:
    ldx pointer_subscript+1
    cpx #2
    bcs .bad
    lda pointer_subscript
    cpy #pointer_catalog_byte
    beq .add
    cpx #0
    bne .bad
    asl
    bcc .add
    inx
.add:
    clc
    adc pointer_origin
    sta pointer_target
    txa
    adc pointer_origin+1
    cmp #2
    bcc .target_ready
.bad:
    lda #0
    tax
    sec
    rts
.target_ready:
    sta pointer_target+1
    ldy #0
.next:
    cpy pointer_catalog_size
    bcs .bad
    jsr read_pointer_catalog_row
    lda pointer_origin
    cmp pointer_row_base
    lda pointer_origin+1
    sbc pointer_row_base+1
    bcc .bad
    lda pointer_origin
    cmp pointer_row_end
    lda pointer_origin+1
    sbc pointer_row_end+1
    bcs .next
    lda pointer_row_flags
    and #pointer_catalog_word
    cmp pointer_kind
    bne .bad
    cmp #pointer_catalog_word
    bne .check_target
    lda pointer_origin
    eor pointer_row_base
    and #1
    bne .bad
.check_target:
    lda pointer_target
    cmp pointer_row_end
    lda pointer_target+1
    sbc pointer_row_end+1
    bcs .bad
    lda pointer_target
    ldx pointer_target+1
    rts
}

read_pointer_catalog_row:
    lda (pointer_catalog_source),y
    sta pointer_row_base
    iny
    lda (pointer_catalog_source),y
    sta pointer_row_end
    iny
    lda (pointer_catalog_source),y
    iny
    sta pointer_row_flags
    tax
    and #1
    sta pointer_row_base+1
    txa
    lsr
    and #3
    sta pointer_row_end+1
    rts
}
