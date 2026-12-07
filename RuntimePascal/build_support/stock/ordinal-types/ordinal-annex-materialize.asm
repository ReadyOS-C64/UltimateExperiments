; Bind an admitted ordinal descriptor to the Parse arena. The arena
; uses byte offsets to [length][base-ref][descriptor] records.
ordinal_materialize_pointers = ordinal_materialize_work
ordinal_materialize_ref = ordinal_materialize_pointers+4
ordinal_materialize_root = ordinal_materialize_ref+1
ordinal_materialize_end = ordinal_materialize_root+1
ordinal_materialize_width = ordinal_materialize_end+1
ordinal_materialize_kind = ordinal_materialize_width+1
ordinal_materialize_synth = ordinal_materialize_kind+1
ordinal_materialize_scan = ordinal_materialize_synth+1
ordinal_materialize_prior = ordinal_materialize_scan+1
ordinal_materialize_length = ordinal_materialize_prior+1
ordinal_materialize_work_end = ordinal_materialize_length+1

; The caller supplies an immutable admitted annex and A is its lane.
; Return A=Parse descriptor offset and X=storage width, restoring both
; pointer pairs. Failure preserves the old arena and sets carry.
!zone materialize_ordinal
materialize_ordinal_annex_lane:
    pha
    jsr .save
    pla
    jsr find_ordinal_annex_lane
    bcs .restore
    tya
    jmp .candidate

; A is the exact length of a canonical descriptor at ordinal_source.
materialize_ordinal_descriptor:
    pha
    jsr .save
    pla
.candidate:
    jsr plan_ordinal_materialization
    bcs .restore
    lda ordinal_materialize_end
    cmp ordinal_descriptor_count
    beq .unchanged
    jsr commit_ordinal_materialization
.unchanged:
    clc
.restore:
    ldx #3
-   lda ordinal_materialize_pointers,x
    sta ordinal_source,x
    dex
    bpl -
    lda ordinal_materialize_ref
    ldx ordinal_materialize_width
    rts
.save:
    ldx #3
-   lda ordinal_source,x
    sta ordinal_materialize_pointers,x
    dex
    bpl -
    rts

!zone plan_ordinal_materialization
plan_ordinal_materialization:
    sta ordinal_annex_size
    jsr validate_ordinal_descriptor
    bcs .bad
    sta ordinal_materialize_width
    ldy #0
    lda (ordinal_source),y
    sta ordinal_materialize_kind
    lda ordinal_descriptor_count
    sta ordinal_materialize_end
    lda #0
    sta ordinal_materialize_ref
    sta ordinal_materialize_root
    sta ordinal_materialize_synth
    jsr scan_ordinal_materialization
    bcs .bad
    ldx ordinal_materialize_ref
    beq +
    jmp check_existing_ordinal_root
+
    lda ordinal_materialize_kind
    cmp #ordinal_enum_range
    bne .row
    lda ordinal_materialize_root
    bne .row
    jsr reserve_ordinal_materialization
    bcs .bad
    sta ordinal_materialize_root
    sta ordinal_materialize_synth
.row:
    jsr reserve_ordinal_materialization
    bcs .bad
    sta ordinal_materialize_ref
    ldx ordinal_materialize_kind
    cpx #ordinal_enum
    bne +
    sta ordinal_materialize_root
+
    jmp check_ordinal_materialization_source
.bad:
    sec
    rts

; Walk canonical arena boundaries. Equal descriptors share their first
; existing ref. A full enum with the same identity can anchor a range.
!zone scan_ordinal_materialization
scan_ordinal_materialization:
    lda #0
    sta ordinal_materialize_scan
.next:
    lda ordinal_materialize_scan
    cmp ordinal_descriptor_count
    beq .done
    jsr read_ordinal_materialization_row
    bcs .bad
    jsr classify_ordinal_annex_pair
    bcs .bad
    beq .root
    lda ordinal_materialize_ref
    bne .root
    lda ordinal_materialize_prior
    sta ordinal_materialize_ref
.root:
    lda ordinal_materialize_kind
    cmp #ordinal_enum_range
    bne .next
    lda ordinal_materialize_root
    bne .next
    jsr same_ordinal_materialization_root
    bcs .next
    jsr check_ordinal_materialization_root
    bcs .bad
    lda ordinal_materialize_prior
    sta ordinal_materialize_root
    bne .next
.done:
    clc
    rts
.bad:
    sec
    rts

; Load a descriptor at the next checked arena boundary. A returns length.
!zone read_ordinal_materialization_row
read_ordinal_materialization_row:
    tay
    lda ordinal_buffer,y
    cmp #ordinal_bounds_bytes
    bcc .bad
    sta ordinal_materialize_length
    tya
    clc
    adc #2
    bcs .bad
    sta ordinal_materialize_prior
    sta ordinal_target
    adc ordinal_materialize_length
    bcs .bad
    cmp ordinal_descriptor_count
    beq .contained
    bcs .bad
.contained:
    sta ordinal_materialize_scan
    lda #>ordinal_buffer
    sta ordinal_target+1
    ldy #0
    lda (ordinal_target),y
    cmp #ordinal_enum
    beq .nominal
    cmp #ordinal_enum_range
    bne .ready
.nominal:
    lda ordinal_materialize_length
    cmp #ordinal_enum_members+ordinal_name_bytes
    bcc .bad
.ready:
    lda ordinal_materialize_length
    clc
    rts
.bad:
    sec
    rts

; A matching full enum of equal length shares the owner's name and
; the entire member tail. The current candidate is already checked.
!zone same_ordinal_materialization_root
same_ordinal_materialization_root:
    ldy #0
    lda (ordinal_target),y
    cmp #ordinal_enum
    bne .bad
    lda ordinal_materialize_length
    cmp ordinal_annex_size
    bne .bad
    ldy #ordinal_enum_names
.member:
    lda (ordinal_source),y
    cmp (ordinal_target),y
    bne .bad
    iny
    cpy ordinal_annex_size
    bne .member
    clc
    rts
.bad:
    sec
    rts

!zone check_ordinal_materialization_root
check_ordinal_materialization_root:
    ldx ordinal_materialize_prior
    txa
    cmp ordinal_buffer-1,x
    bne .bad
    lda ordinal_source
    pha
    lda ordinal_source+1
    pha
    lda ordinal_target
    sta ordinal_source
    lda ordinal_target+1
    sta ordinal_source+1
    lda ordinal_materialize_length
    jsr validate_ordinal_descriptor
    pla
    sta ordinal_source+1
    pla
    sta ordinal_source
    rts
.bad:
    sec
    rts

; An interned row must still have the right declaration metadata.
; Check its actual root even when an earlier equivalent enum exists.
!zone check_existing_ordinal_root
check_existing_ordinal_root:
    lda ordinal_buffer-1,x
    ldy ordinal_materialize_kind
    cpy #ordinal_enum
    beq .self
    cpy #ordinal_enum_range
    beq .range
    cmp #0
    bne .bad
    clc
    rts
.self:
    cmp ordinal_materialize_ref
    bne .bad
    clc
    rts
.range:
    cmp #0
    beq .bad
    sta ordinal_materialize_root
    lda #0
    sta ordinal_materialize_scan
.next:
    lda ordinal_materialize_scan
    cmp ordinal_descriptor_count
    beq .bad
    jsr read_ordinal_materialization_row
    bcs .bad
    lda ordinal_materialize_prior
    cmp ordinal_materialize_root
    bne .next
    jsr same_ordinal_materialization_root
    bcs .bad
    jmp check_ordinal_materialization_root
.bad:
    sec
    rts

; Check that neither prospective write overlaps the candidate bytes.
; An already interned id needs no copy and can point into this arena.
!zone check_ordinal_materialization_source
check_ordinal_materialization_source:
    lda ordinal_source+1
    cmp #>ordinal_buffer
    bcc .last
    bne .ready
    lda ordinal_source
    cmp ordinal_materialize_end
    bcs .ready
.last:
    lda ordinal_annex_size
    sec
    sbc #1
    clc
    adc ordinal_source
    tax
    lda ordinal_source+1
    adc #0
    cmp #>ordinal_buffer
    bcc .ready
    bne .bad
    cpx ordinal_descriptor_count
    bcs .bad
.ready:
    clc
    rts
.bad:
    sec
    rts

reserve_ordinal_materialization:
    lda ordinal_materialize_end
    clc
    adc #2
    bcs +
    tax
    adc ordinal_annex_size
    bcs +
    sta ordinal_materialize_end
    txa
+   rts

; Both prospective extents have been checked. Write the synthesized
; enum only when the range has no existing root and append the actual
; descriptor after it. Publish the used extent after both copies.
!zone commit_ordinal_materialization
commit_ordinal_materialization:
    ldx ordinal_materialize_synth
    beq .actual
    jsr .header
    ldy #0
    lda #ordinal_enum
    sta (ordinal_target),y
    lda #0
    iny
    sta (ordinal_target),y
    iny
    sta (ordinal_target),y
    ldy #ordinal_upper+1
    sta (ordinal_target),y
    ldy #ordinal_enum_count
    lda (ordinal_source),y
    sec
    sbc #1
    ldy #ordinal_upper
    sta (ordinal_target),y
    ldy #ordinal_enum_names
    jsr .copy
.actual:
    ldx ordinal_materialize_ref
    jsr .header
    ldy #0
    jsr .copy
    lda ordinal_materialize_end
    sta ordinal_descriptor_count
    rts
.header:
    lda ordinal_annex_size
    sta ordinal_buffer-2,x
    lda ordinal_materialize_root
    sta ordinal_buffer-1,x
    stx ordinal_target
    lda #>ordinal_buffer
    sta ordinal_target+1
    rts
.copy:
    lda (ordinal_source),y
    sta (ordinal_target),y
    iny
    cpy ordinal_annex_size
    bne .copy
    rts

!if <ordinal_buffer {
    !error "The ordinal declaration arena must start on a page boundary"
}
