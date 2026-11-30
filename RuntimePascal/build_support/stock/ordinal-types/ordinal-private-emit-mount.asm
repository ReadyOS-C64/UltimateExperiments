; This trampoline is part of Emit's Assembly tail until Pascal reclaims
; that tail for branch rows. It must finish before the first native Emit
; pass. Standalone stages the checked stock in its empty candidate
; pages. ReadyOS carries a single checked page from the Emit reader.
!zone mount_private_ordinal_emit
mount_private_ordinal_emit:
    lda assembly_source
    bne .native
!if hosted = 0 {
    lda #ordinal_emit_stock_reu_page
    jsr source_reu_setup
    inc dma_reu+2
    lda #>object
    sta dma_c64+1
    lda #2
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>(object+ordinal_emit_stock_pages*$100)
    jsr checksum_through_page
    bne .invalid
}
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
!if hosted {
    lda #<ordinal_emit_stock_ram
    sta dma_c64
    lda #>ordinal_emit_stock_ram
    sta dma_c64+1
    ldx #>(ordinal_emit_stock_ram+$100)
    jsr checksum_through_page
    bne .invalid_mapped
    jsr unpack_staged_block
    ldx #$7f
.driver:
    lda $d500,x
    sta emit_pascal_end,x
    dex
    bpl .driver
} else {
    jsr unpack_two_staged_blocks
}
    pla
    sta $01
    plp
    jmp emit_pascal_end
!if hosted {
.invalid_mapped:
    pla
    sta $01
    plp
}
.invalid:
    lda #err_reu
    jmp fail
.native:
!if hosted {
    tsx
    stx emit_sp
    jmp ordinal_generate_native_continue
} else {
    jmp emit_with_saved_result
}
