keep_packed_parse:
    lda #$90
    jsr indexed_parse_cache_transfer
    jmp decode_indexed_parse_range_stock

