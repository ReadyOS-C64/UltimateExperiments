    ; X was set to encoder seed one by the post-macro ABI handoff.
    lda parser_helpers_bank
    cmp #$ff
    beq .packed
    lda #stock_rpaenc_page
    jsr source_reu_setup
    lda #>asm_encoder_ram
    sta dma_c64+1
    lda #<(asm_encoder_size+2)
    sta dma_len
    lda #>(asm_encoder_size+2)
    sta dma_len+1
    lda #$91
    jsr dma
    jsr verify_asm_seed
    beq .ready
    jmp asm_tool_unavailable
.ready:
    rts
.packed:
    jmp load_asm_seed
