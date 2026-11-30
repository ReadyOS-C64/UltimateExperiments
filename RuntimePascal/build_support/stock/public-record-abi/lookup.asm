; Find a public name in a checked DLL directory. A/X is the directory
; length. The caller sets record_annex_source, record_schema_other to
; the publishing unit and record_annex_name to the requested name.
; On success record_schema_source and A/X describe the rooted schema.
!zone lookup_record_annex
lookup_record_annex:
    jsr validate_record_annex
    bcs .failed
!ifdef record_signature_annex {
    lda annex_count
    beq .missing
}
    lda record_annex_source
    clc
!ifdef record_signature_annex {
    adc annex_header_bytes
} else {
    adc #1
}
    sta rs_left
    lda record_annex_source+1
    adc #0
    sta rs_left+1
    lda record_annex_name
    sta rs_right
    lda record_annex_name+1
    sta rs_right+1
    ldx #0
.next:
    ldy #record_schema_name_bytes-1
    jsr compare_record_schema_key
    beq .found
    lda rs_left
    clc
    adc #record_annex_entry_bytes
    sta rs_left
    bcc +
    inc rs_left+1
+   inx
    cpx annex_count
    bcc .next
!ifdef record_signature_annex {
.missing:
}
    lda #record_lookup_missing
    sec
    rts
.found:
    lda record_annex_source
    clc
    adc annex_offsets_lo,x
    sta record_schema_source
    lda record_annex_source+1
    adc annex_offsets_hi,x
    sta record_schema_source+1
    ldy #1
    lda (record_schema_source),y
    tax
    dey
    lda (record_schema_source),y
    pha
    lda record_schema_source
    clc
    adc #2
    sta record_schema_source
    bcc +
    inc record_schema_source+1
+   pla
    clc
    rts
.failed:
    lda #record_lookup_bad_directory
    sec
    rts

record_lookup_missing = 1
record_lookup_bad_directory = 2
