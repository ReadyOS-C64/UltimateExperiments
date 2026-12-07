* = indexed_parse_driver_ram

    bit indexed_parse_argument_ram
    bpl indexed_parse_driver_done
    ldx #dispatch_decoded_parse_transfer
    jsr read_dispatch_data
    ldx #dispatch_indexed_parse_cache_driver
    jsr read_dispatch_data
    jmp indexed_parse_cache_driver_ram
indexed_parse_driver_done:
    rts

!zone read_indexed_parse_disk
read_indexed_parse_disk:
!ifdef stock_cache_enabled {
    lda #stock_rpparh_page
    ldx #stock_rpparh_pages
    jsr open_cached_stock
} else {
    lda #8
    ldx #<.filename
    ldy #>.filename
    jsr open_record_stock
}
    bcs .failed
    lda #>indexed_parse_stage
    ldx #>indexed_parse_end
    jsr read_record_pages_at
    ; Any early stop in the prefix also reports a nonzero READST in Y.
    tya
    bne .failed
    lda #>decoded_parse_stage
    ldx #(>decoded_parse_stage)+1
    jsr read_record_pages_at
    bcs .failed
    cpy #$40
    bne .failed
    jsr close_record_stock
    jsr check_indexed_parse_stock
    bne .bad_stock
    jsr check_decoded_tail
    beq +
    jmp keep_packed_parse
+
    jmp decoded_parse_cold
.failed:
    jsr close_record_stock
.bad_stock:
    jmp abort_bad_compiler_seed
.filename: !text "RPPARH,S"

!zone check_indexed_parse_stock
check_indexed_parse_stock:
    lda indexed_parse_end-2
    cmp #indexed_parse_seed_sum
    bne indexed_parse_driver_done
    lda indexed_parse_end-1
    cmp #indexed_parse_seed_rolling
    bne indexed_parse_driver_done
    ; Both cache entry paths leave dma_c64 set to the packed staging area.
    ldx #>indexed_parse_end
    jmp checksum_through_page
check_decoded_tail:
    lda decoded_parse_stage+$fe
    cmp #decoded_parse_tail_sum
    bne indexed_parse_driver_done
    lda decoded_parse_stage+$ff
    cmp #decoded_parse_tail_rolling
    bne indexed_parse_driver_done
    ldx #(>decoded_parse_stage)+1
    lda #>decoded_parse_stage
    sta dma_c64+1
    jmp checksum_through_page

!if * > indexed_parse_driver_ram+indexed_parse_driver_bytes {
    !error "decoded Parse loader exceeds the comparison tail"
}
