    jsr dma
    lda #<named_string_seed_stage
    sta dma_c64
    lda #>named_string_seed_stage
    sta dma_c64+1
    jmp unpack_staged_block
