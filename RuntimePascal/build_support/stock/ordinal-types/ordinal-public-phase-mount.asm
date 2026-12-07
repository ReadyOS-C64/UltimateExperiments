!zone mount_public_ordinal_link
mount_public_ordinal_link:
!ifdef ordinal_qualify_export_entry {
    ldx #0
    beq .open
mount_public_ordinal_qualifier:
    ldx #1
.open:
    stx .packet+1
}
    lda #$90
    ldx #phase_transfer_validator_backup
    jsr transfer_phase_data
    lda #<ordinal_stock_stage
    sta dma_c64
    lda #>ordinal_stock_stage
    sta dma_c64+1
!ifdef ordinal_qualify_export_entry {
.packet:
    ldx #0
    lda #0
    sta dma_reu
    lda .packet_page,x
!if <public_link_stock_reu | <public_qualify_stock_reu {
    !error "Ordinal packet start must be page-aligned"
}
} else {
    lda #<public_link_stock_reu
    sta dma_reu
    lda #>public_link_stock_reu
}
    sta dma_reu+1
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    lda #<(public_link_stock_pages*$100)
    sta dma_len
!ifdef ordinal_qualify_export_entry {
    lda .packet_pages,x
} else {
    lda #public_link_stock_pages
}
    sta dma_len+1
    lda #$91
    jsr dma
    lda $df00
    and #$60
    cmp #$40
    bne .failed
!ifdef ordinal_qualify_export_entry {
    lda #(>ordinal_stock_stage)
    clc
    adc .packet_pages,x
    tay
    lda .packet_seal_lo,x
    pha
    lda .packet_seal_hi,x
    tax
    pla
} else {
    lda #<public_link_stock_seal
    ldx #>public_link_stock_seal
    ldy #(>ordinal_stock_stage)+public_link_stock_pages
}
    jsr checkout_ordinal_link_stock
    jmp .restore
.failed:
    sec
.restore:
    php
    lda #$91
    ldx #phase_transfer_validator_backup
    jsr transfer_phase_data
    plp
    rts
!ifdef ordinal_qualify_export_entry {
.packet_page: !byte >public_link_stock_reu,>public_qualify_stock_reu
.packet_pages: !byte public_link_stock_pages,public_qualify_stock_pages
.packet_seal_lo: !byte <public_link_stock_seal,<public_qualify_stock_seal
.packet_seal_hi: !byte >public_link_stock_seal,>public_qualify_stock_seal
}
