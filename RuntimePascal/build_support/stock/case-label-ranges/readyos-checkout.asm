; These entries fit in the space freed by moving comparisons out of Parse.
decode_indexed_parse_range_stock:
!ifdef readyos_saved_results {
    lda #5
} else {
    lda #3
}
    jmp unpack_staged

!ifdef readyos_decoded_parse {
; X is the DMA command. prepare_snapshot_pages preserves it.
transfer_decoded_parse_tail:
    ldy #1
    jsr prepare_snapshot_pages
    lda #>decoded_parse_stage
    sta dma_c64+1
    txa
    jmp dma
} else {
close_indexed_parse_disk:
    jsr $ffcc
    lda #2
    jmp $ffc3
}

!ifdef indexed_parse_warm_cache {
indexed_parse_heap_busy:
    lda heap_page_end
    ora heap_page_end+1
!ifdef readyos_saved_results {
    ora heap_page_end+2
    ora heap_page_end+3
}
    rts
}

; Keep the following Parse helpers at their existing packed key references.
!fill parse_case+$163-*,0
