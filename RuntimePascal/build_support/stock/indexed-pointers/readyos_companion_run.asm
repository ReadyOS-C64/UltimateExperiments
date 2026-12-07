!ifdef stock_rpindh_page {
read_indexed_run_file:
    !if <indexed_stock_ram | <indexed_disk_end | stock_rpindh_pages <> (indexed_disk_end-indexed_stock_ram)/$100 {
        !error "Indexed Run stock cache and checkout use different extents"
    }
    lda #stock_rpindh_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>indexed_stock_ram
    sta dma_c64+1
    lda #stock_rpindh_pages
    sta dma_len+1
    lda #$91
    jsr dma
    jmp check_indexed_stock
} else {
; Use a fresh copy of the ReadyOS companion reader in idle Run scratch.
; Repoint its page bounds and completion entry before it opens RPINDH.
!zone read_indexed_run_file
!if indexed_string_stock {
    ; Each stock block has its own checksum and the comparator may
    ; verify only the suffix. Retire the reader after exact EOI.
    indexed_read_completion = companion_checksum_entry
} else {
    indexed_read_completion = install_companion_file
}
read_indexed_run_file:
    lda #>comparison_file_ram
    sta dma_c64+1
    lda #>(host_provider_reu+host_provider_token_bytes)
    ldy #1
    jsr fetch_snapshot_pages

    lda #>indexed_stock_ram
    sta companion_store_page
!if indexed_string_stock = 0 {
    sta companion_checksum_page
}
    lda #>indexed_disk_end
    sta companion_end_page
    lda #$40                     ; the indexed packet ends at EOI
    sta companion_eoi
    lda #$4c
    sta indexed_read_completion
    lda #<.complete
    sta indexed_read_completion+1
    lda #>.complete
    sta indexed_read_completion+2
!if indexed_string_stock = 0 {
    lda #1
    sta .accepted+1
}
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
    jsr read_companion_file
!if indexed_string_stock {
    sec                           ; the reader did not reach the exact EOI
    rts
.complete:
    jsr close_companion_file
    pla                           ; bypass the incomplete-read return above
    pla
    jmp check_indexed_stock
} else {
.accepted:
    lda #0
    cmp #1                       ; carry means failure to reach .complete
    rts
.complete:
    dec .accepted+1
    jmp close_companion_file
}
.name: !text "RPINDH,S"
.end_name:
!if <comparison_file_ram <> <(host_provider_reu+host_provider_token_bytes) {
    !error "companion reader must keep its offset in the fetched page"
}
!if (>comparison_file_ram)*$100+$100 > indexed_stock_ram {
    !error "companion reader fetch overlaps indexed stock staging"
}
}
