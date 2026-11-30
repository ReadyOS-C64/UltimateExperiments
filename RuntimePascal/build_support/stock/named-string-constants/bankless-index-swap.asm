!zone swap_readyos_named_index
swap_readyos_named_index:
    ldx parser_helpers_bank
    inx
    bne .owned
    lda #>bankless_index_reu
    ldy #1
    jsr prepare_snapshot_pages
    lda #>named_index_ram
    sta dma_c64+1
    lda #$92
    jmp dma
.owned:
    jmp swap_parse_arena
