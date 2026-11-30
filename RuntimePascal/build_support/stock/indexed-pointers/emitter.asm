; Build the catalog from the real Parse lanes before Emit reuses them.
; A and Y return the used length with carry clear. An invalid shape
; returns with carry set. The probe supplies its own staging pointer.
!if max_vars <> pointer_catalog_max_rows { !error "array catalog must cover every module variable" }
!macro put_catalog_byte {
!ifdef emit_catalog_fixed_destination {
    sta object+pointer_catalog_records_offset,y
} else {
    sta (pointer_catalog_source),y
}
}
!zone emit_pointer_catalog
emit_pointer_catalog:
    lda var_count
    cmp #pointer_catalog_max_rows+1
!ifndef emit_catalog_fixed_destination {
    bcs .bad
    lda pointer_catalog_source
    clc
    adc #pointer_catalog_max_bytes
    lda pointer_catalog_source+1
    adc #0
}
    bcc .start
.bad:
    sec
    rts
.start:
    ldx #0
!ifdef emit_catalog_fixed_destination {
    stx exports+9                 ; the first export enters at offset zero
}
    ldy #0
.next:
    cpx var_count
    beq .done
    lda var_kinds,x
    cmp #var_array|type_word
    beq .word
    cmp #var_array|type_byte
    bne .advance
    lda #pointer_catalog_byte
    sta pointer_row_flags
    lda array_span_hi,x
    cmp #2
    bcs .bad
    sta pointer_row_end+1
    lda array_span_by_var,x
    jmp .end_offset
.word:
    lda #pointer_catalog_word
    sta pointer_row_flags
    lda array_span_hi,x
    bne .bad
    sta pointer_row_end+1
    lda array_span_by_var,x
    asl
    rol pointer_row_end+1
    ora #1
.end_offset:
    sec                          ; convert the last byte into an exclusive end
    adc array_base_by_var,x
    sta pointer_row_end
    lda array_base_hi,x
    and #1
    sta pointer_row_base+1
    adc pointer_row_end+1
    cmp #2
    bcc .emit
    bne .bad
    lda pointer_row_end
    bne .bad
    lda #2
.emit:
    asl
    ora pointer_row_base+1
    ora pointer_row_flags
    sta pointer_row_flags
    lda array_base_by_var,x
    +put_catalog_byte
    iny
    lda pointer_row_end
    +put_catalog_byte
    iny
    lda pointer_row_flags
    +put_catalog_byte
    iny
.advance:
    inx
    bne .next
.done:
    tya
    clc
    rts
