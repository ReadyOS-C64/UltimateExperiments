* = saved_result_swap
    jsr saved_result_prepare_dma
    lda #$92
    jmp dma
.prepare:
    ldy #0
-   lda .descriptors,x
    sta dma_c64,y
    inx
    iny
    cpy #7
    bne -
    rts

.descriptors:
    !word saved_result_parse_ram,saved_result_parse_reu
!ifdef saved_result_parse_bank {
    !byte saved_result_parse_bank
} else {
    !byte 0
}
    !word saved_result_parse_bytes
    !word saved_result_emit_ram,saved_result_emit_reu
    !byte 1
    !word saved_result_emit_bytes
!if .prepare <> saved_result_prepare_dma { !error "saved-result DMA setup moved" }
!if .descriptors <> saved_result_dma_table { !error "saved-result transfer table moved" }
!if * > indexed_emit_limit { !error "saved-result checkout crosses the standalone shim aperture" }
