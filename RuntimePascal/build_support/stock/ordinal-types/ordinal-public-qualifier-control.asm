; A is the normalized one-based gate. The matching committed ordinal
; appendix supplies one four-lane row in the compiler descriptor arena.
; The active Parse worker and its banked scratch are returned on every
; outcome. A gate without an ordinal appendix has an empty row.
!zone qualify_public_ordinal
qualify_public_ordinal:
    sta .gate+1
    ldx #3
-   lda ordinal_source,x
    sta compare_prior_zp,x
    lda #0
    sta ordinal_import_row,x
    dex
    bpl -
    lda .gate+1
!ifdef ordinal_public_named_types {
    eor #$90
    cmp #8
    bcs .gate_marker
    asl
    asl
    bpl .normalized
.gate_marker:
    eor #$90
}
    sec
    sbc #4
    cmp #max_modules*max_exports*4
    bcs .bad
    lsr                          ; one-based marker uses four bytes per gate
    bcs .bad
    lsr
    bcs .bad
!ifdef ordinal_public_named_types {
.normalized:
}
    sta compare_gate
    jsr fetch_provider_ordinal_annex
    bcs .bad
    lda compare_provider_has_annex
    beq .plain
    lda #$80
    jsr .parse_loan
    bcs .bad
    jsr mount_public_ordinal_qualifier
    bcs .restore
    lda #<public_compare_buffer
    sta ordinal_source
    lda #>public_compare_buffer
    sta ordinal_source+1
    lda $01
    pha
    and #$fc
    sta $01
.gate:
    lda #0
    jsr ordinal_qualify_export_entry
    pla
    sta $01
.restore:
    php
    lda #$81
    jsr .parse_loan
    bcs .restore_failed
    plp
    bcs .bad
.plain:
!ifdef ordinal_public_named_types {
    lda ordinal_import_row
}
    bcc .return
.restore_failed:
    plp
.bad:
    lda #err_reu
    sec
.return:
    pha
    jsr restore_public_link_zp
    pla
    rts

.parse_loan:
    pha
    lda #>ordinal_qualifier_backup
    jsr source_reu_setup
    lda #>ordinal_parse_worker_ram
    sta dma_c64+1
    lda #>(ordinal_parse_worker_end-ordinal_parse_worker_ram)
    sta dma_len+1
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    pla
    jsr dma
    lda $01
    pha
    and #$fc
    sta $01
    lda $ff00
    sta $ff00
    pla
    sta $01
    lda $df00
    eor #$40
    and #$60
    cmp #1
    rts
