; The Record entry saves both destination loans before expanding this
; gate and returns its packed staging range before jumping through it.
* = record_parse_packet_ram
!zone install_record_workspace
install_record_workspace:
    lda #0
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>array_stage
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    lda array_stage+stock_mirror_bank_offset
    cmp parser_helpers_bank
    beq .bad
    cmp stock_cache_bank
    beq .bad
    sta .mirror+1
    sta nested_record_mirror

    lda #stock_rprwks_page
    jsr source_reu_setup
    lda #>local_record_tool_ram
    sta dma_c64+1
    lda #stock_rprwks_pages
    sta dma_len+1
    lda #$91
    jsr dma
    lda workspace_end-2
    cmp #workspace_sum
    bne .bad
    lda workspace_end-1
    cmp #workspace_rolling
    bne .bad
    ldx #>workspace_end
    jsr .verify
    bne .bad

    lda #stock_rprary_page
    jsr source_reu_setup
    lda #>array_stage
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    lda array_stage+$fe
    cmp #workspace_array_sum
    bne .bad
    lda array_stage+$ff
    cmp #workspace_array_rolling
    bne .bad
    ldx #>(array_stage+$100)
    jsr .verify
    bne .bad
    ldx #workspace_array_bytes-1
.copy:
    lda array_stage,x
    sta local_record_array_ram,x
    dex
    bpl .copy
    jmp compile_record_phases
.bad:
    lda #err_reu
    jsr fail
    jmp finish_record_pascal_build

.verify:
.mirror:
    lda #$ff
    cmp #$ff
    beq .software
    sta dma_reu+2
    lda #$93
    jsr dma
    lda $df00
    and #$60
    cmp #$40
    rts
.software:
    jmp checksum_through_page

workspace_end = local_record_tool_ram+stock_rprwks_pages*$100
array_stage = record_parse_packet_ram+$100
!if * > array_stage { !error "decoded Record workspace gate crosses its staging page" }
!if workspace_end > local_record_tool_ram+record_workspace_head+record_workspace_tail_capacity {
    !error "decoded Record workspace crosses its saved loan"
}
!if workspace_array_bytes > local_record_array_bytes | workspace_array_bytes > $80 {
    !error "decoded Record Array helpers cross their saved loan"
}
