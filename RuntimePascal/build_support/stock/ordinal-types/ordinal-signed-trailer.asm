; V123/V124 place this trailer before the initializer, after any Record
; annex and its old footer. The optional ordinal bytes are followed by
; one low-nibble mask per export/import, a Record-prefix flag and size.
ordinal_wire_record = 1
ordinal_wire_footer_size = 3

ordinal_wire_prefix = ordinal_wire_work
ordinal_wire_offset = ordinal_wire_prefix+2
ordinal_wire_size = ordinal_wire_offset+2
ordinal_wire_flags = ordinal_wire_size+2
ordinal_wire_applies = ordinal_wire_flags+1
ordinal_wire_admitted = ordinal_wire_applies+1
ordinal_wire_import = ordinal_wire_admitted+1
ordinal_wire_groups = ordinal_wire_import+1
ordinal_wire_meta_index = ordinal_wire_groups+1
ordinal_wire_lane = ordinal_wire_meta_index+1
ordinal_wire_position = ordinal_wire_lane+1
ordinal_wire_bits = ordinal_wire_position+1
ordinal_wire_signature = ordinal_wire_bits+1
ordinal_wire_work_end = ordinal_wire_signature+2

!ifndef ordinal_signed_publish_only {
; Input A/X is the initializer boundary computed by the existing Link
; path. Return the preceding typed/Record boundary for the old checks.
; Version and Record-prefix flags let an unchanged V121/V122 image go
; through its existing schema validation.
!zone open_signed_ordinal_trailer
open_signed_ordinal_trailer:
    sta ordinal_wire_prefix
    stx ordinal_wire_prefix+1
    lda #0
    sta ordinal_wire_applies
    sta ordinal_wire_admitted
    sta ordinal_wire_flags
    sta ordinal_wire_size
    sta ordinal_wire_size+1
    sta ordinal_wire_offset
    sta ordinal_wire_offset+1
    lda magic+2
    cmp #object_ordinal_types
    bcs +
    jmp .return
+
    cmp #object_ordinal_types+2
    bcc .version
.bad_header:
    sec
    rts
.version:
    inc ordinal_wire_applies
    lda ordinal_wire_prefix
    sec
    sbc #ordinal_wire_footer_size
    sta ordinal_wire_prefix
    sta ordinal_source
    lda ordinal_wire_prefix+1
    sbc #0
    bcc .bad_header
    cmp #2
    bcs .bad
    sta ordinal_wire_prefix+1
    clc
    adc object_code_page
    bcs .bad
    sta ordinal_source+1
    ldy #0
    lda (ordinal_source),y
    cmp #ordinal_wire_record+1
    bcs .bad
    sta ordinal_wire_flags
    iny
    lda (ordinal_source),y
    sta ordinal_wire_size
    iny
    lda (ordinal_source),y
    cmp #2
    bcs .bad
    sta ordinal_wire_size+1
    lda ordinal_wire_prefix
    sec
    sbc ordinal_wire_size
    sta ordinal_wire_prefix
    lda ordinal_wire_prefix+1
    sbc ordinal_wire_size+1
    bcc .bad
    sta ordinal_wire_prefix+1
    bne .payload
    lda ordinal_wire_prefix
    cmp #3
    bcc .bad
.payload:
    lda ordinal_wire_size
    ora ordinal_wire_size+1
    beq .return
    jsr count_signed_ordinal_groups
    bcs .bad
    lda ordinal_wire_size
    sec
    sbc ordinal_wire_groups
    sta ordinal_wire_size
    lda ordinal_wire_size+1
    sbc #0
    bcc .bad
    sta ordinal_wire_size+1
    ora ordinal_wire_size
    beq .bad
    lda ordinal_wire_prefix
    sta ordinal_wire_offset
    lda ordinal_wire_prefix+1
    sta ordinal_wire_offset+1
.return:
    lda ordinal_wire_prefix
    ldx ordinal_wire_prefix+1
    clc
    rts
.bad:
    sec
    rts
}

count_signed_ordinal_groups:
    lda m_exports
    beq +
    cmp #ordinal_annex_max_exports+1
    bcs +
    ldx m_imports
    cpx #ordinal_annex_max_imports+1
    bcs +
    clc
    adc m_imports
    sta ordinal_wire_groups
    clc
    rts
+   sec
    rts

!ifndef ordinal_signed_publish_only {
; Call after the old typed layout and code-end validators pass. Y is
; the first import marker's offset in meta. Use only checked markers
; and the ordinary scalar nibbles to determine actual lane widths.
!zone validate_signed_ordinal_trailer
validate_signed_ordinal_trailer:
    sty ordinal_wire_import
    lda #0
    sta ordinal_wire_admitted
    lda ordinal_wire_size
    ora ordinal_wire_size+1
    beq .admit
    lda #0
    ldx #ordinal_annex_lane_count-1
-   sta ordinal_annex_lanes,x
    dex
    bpl -
    jsr locate_signed_ordinal_annex
    lda ordinal_source
    clc
    adc ordinal_wire_size
    sta read_signed_ordinal_mask+1
    lda ordinal_source+1
    adc ordinal_wire_size+1
    sta read_signed_ordinal_mask+2
    lda #<(exports+8)
    sta ordinal_wire_meta_index
    lda #0
    sta ordinal_wire_lane
    lda m_exports
    jsr read_signed_ordinal_groups
    bcs .bad
    lda m_imports
    beq .check
    ldx ordinal_wire_import
    stx ordinal_wire_meta_index
    ldx #ordinal_annex_import_bit
    stx ordinal_wire_lane
    jsr read_signed_ordinal_groups
    bcs .bad
.check:
    jsr locate_signed_ordinal_annex
    lda ordinal_wire_size
    ldx ordinal_wire_size+1
    jsr validate_ordinal_annex
    bcs .bad
.admit:
    lda #1
    sta ordinal_wire_admitted
    clc
    rts
.bad:
    sec
    rts

locate_signed_ordinal_annex:
    lda ordinal_wire_offset
    sta ordinal_source
    lda ordinal_wire_offset+1
    clc
    adc object_code_page
    sta ordinal_source+1
    rts

!zone read_signed_ordinal_groups
read_signed_ordinal_groups:
    sta ordinal_wire_groups
.slot:
read_signed_ordinal_mask:
    lda $ffff
    sta ordinal_wire_bits
    beq .advance
    cmp #16
    bcs .bad
    ldy ordinal_wire_meta_index
    lda meta,y
    and #3
    bne .bad
    lda meta,y
    tay
    jsr typed_candidate_descriptor
    sta ordinal_wire_signature
    stx ordinal_wire_signature+1
    jsr read_signed_ordinal_lanes
    bcs .bad
.advance:
    inc read_signed_ordinal_mask+1
    bne +
    inc read_signed_ordinal_mask+2
+   lda ordinal_wire_meta_index
    clc
    adc #10
    sta ordinal_wire_meta_index
    lda ordinal_wire_lane
    clc
    adc #4
    sta ordinal_wire_lane
    dec ordinal_wire_groups
    bne .slot
    clc
    rts
.bad:
    sec
    rts

!zone read_signed_ordinal_lanes
read_signed_ordinal_lanes:
    ldx ordinal_wire_lane
    ldy #0
.lane:
    lsr ordinal_wire_bits
    bcc .next
    cpy #2
    lda ordinal_wire_signature
    bcc +
    lda ordinal_wire_signature+1
+   cpy #1
    beq .high
    cpy #3
    bne .nibble
.high:
    lsr
    lsr
    lsr
    lsr
.nibble:
    and #15
    cmp #1
    beq .width
    cmp #2
    bne .bad
.width:
    cpy #3
    beq .result
    eor #3                     ; word/byte parameter nibble order is reversed
.result:
    ora #$80
    sta ordinal_annex_lanes,x
.next:
    inx
    iny
    cpy #4
    bne .lane
    clc
    rts
.bad:
    sec
    rts
}
