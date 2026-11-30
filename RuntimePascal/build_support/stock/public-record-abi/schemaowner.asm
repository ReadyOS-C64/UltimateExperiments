; The qualifier's decoded loan holds the owner names indexed by
; canonical Parse slot. Both hosts keep that loan parked during Encode.
!ifndef schema_owner_name { schema_owner_name = record_annex_encode_work_end }

!zone select_schema_owner
select_schema_owner:
    lda record_schema_other
    ldy record_schema_other+1
    cpx record_encode_declaration_floor
    bcc .select
!ifdef record_signature_emit {
    lda record_annex_signed
    bne .foreign
}
    lda #object_record_forwarded
    sta schema_annex_version
!ifdef record_signature_emit {
.foreign:
}
    txa
    asl
    asl
    asl
    adc #<schema_owners_reu
    tay
    lda #>schema_owners_reu
    adc #0
    jsr source_reu_setup
!if hosted {
    lda host_reu_bank
    sta dma_reu+2
} else {
    inc dma_reu+2
}
    sty dma_reu
    lda #<schema_owner_name
    sta dma_c64
    lda #>schema_owner_name
    sta dma_c64+1
    lda #record_schema_name_bytes
    sta dma_len
    lda #$91
    jsr dma
    lda #<schema_owner_name
    ldy #>schema_owner_name
.select:
    sta rs_left
    sty rs_left+1
    rts
