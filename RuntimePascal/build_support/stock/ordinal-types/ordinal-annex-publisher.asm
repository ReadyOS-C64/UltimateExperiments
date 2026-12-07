; Publish from the Parse arena's [length][base-ref][descriptor] records.
; ordinal_publish_lane_refs contains each descriptor's body offset.
; The lane map and arena are immutable for the duration of publication.
ordinal_publish_bindings = ordinal_publish_work
ordinal_publish_pointers = ordinal_publish_bindings+ordinal_annex_binding_limit
ordinal_publish_capacity = ordinal_publish_pointers+4
ordinal_publish_extent = ordinal_publish_capacity+2
ordinal_publish_end = ordinal_publish_extent+2
ordinal_publish_ref = ordinal_publish_end+1
ordinal_publish_found = ordinal_publish_ref+1
ordinal_publish_root = ordinal_publish_found+1
ordinal_publish_step = ordinal_publish_root+1
ordinal_publish_bind_index = ordinal_publish_step+1
ordinal_publish_work_end = ordinal_publish_bind_index+1

; A/X is capacity and ordinal_target is the output. Return the written
; size in A/X, including zero when no ordinal lane is present. Admission
; scratch is shared with the annex validator. Preserve both pointers.
; The caller provides output disjoint from scratch and lane maps.
!zone publish_ordinal_annex
publish_ordinal_annex:
    sta ordinal_publish_capacity
    stx ordinal_publish_capacity+1
    ldx #3
.save:
    lda ordinal_source,x
    sta ordinal_publish_pointers,x
    dex
    bpl .save
    jsr plan_ordinal_publication
    bcs .restore
    lda ordinal_annex_bindings
    beq .empty
    jsr check_ordinal_publication_target
    bcs .restore
    jsr write_ordinal_publication
    clc
    bcc .restore
.empty:
    sta ordinal_publish_extent
.restore:
    ldx #3
-   lda ordinal_publish_pointers,x
    sta ordinal_source,x
    dex
    bpl -
    lda ordinal_publish_extent
    ldx ordinal_publish_extent+1
    rts

!zone plan_ordinal_publication
plan_ordinal_publication:
    ldx #0
    stx ordinal_annex_rows
    stx ordinal_annex_bindings
    stx ordinal_publish_extent+1
    lda #2
    sta ordinal_publish_extent
.lane:
    lda ordinal_annex_lanes,x
    bmi .ordinal
    lda ordinal_publish_lane_refs,x
    bne .bad
    beq .next
.ordinal:
    cpx #ordinal_annex_import_bit+4*ordinal_annex_max_imports
    bcs .bad
    cpx #4*ordinal_annex_max_exports
    bcc .required
    cpx #ordinal_annex_import_bit
    bcc .bad
.required:
    stx ordinal_annex_lane
    and #$7f
    sta ordinal_annex_lane_width
    lda ordinal_publish_lane_refs,x
    jsr plan_ordinal_binding
    bcs .bad
    ldx ordinal_annex_lane
.next:
    inx
    bpl .lane
    clc
    rts
.bad:
    sec
    rts

!zone plan_ordinal_binding
plan_ordinal_binding:
    ldx ordinal_annex_rows
.same_ref:
    dex
    bmi .different_ref
    cmp ordinal_annex_lo,x
    bne .same_ref
    lda ordinal_annex_widths,x
    cmp ordinal_annex_lane_width
    bne .bad
    beq .bind
.different_ref:
    jsr locate_ordinal_publish_row
    bcs .bad
    sta ordinal_annex_size
    sty ordinal_source
    lda #>ordinal_buffer
    sta ordinal_source+1
    lda ordinal_annex_size
    jsr validate_ordinal_descriptor
    bcs .bad
    cmp ordinal_annex_lane_width
    bne .bad
    jsr validate_ordinal_arena_root
    bcs .bad
    ldx ordinal_annex_rows
.prior:
    dex
    bmi .add
    stx ordinal_annex_prior
    lda ordinal_annex_lo,x
    sta ordinal_target
    lda #>ordinal_buffer
    sta ordinal_target+1
    lda ordinal_annex_sizes,x
    jsr classify_ordinal_annex_pair
    bcs .bad
    ldx ordinal_annex_prior
    cmp #0
    beq .prior
    bne .bind
.add:
    ldx ordinal_annex_rows
    cpx #ordinal_annex_row_limit
    bcs .bad
    lda ordinal_source
    sta ordinal_annex_lo,x
    lda ordinal_annex_lane_width
    sta ordinal_annex_widths,x
    lda ordinal_annex_size
    sta ordinal_annex_sizes,x
    inc ordinal_annex_rows
    clc
    adc #1
    jsr add_ordinal_publication_bytes
.bind:
    txa
    clc
    adc #1
    ldy ordinal_annex_bindings
    sta ordinal_publish_bindings,y
    inc ordinal_annex_bindings
    lda #2
    jmp add_ordinal_publication_bytes
.bad:
    sec
    rts

; Every descriptor begins at a record boundary within the used extent.
; Return A=length and Y=descriptor offset. Keep both descriptor pointers.
!zone locate_ordinal_publish_row
locate_ordinal_publish_row:
    sta ordinal_publish_ref
    ldy #0
    sty ordinal_publish_found
.next:
    cpy ordinal_descriptor_count
    beq .done
    lda ordinal_buffer,y
    cmp #ordinal_bounds_bytes
    bcc .bad
    sta ordinal_publish_step
    tya
    clc
    adc #2
    bcs .bad
    tax
    adc ordinal_publish_step
    bcs .bad
    cmp ordinal_descriptor_count
    beq .inside
    bcs .bad
.inside:
    pha
    cpx ordinal_publish_ref
    bne .advance
    lda ordinal_publish_step
    sta ordinal_publish_found
    lda ordinal_buffer-1,x
    sta ordinal_publish_root
.advance:
    pla
    tay
    bne .next
.done:
    lda ordinal_publish_found
    beq .bad
    ldy ordinal_publish_ref
    clc
    rts
.bad:
    sec
    rts

; A full enum points to itself. A numeric subrange has no enum root.
; An enum subrange references a full enum with the same owner and members.
!zone validate_ordinal_arena_root
validate_ordinal_arena_root:
    ldy #0
    lda (ordinal_source),y
    cmp #ordinal_enum
    beq .self
    cmp #ordinal_enum_range
    beq .parent
    lda ordinal_publish_root
    beq .ready
    bne .bad
.self:
    lda ordinal_publish_root
    cmp ordinal_source
    beq .ready
    bne .bad
.parent:
    lda ordinal_publish_root
    jsr locate_ordinal_publish_row
    bcs .bad
    cmp ordinal_annex_size
    bne .bad
    cpy ordinal_publish_root
    bne .bad
    sty ordinal_target
    lda #>ordinal_buffer
    sta ordinal_target+1
    lda ordinal_source
    pha
    lda ordinal_target
    sta ordinal_source
    lda ordinal_annex_size
    jsr validate_ordinal_descriptor
    pla
    sta ordinal_source
    bcs .bad
    ldy #0
    lda (ordinal_target),y
    cmp #ordinal_enum
    bne .bad
    ldy #ordinal_enum_names
.member:
    lda (ordinal_source),y
    cmp (ordinal_target),y
    bne .bad
    iny
    cpy ordinal_annex_size
    bne .member
.ready:
    clc
    rts
.bad:
    sec
    rts

add_ordinal_publication_bytes:
    clc
    adc ordinal_publish_extent
    sta ordinal_publish_extent
    bcc +
    inc ordinal_publish_extent+1
+   clc
    rts

!zone check_ordinal_publication_target
check_ordinal_publication_target:
    lda ordinal_publish_capacity+1
    cmp ordinal_publish_extent+1
    bne .compare
    lda ordinal_publish_capacity
    cmp ordinal_publish_extent
.compare:
    bcc .bad
    lda ordinal_publish_pointers+2
    sta ordinal_target
    clc
    adc ordinal_publish_extent
    sta ordinal_publish_end
    lda ordinal_publish_pointers+3
    sta ordinal_target+1
    adc ordinal_publish_extent+1
    bcs .bad
    ldx ordinal_target+1
    cpx #>ordinal_buffer
    bcc .ends_first
    bne .ready
    ldx ordinal_target
    cpx ordinal_descriptor_count
    bcs .ready
.ends_first:
    cmp #>ordinal_buffer
    bcc .ready
    bne .bad
    lda ordinal_publish_end
    bne .bad
.ready:
    clc
    rts
.bad:
    sec
    rts

; Everything fits and all table entries are complete. Commit without
; another validation pass or a second full appendix buffer.
!zone write_ordinal_publication
write_ordinal_publication:
    ldy #0
    lda ordinal_annex_rows
    sta (ordinal_target),y
    iny
    lda ordinal_annex_bindings
    sta (ordinal_target),y
    lda #2
    jsr advance_ordinal_publication_target
    ldx #0
    lda #>ordinal_buffer
    sta ordinal_source+1
.descriptor:
    ldy #0
    lda ordinal_annex_sizes,x
    sta ordinal_annex_size
    sta (ordinal_target),y
    lda #1
    jsr advance_ordinal_publication_target
    lda ordinal_annex_lo,x
    sta ordinal_source
.byte:
    lda (ordinal_source),y
    sta (ordinal_target),y
    iny
    cpy ordinal_annex_size
    bne .byte
    tya
    jsr advance_ordinal_publication_target
    inx
    cpx ordinal_annex_rows
    bne .descriptor
    ldx #0
    stx ordinal_publish_bind_index
.lane:
    lda ordinal_annex_lanes,x
    bpl .next
    ldy #0
    txa
    sta (ordinal_target),y
    ldy ordinal_publish_bind_index
    lda ordinal_publish_bindings,y
    ldy #1
    sta (ordinal_target),y
    inc ordinal_publish_bind_index
    lda #2
    jsr advance_ordinal_publication_target
.next:
    inx
    bpl .lane
    rts

advance_ordinal_publication_target:
    clc
    adc ordinal_target
    sta ordinal_target
    bcc +
    inc ordinal_target+1
+   rts

!if <ordinal_buffer {
    !error "The ordinal declaration arena must start on a page boundary"
}
