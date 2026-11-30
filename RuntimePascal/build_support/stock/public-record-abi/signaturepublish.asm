; Scan live export headers in their canonical order. Four routine
; positions per export fit in the fixed compiler root list.
!zone collect_public_signature_roots
collect_public_signature_roots:
    ldx #0
    stx signature_emit_root_count
    stx signature_emit_export
.next:
    ldy signature_emit_export
    lda body_types,y
    jsr signature_export_header
    bcs .advance
    ldx signature_emit_root_count
    ldy #0
.root:
    cpy signature_group_count
    beq .advance
    lda signature_group_roots,y
    sta signature_emit_roots,x
    inx
    iny
    stx signature_emit_root_count
    bne .root
.advance:
    inc signature_emit_export
    lda signature_emit_export
    cmp m_exports
    bcc .next
    rts

; A is the original compiler marker. Skip ordinary fields and state
; accessors, whose descriptor high nibbles can share private result tags.
!zone signature_export_header
signature_export_header:
    cmp #typed_body_marker
    bcc .ordinary
    cmp #typed_body_marker+4*max_exports
    bcs .ordinary
    lsr
    lsr
    sec
    sbc #typed_body_marker/4
    tay
    cpy m_exports
    bcs .ordinary
    lda state_bodies,y
    bne .ordinary
    jsr read_record_signature_header
    clc
    rts
.ordinary:
    sec
    rts

; Replace the single high-byte write in a signed trailer. The legacy
; table writer continues to own import/export markers and shape words.
!zone write_record_signature_result
write_record_signature_result:
    pha
    sty signature_emit_cursor
    lda schema_emit_signature_marker
    jsr signature_export_header
    ldy signature_emit_cursor
    bcs .plain
    lda signature_group_count
    beq .plain
    pla
    lda signature_group_descriptor+1
    jsr put
    lda signature_group_count
    asl
    asl
    adc #4
    sta schema_emit_signature_stride
    ldx #0
.next:
    lda signature_group_roots,x
    jsr put
    lda #0
    jsr put
    inx
    cpx signature_group_count
    bcc .next
    lda signature_group_descriptor+1
    rts
.plain:
    pla
    jmp put

!zone finalize_record_signature_offsets
finalize_record_signature_offsets:
    sta signature_emit_cursor
    lda signature_candidate
    pha
    lda signature_candidate+1
    pha
    lda signature_emit_cursor
    jsr fix_signature_root_offsets
    pla
    sta signature_candidate+1
    pla
    sta signature_candidate
    rts
