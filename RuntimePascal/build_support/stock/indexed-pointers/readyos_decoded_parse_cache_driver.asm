* = indexed_parse_cache_driver_ram
!zone indexed_parse_cache_read
    lda #$91
    jsr indexed_parse_cache_transfer
    bcs .cold
    jsr check_indexed_parse_stock
    bne .decoded
    jmp decode_indexed_parse_range_stock
.decoded:
; The first four Heap rows have already been checked by the packed driver.
    lda heap_page_end+indexed_parse_pages
    bne .cold
    ldx #$91
    lda #>decoded_parse_tail_reu
    jsr transfer_decoded_parse_tail
    jsr check_decoded_tail
    bne .cold
    jmp decoded_parse_warm
.cold:
    lda #>indexed_parse_stage
    sta dma_c64+1
    jmp read_indexed_parse_disk

!if * > indexed_parse_cache_driver_ram+indexed_parse_cache_driver_bytes {
    !error "decoded Parse cache driver exceeds Link padding"
}
