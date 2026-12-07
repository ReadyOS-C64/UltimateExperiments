; A checked ordinal appendix contains a descriptor count and a binding
; count, then length-prefixed descriptors and (lane, descriptor ID) pairs.
; The existing signature walk supplies the trusted 128-byte lane map.
; An ordinal lane is $81 for a byte or $82 for a word.
ordinal_annex_row_limit = 16
ordinal_annex_lane_count = 128
ordinal_annex_max_exports = 4
ordinal_annex_max_imports = 13
ordinal_annex_import_bit = $40
ordinal_annex_binding_limit = 4*(ordinal_annex_max_exports+ordinal_annex_max_imports)

ordinal_annex_lo = ordinal_annex_work
ordinal_annex_hi = ordinal_annex_lo+ordinal_annex_row_limit
ordinal_annex_sizes = ordinal_annex_hi+ordinal_annex_row_limit
ordinal_annex_widths = ordinal_annex_sizes+ordinal_annex_row_limit
ordinal_annex_base = ordinal_annex_widths+ordinal_annex_row_limit
ordinal_annex_remaining = ordinal_annex_base+2
ordinal_annex_rows = ordinal_annex_remaining+2
ordinal_annex_bindings = ordinal_annex_rows+1
ordinal_annex_row = ordinal_annex_bindings+1
ordinal_annex_size = ordinal_annex_row+1
ordinal_annex_prior = ordinal_annex_size+1
ordinal_annex_live_rows = ordinal_annex_prior+1
ordinal_annex_lane = ordinal_annex_live_rows+1
ordinal_annex_lane_width = ordinal_annex_lane+1
ordinal_annex_find_id = ordinal_annex_lane_width+1
ordinal_annex_compare_bases = ordinal_annex_find_id+1
ordinal_annex_compare_descriptor = ordinal_annex_compare_bases+4
ordinal_annex_compare_size = ordinal_annex_compare_descriptor+2
ordinal_annex_compare_lane = ordinal_annex_compare_size+1
ordinal_annex_work_end = ordinal_annex_compare_lane+1

!ifndef ordinal_annex_publish_only {
!ifndef ordinal_annex_trusted_only {
; A/X is the exact appendix length (up to two pages). The walker borrows
; the two descriptor pointers and restores both original values. The
; appendix and required lane map are read-only on either return path.
!zone validate_ordinal_annex
validate_ordinal_annex:
    sta ordinal_annex_remaining
    stx ordinal_annex_remaining+1
    jsr remember_ordinal_annex
    lda ordinal_target
    pha
    lda ordinal_target+1
    pha
    jsr .validate
    pla
    sta ordinal_target+1
    pla
    sta ordinal_target
    jmp rewind_ordinal_annex

.validate:
    lda ordinal_annex_remaining+1
    cmp #2
    bcc .extent
    bne .bad
    lda ordinal_annex_remaining
    bne .bad
.extent:
    lda ordinal_annex_remaining
    clc
    adc ordinal_source
    lda ordinal_annex_remaining+1
    adc ordinal_source+1
    bcs .bad
    jsr read_ordinal_annex_byte
    bcs .bad
    cmp #1
    bcc .bad
    cmp #ordinal_annex_row_limit+1
    bcs .bad
    sta ordinal_annex_rows
    jsr read_ordinal_annex_byte
    bcs .bad
    cmp #1
    bcc .bad
    cmp #ordinal_annex_binding_limit+1
    bcs .bad
    sta ordinal_annex_bindings
    ldx #0
.row:
    stx ordinal_annex_row
    jsr validate_ordinal_annex_row
    bcs .bad
    ldx ordinal_annex_row
    inx
    cpx ordinal_annex_rows
    bne .row
    lda ordinal_annex_remaining+1
    bne .bad
    lda ordinal_annex_bindings
    asl
    cmp ordinal_annex_remaining
    bne .bad
    jmp validate_ordinal_annex_bindings
.bad:
    sec
    rts

!zone validate_ordinal_annex_row
validate_ordinal_annex_row:
    jsr read_ordinal_annex_byte
    bcs .bad
    sta ordinal_annex_size
    jsr claim_ordinal_annex_bytes
    bcs .bad
    lda ordinal_annex_size
    jsr validate_ordinal_descriptor
    bcs .bad
    ldx ordinal_annex_row
    sta ordinal_annex_widths,x
    lda ordinal_annex_size
    sta ordinal_annex_sizes,x
    lda ordinal_source
    sta ordinal_annex_lo,x
    lda ordinal_source+1
    sta ordinal_annex_hi,x
    jsr check_ordinal_annex_prior_rows
    bcs .bad
    lda ordinal_annex_size
    jmp advance_ordinal_annex
.bad:
    sec
    rts

; A canonical table shares identical descriptors. Enums and their
; subranges with the same owner and name also share one member order.
!zone check_ordinal_annex_prior_rows
check_ordinal_annex_prior_rows:
    ldx ordinal_annex_row
.prior:
    dex
    bmi .unique
    stx ordinal_annex_prior
    lda ordinal_annex_lo,x
    sta ordinal_target
    lda ordinal_annex_hi,x
    sta ordinal_target+1
    lda ordinal_annex_sizes,x
    jsr classify_ordinal_annex_pair
    bcs .bad
    bne .bad
    ldx ordinal_annex_prior
    bpl .prior
.unique:
    clc
    rts
.bad:
    sec
    rts
}
}

; A is the earlier descriptor length and ordinal_annex_size holds the
; candidate length. Both descriptors have passed the wire validator.
; Carry reports conflicting definitions for a nominal type. With carry
; clear, A is one for exact equality or zero for compatible distinct rows.
!zone classify_ordinal_annex_pair
classify_ordinal_annex_pair:
    tax
    cmp ordinal_annex_size
    bne .identity
    jsr compare_validated_ordinal_descriptors
    bcc .duplicate
.identity:
    ldy #0
    lda (ordinal_source),y
    jsr .nominal
    bcc .next
    lda (ordinal_target),y
    jsr .nominal
    bcc .next
    ldy #ordinal_enum_names
.name:
    lda (ordinal_source),y
    cmp (ordinal_target),y
    bne .next
    iny
    cpy #ordinal_enum_count
    bne .name
    txa
    cmp ordinal_annex_size
    bne .bad
.member:
    lda (ordinal_source),y
    cmp (ordinal_target),y
    bne .bad
    iny
    cpy ordinal_annex_size
    bne .member
.next:
    lda #0
    clc
    rts
.duplicate:
    lda #1
    clc
    rts
.nominal:
    cmp #ordinal_enum
    beq .same
    cmp #ordinal_enum_range
    beq .same
    clc
    rts
.same:
    sec
    rts
.bad:
    sec
    rts

!ifndef ordinal_annex_publish_only {
!ifndef ordinal_annex_trusted_only {
!zone validate_ordinal_annex_bindings
validate_ordinal_annex_bindings:
    ldx #0
    stx ordinal_annex_live_rows
.lane:
    lda ordinal_annex_lanes,x
    bpl .next
    and #$7f
    sta ordinal_annex_lane_width
    stx ordinal_annex_lane
    jsr read_ordinal_annex_byte
    bcs .bad
    cmp ordinal_annex_lane
    bne .bad
    jsr read_ordinal_annex_byte
    bcs .bad
    tax
    beq .bad
    cpx ordinal_annex_rows
    bcc .known
    bne .bad
.known:
    dex
    lda ordinal_annex_widths,x
    cmp ordinal_annex_lane_width
    bne .bad
    cpx ordinal_annex_live_rows
    bcc .used
    bne .bad
    inc ordinal_annex_live_rows
.used:
    ldx ordinal_annex_lane
.next:
    inx
    cpx #4*ordinal_annex_max_exports
    bne +
    ldx #ordinal_annex_import_bit
+   cpx #ordinal_annex_import_bit+4*ordinal_annex_max_imports
    bne .lane
    lda ordinal_annex_remaining
    bne .bad
    lda ordinal_annex_live_rows
    cmp ordinal_annex_rows
    bne .bad
    clc
    rts
.bad:
    sec
    rts

read_ordinal_annex_byte:
    lda #1
    jsr claim_ordinal_annex_bytes
    bcs +
    ldy #0
    lda (ordinal_source),y
    pha
    lda #1
    jsr advance_ordinal_annex
    pla
+   rts

; Capacity failures only affect validation scratch. The initial extent
; check assures every claimed advance has a nonwrapped destination.
claim_ordinal_annex_bytes:
    eor #$ff
    sec
    adc ordinal_annex_remaining
    sta ordinal_annex_remaining
    lda ordinal_annex_remaining+1
    adc #$ff
    sta ordinal_annex_remaining+1
    bcs +
    sec
    rts
+   clc
    rts
}

advance_ordinal_annex:
    clc
    adc ordinal_source
    sta ordinal_source
    bcc +
    inc ordinal_source+1
+   clc
    rts

remember_ordinal_annex:
    lda ordinal_source
    sta ordinal_annex_base
    lda ordinal_source+1
    sta ordinal_annex_base+1
    rts

rewind_ordinal_annex:
    lda ordinal_annex_base
    sta ordinal_source
    lda ordinal_annex_base+1
    sta ordinal_source+1
    rts

; Resolve a position in an immutable appendix after successful admission.
; A is the lane. Return the descriptor through ordinal_source and the
; length in Y. An unbound lane preserves ordinal_source and sets carry.
!zone find_ordinal_annex_lane
find_ordinal_annex_lane:
    sta ordinal_annex_lane
    jsr remember_ordinal_annex
    ldy #0
    lda (ordinal_source),y
    tax
    iny
    lda (ordinal_source),y
    sta ordinal_annex_bindings
    lda #2
    jsr advance_ordinal_annex
.skip_row:
    jsr skip_ordinal_annex_row
    dex
    bne .skip_row
.next:
    ldy #0
    lda ordinal_annex_lane
    cmp (ordinal_source),y
    beq .found
    bcc .missing
    lda #2
    jsr advance_ordinal_annex
    dec ordinal_annex_bindings
    bne .next
.missing:
    sec
    jmp rewind_ordinal_annex
.found:
    iny
    lda (ordinal_source),y
    sta ordinal_annex_find_id
    jsr rewind_ordinal_annex
    lda #2
    jsr advance_ordinal_annex
.find_row:
    dec ordinal_annex_find_id
    beq .descriptor
    jsr skip_ordinal_annex_row
    jmp .find_row
.descriptor:
    ldy #0
    lda (ordinal_source),y
    tay
    lda #1
    jmp advance_ordinal_annex

skip_ordinal_annex_row:
    ldy #0
    lda (ordinal_source),y
    clc
    adc #1
    jmp advance_ordinal_annex

; A/X identify the respective exported/imported lanes in two admitted
; appendices. Compare the canonical ordinal types and preserve both
; input pointers. A missing lane or a different type sets carry.
!ifndef ordinal_annex_trusted_only {
!zone compare_ordinal_annex_lanes
compare_ordinal_annex_lanes:
    pha
    stx ordinal_annex_compare_lane
    ldx #3
.save:
    lda ordinal_source,x
    sta ordinal_annex_compare_bases,x
    dex
    bpl .save
    pla
    jsr find_ordinal_annex_lane
    bcs .restore
    sty ordinal_annex_compare_size
    lda ordinal_source
    sta ordinal_annex_compare_descriptor
    lda ordinal_source+1
    sta ordinal_annex_compare_descriptor+1
    lda ordinal_target
    sta ordinal_source
    lda ordinal_target+1
    sta ordinal_source+1
    lda ordinal_annex_compare_lane
    jsr find_ordinal_annex_lane
    bcs .restore
    cpy ordinal_annex_compare_size
    bne .bad
    lda ordinal_source
    sta ordinal_target
    lda ordinal_source+1
    sta ordinal_target+1
    lda ordinal_annex_compare_descriptor
    sta ordinal_source
    lda ordinal_annex_compare_descriptor+1
    sta ordinal_source+1
    tya
    jsr compare_validated_ordinal_descriptors
    jmp .restore
.bad:
    sec
.restore:
    ldx #3
-   lda ordinal_annex_compare_bases,x
    sta ordinal_source,x
    dex
    bpl -
    rts
}
}

!if ordinal_target <> ordinal_source+2 {
    !error "Ordinal annex compare requires adjacent zero-page pointer pairs"
}
