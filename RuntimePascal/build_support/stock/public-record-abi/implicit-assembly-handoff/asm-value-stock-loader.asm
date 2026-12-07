    ; The Layout graph has already parked the Parse helper range.
    ; Preserve the schema field boundary across the checked stream.
    lda record_import_field_floor
    pha
!ifdef stock_cache_enabled {
!if hosted {
    lda #stock_rpavh_page
} else {
    lda #stock_rpavs_page
}
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>asm_value_packet_ram
    sta dma_c64+1
    lda #>(asm_value_packet_end-asm_value_packet_ram)
    sta dma_len+1
    lda #$91
    jsr dma
} else {
    lda #value_stock_name_end-value_stock_name
    ldx #<value_stock_name
    ldy #>value_stock_name
    jsr $ffbd
    jsr host_source_drive
    lda #lf_source
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcs value_stock_io
    ldx #lf_source
    jsr $ffc6
    bcs value_stock_io
    lda #>asm_value_packet_ram
    sta value_stock_write+2
    lda #0
    sta value_stock_write+1
value_stock_read:
    jsr $ffcf
value_stock_write:
    sta asm_value_packet_ram
    jsr $ffb7
    tay
    inc value_stock_write+1
    bne value_stock_status
    inc value_stock_write+2
    lda value_stock_write+2
    cmp #>asm_value_packet_end
    beq value_stock_end
value_stock_status:
    tya
    beq value_stock_read
    bne value_stock_io
value_stock_end:
!ifdef native_string_signature_rows {
    cpy #0                       ; the checked banked worker follows
    bne value_stock_io
} else {
    cpy #$40
    bne value_stock_io
    jsr value_stock_close
}
}
    lda asm_value_packet_end-2
    cmp #<asm_value_stock_seal
    bne value_stock_damaged
    lda asm_value_packet_end-1
    cmp #>asm_value_stock_seal
    bne value_stock_damaged
    lda #0
    sta dma_c64
    lda #>asm_value_packet_ram
    sta dma_c64+1
    ldx #>asm_value_packet_end
    jsr checksum_through_page
    bne value_stock_damaged
!ifdef native_assembly_record_results {
    ; The last serialized page stages in the parked owned-tool page.
    ; Standalone rehydrates the Parse helpers. ReadyOS returns the
    ; inactive comparison range with its normal compiler-tool loan.
    ldy #0
-   lda asm_owned_ram,y
    sta asm_result_destination_ram,y
    iny
    bne -
}
!ifdef native_string_signature_rows {
    ; Only Assembly needs the last checked block. Decode it below
    ; KERNAL before the owned-reference checkout reuses this page.
    jmp asm_owned_ram+$100
} else {
    pla
    sta record_import_field_floor
    jmp asm_graph_return_tail
}
!ifndef stock_cache_enabled {
value_stock_io:
    jsr value_stock_close
    ldx #err_source_io
    bne value_stock_fail
}
value_stock_damaged:
!ifdef native_string_signature_rows {
    !ifndef stock_cache_enabled { jsr value_stock_close }
}
    ldx #err_reu
value_stock_fail:
    pla
    sta record_import_field_floor
    txa
    jmp asm_graph_abort
!ifndef stock_cache_enabled {
value_stock_close:
    jsr $ffcc
    lda #lf_source
    jmp $ffc3
value_stock_name:
!if hosted {
    !text "RPAVH,S"
} else {
    !text "RPAVS,S"
}
value_stock_name_end:
}
