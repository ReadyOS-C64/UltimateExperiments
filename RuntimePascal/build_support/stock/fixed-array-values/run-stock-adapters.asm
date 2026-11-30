transfer_array_value_stock:
    pha
    lda #>array_value_stock_reu
!if hosted {
!ifdef native_fixed_array_admission {
    ldy #>(array_value_stock_end-array_value_stock_ram)
    jsr prepare_snapshot_pages
    lda #>array_value_stock_ram
    sta dma_c64+1
} else {
    jsr source_reu_setup
    lda #>array_value_stock_ram
    sta dma_c64+1
    lda host_reu_bank
    sta dma_reu+2
    lda #>(array_value_stock_end-array_value_stock_ram)
    sta dma_len+1
}
} else {
    jsr source_reu_setup
    lda #>array_value_stock_ram
    sta dma_c64+1
    lda #1
    sta dma_reu+2
    lda #>(array_value_stock_end-array_value_stock_ram)
    sta dma_len+1
}
    pla
    jmp dma

run_stock_start = array_value_stock_ram
run_stock_end = array_value_stock_end
!source "read-run-stock.asm"
read_array_value_stock = read_run_stock

!if * > array_value_checkout_end {
    !error "Fixed-array backing adapters exceed their transient Run scratch"
}
