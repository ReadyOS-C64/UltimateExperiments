!macro read_cached_macro_page {
    ; Translate the compiler's two virtual library ranges to their
    ; staged physical REU slots, independent of the macro text workspace.
    tay
    txa
    pha
    tya
    sec
    sbc #>asm_macro_library
    ldx #0
    cmp #asm_macro_library_pages
    bcc +
    sbc #asm_macro_library_pages
    inx
+   clc
    adc macro_library_status,x
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>asm_source_page
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    pla
    tax
    ldy macro_input
    lda #>asm_source_page
    rts
}

!macro open_cached_macro {
    .header = asm_layout_workspace+$20
    .header_bytes = 3+16
    lda #stock_rpuml1_page
.slot:
    sta macro_library_drive
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #<.header
    sta dma_c64
    lda #>.header
    sta dma_c64+1
    lda #.header_bytes
    sta dma_len
    lda #$91
    jsr dma
    ldx macro_library_length
    cpx .header
    bne .next_slot
.compare:
    dex
    lda asm_layout_workspace,x
    cmp .header+3,x
    bne .next_slot
    txa
    bne .compare
    lda .header+2
    cmp #asm_macro_library_pages
    bcc .within
    bne .invalid_stock
    lda .header+1
    bne .invalid_stock
.within:
    lda .header+1
    ora .header+2
    beq .invalid_stock
    lda .header+1
    sta macro_end
    lda .header+2
    clc
    adc macro_library_first_page
    sta macro_end+1
    lda macro_library_first_page
    cmp #>asm_macro_library
    beq +
    inx
+   lda macro_library_drive
    clc
    adc #1
    sta macro_library_status,x
    rts
.next_slot:
    lda macro_library_drive
    cmp #stock_rpuml1_page
    bne .missing
    lda #stock_rpuml2_page
    bne .slot
.missing:
    lda #err_source_io
    bne .failure
.invalid_stock:
    lda #err_reu
.failure:
    jmp macro_fail
}
