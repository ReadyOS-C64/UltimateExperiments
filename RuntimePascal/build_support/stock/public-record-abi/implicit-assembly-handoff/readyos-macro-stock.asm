; The expanded source can borrow this stock until the last Emit pass.
; The checked companion holds the original bytes. Only commit the DMA
; after a complete packet with the expected seal has been read.
macro_stock_pages = (asm_macro_text_reu+asm_macro_text_bytes-host_parse_reu)/$100
macro_stock_stage = window
macro_stock_end = macro_stock_stage+(macro_stock_pages+1)*$100
!if macro_stock_pages < 1 | macro_stock_end > load_stage {
    !error "Macro stock recovery exceeds the retired Emit window"
}

!zone restore_macro_stock
restore_macro_stock:
    lda #$ff
    sta active_overlay
!ifdef stock_rpmacr_page {
    !if stock_rpmacr_pages <> (macro_stock_end-macro_stock_stage)/$100 {
        !error "Macro stock cache and checkout use different extents"
    }
    lda #stock_rpmacr_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>macro_stock_stage
    sta dma_c64+1
    lda #stock_rpmacr_pages
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>macro_stock_end
    jsr checksum_through_page
    bne .damaged
    lda macro_stock_end-2
    cmp #<macro_stock_seal
    bne .damaged
    lda macro_stock_end-1
    cmp #>macro_stock_seal
    bne .damaged
    lda #>host_parse_reu
    ldy #macro_stock_pages
    jsr prepare_snapshot_pages
    lda #>macro_stock_stage
    sta dma_c64+1
    lda #$90
    jsr dma
    clc
    rts
.damaged:
    sec
    rts
} else {
    sta .result+1
    ; Reload the bounded reader and repoint it at the protected seed.
    lda #>comparison_file_ram
    sta dma_c64+1
    lda #>(host_provider_reu+host_provider_token_bytes)
    ldy #1
    jsr fetch_snapshot_pages
    lda #>macro_stock_stage
    sta companion_store_page
    sta companion_checksum_page
    lda #>macro_stock_end
    sta companion_end_page
    lda #$40
    sta companion_eoi
    lda #$4c
    sta install_companion_file
    lda #<.install
    sta install_companion_file+1
    lda #>.install
    sta install_companion_file+2
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
    jsr read_companion_file
.result:
    lda #$ff
    asl
    rts
.install:
    lda macro_stock_end-2
    cmp #<macro_stock_seal
    bne .close
    lda macro_stock_end-1
    cmp #>macro_stock_seal
    bne .close
    lda #>macro_stock_stage
    sta dma_c64+1
    lda #>host_parse_reu
    ldy #macro_stock_pages
    jsr prepare_snapshot_pages
    lda #$90
    jsr dma
    lda #0
    sta .result+1
.close:
    jmp close_companion_file
.name: !text "RPMACR,S"
.end_name:
}
