; Map one checked published export to the caller's four Parse lanes.
; A is the native one-based gate marker and ordinal_source points to its
; module's admitted appendix. Both pointers return unchanged. No live
; descriptor or lane is added if any of the four bindings cannot fit.
!zone materialize_ordinal_export_row
materialize_ordinal_export_row:
    tax
    jsr .clear
    lda ordinal_source
    sta .source_lo+1
    lda ordinal_source+1
    sta .source_hi+1
    txa
!ifdef ordinal_public_named_types {
    bmi .upper_marker
.gate:
}
    cmp #4
    bcc .invalid
    cmp #typed_body_marker
    bcs .invalid
    and #3
    bne .invalid
    txa
    sec
    sbc #4
    and #$0c
    sta .lane+1
    lda ordinal_descriptor_count
    sta .orig_count+1
    lda #0
    sta .position+1
.lane:
    lda #0
    jsr find_ordinal_annex_lane
    bcs .next
    tya
    jsr materialize_ordinal_descriptor
    bcs .failed
.position:
    ldx #0
    sta ordinal_import_row,x
.next:
    jsr .restore_source
    inc .lane+1
    inc .position+1
    lda .position+1
    cmp #4
    bcc .lane
    clc
    rts
.failed:
.orig_count:
    lda #0
    sta ordinal_descriptor_count
    jsr .restore_source
    jsr .clear
.invalid:
    sec
    rts
.restore_source:
.source_lo:
    lda #0
    sta ordinal_source
.source_hi:
    lda #0
    sta ordinal_source+1
    rts
.clear:
    lda #0
    sta ordinal_import_row
    sta ordinal_import_row+1
    sta ordinal_import_row+2
    sta ordinal_import_row+3
    rts

!ifdef ordinal_public_named_types {
.upper_marker:
    cmp #$90
    bcc .gate
    lda #0
    sta .name_lane+1
.name_lane:
    lda #0
    jsr find_ordinal_annex_lane
    bcs .next_name
    sty .length+1
    ldy #0
    lda (ordinal_source),y
    cmp #ordinal_enum
    bne .next_name
    ldy #ordinal_enum_names
    ldx #0
.name_byte:
    lda import_name,x
    cmp (ordinal_source),y
    bne .next_name
    iny
    inx
    cpx #2*ordinal_name_bytes
    bne .name_byte
.length:
    lda #0
    jsr materialize_ordinal_descriptor
    bcs .name_done
    sta ordinal_import_row
.name_done:
    jmp .restore_source
.next_name:
    jsr .restore_source
    inc .name_lane+1
    lda .name_lane+1
    cmp #4*ordinal_annex_max_exports
    bcc .name_lane
    clc
    rts
}
