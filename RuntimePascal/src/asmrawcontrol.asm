; The gate sits above the decoded control image, in the packed seed's tail.
!zone load_raw_macro_control
load_raw_macro_control:
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    beq .packed
}
    lda #stock_rpamct_page
    jsr source_reu_setup
!if hosted = 0 {
    lda stock_cache_bank
    sta dma_reu+2
}
    lda #>asm_macro_control_ram
    sta dma_c64+1
    lda #<(asm_macro_control_size+2)
    sta dma_len
    lda #>(asm_macro_control_size+2)
    sta dma_len+1
    lda #$91
    jsr dma
    jsr verify_asm_seed
    beq .done
    jmp asm_tool_unavailable
.done:
    rts
!if hosted {
.packed:
    jmp unpack_staged_block
}
!fill asm_raw_control_gate_bytes-(*-asm_raw_control_gate),0
