; Emit the public record names in interface declaration order. Each
; canonical root is encoded once and a public alias shares its offset.
; A/X is capacity, Y is the exclusive interface declaration ordinal.
; record_annex_source points to staging and record_schema_other is the
; defining module. Return the used length in A/X or carry set on error.
annex_bound = record_annex_work_end
annex_declaration = annex_bound+1
annex_root = annex_declaration+1
!ifdef record_signature_emit {
    annex_signature_index = annex_root+1
    record_annex_encode_work_end = annex_signature_index+1
} else {
    record_annex_encode_work_end = annex_root+1
}

!zone encode_record_annex
encode_record_annex:
    sty annex_bound
    pha
    txa
    pha
    tsx
    inx
    inx
    stx annex_saved_sp
    pla
    tax
    lda record_annex_source
    sta record_schema_source
    lda record_annex_source+1
    sta record_schema_source+1
    pla
    jsr record_schema_bounds
    bcc +
    jmp record_annex_invalid
+   lda rs_end
    sta annex_end
    lda rs_end+1
    sta annex_end+1
    ldx annex_bound
    cpx #record_annex_max_entries+1
    bcs .bad_bound
    cpx record_schema_parse_count
    bcc .count_start
    beq .count_start
.bad_bound:
    jmp record_annex_invalid
.count_start:
    lda #0
    sta annex_count
.count:
    cpx #0
    beq .counted
    dex
    lda record_schema_parse_types,x
    cmp #record_schema_parse_kind
    bne .count
    inc annex_count
    bne .count
.counted:
!ifdef record_signature_emit {
    lda #1
    sta annex_header_bytes
    lda record_annex_signed
    beq .ordinary
    lda signature_emit_root_count
    beq .bad_bound
    cmp #record_annex_max_entries+1
    bcs .bad_bound
    inc annex_header_bytes
    bne .header
.ordinary:
}
    lda annex_count
    bne .header
    clc
    rts
.header:
!ifdef record_signature_emit {
    lda annex_count
}
    asl
    sta annex_span
    asl
    asl
    clc
    adc annex_span
!ifdef record_signature_emit {
    adc annex_header_bytes
} else {
    adc #1
}
    clc
    adc record_annex_source
    sta annex_cursor
    lda record_annex_source+1
    adc #0
    bcs .invalid
    sta annex_cursor+1
    jsr annex_remaining
    bcc .invalid
    ldy #0
    lda annex_count
    sta (record_annex_source),y
!ifdef record_signature_emit {
    lda record_annex_signed
    beq +
    iny
    lda #0
    sta (record_annex_source),y
+
}
    lda record_annex_source
    clc
!ifdef record_signature_emit {
    adc annex_header_bytes
} else {
    adc #1
}
    sta annex_entry
    lda record_annex_source+1
    adc #0
    sta annex_entry+1
    lda #$ff
    ldx #record_annex_max_entries
-   sta annex_offsets_hi-1,x
    dex
    bne -
    stx annex_declaration
.next:
    ldx annex_declaration
    cpx annex_bound
    beq .done
    lda record_schema_parse_types,x
    cmp #record_schema_parse_kind
    bne .advance
    jsr write_annex_entry
.advance:
    inc annex_declaration
    bne .next
.done:
!ifdef record_signature_emit {
    lda record_annex_signed
    beq +
    jsr encode_signature_roots
+
}
    lda annex_cursor
    sec
    sbc record_annex_source
    pha
    lda annex_cursor+1
    sbc record_annex_source+1
    tax
    pla
    clc
    rts
.invalid:
    jmp record_annex_invalid

!zone write_annex_entry
write_annex_entry:
    txa
    asl
    asl
    asl
    tax
    ldy #0
.name:
    lda record_schema_parse_names,x
    sta (annex_entry),y
    inx
    iny
    cpy #record_schema_name_bytes
    bne .name
    ldx annex_declaration
!ifdef record_signature_emit {
    jsr remember_annex_root
} else {
    lda annex_saved_sp
    sta rs_saved_sp
    jsr canonical_record_declaration
    stx annex_root
    lda annex_offsets_hi,x
    bpl .reference
    lda annex_cursor
    sec
    sbc record_annex_source
    sta annex_offsets_lo,x
    lda annex_cursor+1
    sbc record_annex_source+1
    sta annex_offsets_hi,x
    jsr write_annex_schema
    ldx annex_root
.reference:
}
    ldy #record_schema_name_bytes
    lda annex_offsets_lo,x
    sta (annex_entry),y
    iny
    lda annex_offsets_hi,x
    sta (annex_entry),y
    lda annex_entry
    clc
    adc #record_annex_entry_bytes
    sta annex_entry
    bcc +
    inc annex_entry+1
+   rts

!ifdef record_signature_emit {
; The caller lists the Parse declaration IDs used by the final descriptor
; table in first-use order. Existing names and repeated IDs share offsets.
encode_signature_roots:
    lda #0
    sta annex_unnamed
    sta annex_signature_index
.next:
    ldy annex_signature_index
    ldx signature_emit_roots,y
    cpx #record_annex_max_entries
    bcs .invalid
    txa
    pha
    jsr remember_annex_root
    bcc +
    inc annex_unnamed
+
    pla
    tay
    lda annex_offsets_lo,x
    sta annex_offsets_lo,y
    lda annex_offsets_hi,x
    sta annex_offsets_hi,y
    inc annex_signature_index
    lda annex_signature_index
    cmp signature_emit_root_count
    bcc .next
    ldy #1
    lda annex_unnamed
    sta (record_annex_source),y
    rts
.invalid:
    jmp record_annex_invalid

; Return the canonical declaration in X. Carry is set for a new packet.
remember_annex_root:
    lda annex_saved_sp
    sta rs_saved_sp
    jsr canonical_record_declaration
    stx annex_root
    lda annex_offsets_hi,x
    bpl .known
    lda annex_cursor
    sec
    sbc record_annex_source
    sta annex_offsets_lo,x
    lda annex_cursor+1
    sbc record_annex_source+1
    sta annex_offsets_hi,x
    jsr write_annex_schema
    ldx annex_root
    sec
    rts
.known:
    clc
    rts
}

!zone write_annex_schema
write_annex_schema:
    lda annex_cursor
    clc
    adc #2
    sta record_schema_source
    lda annex_cursor+1
    adc #0
    sta record_schema_source+1
    lda annex_end
    sec
    sbc record_schema_source
    pha
    lda annex_end+1
    sbc record_schema_source+1
    bcs +
    jmp record_annex_invalid
+   tax
    pla
    ldy annex_root
    jsr encode_record_schema
    bcs .invalid
    ldy #0
    sta (annex_cursor),y
    pha
    txa
    iny
    sta (annex_cursor),y
    pla
    clc
    adc record_schema_source
    sta annex_cursor
    txa
    adc record_schema_source+1
    sta annex_cursor+1
    rts
.invalid:
    jmp record_annex_invalid
