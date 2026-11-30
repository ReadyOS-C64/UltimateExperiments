* = indexed_parse_cache_transfer
!if * < indexed_parse_driver_ram+indexed_parse_driver_bytes {
    !error "Parse cache transfer overlaps the comparison tail loader"
}
indexed_parse_cache_transfer:
    pha
    ldy #indexed_parse_pages
    lda #>indexed_parse_cache_reu
    jsr prepare_snapshot_pages
    ldx #>indexed_parse_stage
    stx dma_c64+1
    jsr indexed_parse_heap_busy
    beq +
    pla
    sec
    rts
+   pla
    clc
    jmp dma

!if * > indexed_parse_cache_transfer+decoded_parse_transfer_bytes {
    !error "Parse cache transfer exceeds the retired Link map bytes"
}
!if * > indexed_parse_cache_driver_ram {
    !error "Parse cache transfer overlaps the secondary loader"
}
