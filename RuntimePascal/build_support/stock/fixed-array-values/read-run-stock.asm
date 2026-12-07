; Fill the fixed Run staging range. Callers validate their packet seal.
!ifndef array_value_set_name {
    array_value_set_name = $ffbd
    array_value_set_file = $ffba
    array_value_open = $ffc0
    array_value_input = $ffc6
    array_value_read_byte = $ffcf
    array_value_disk_status = $ffb7
    array_value_clear_channels = $ffcc
    array_value_close = $ffc3
}
!zone read_run_stock
read_run_stock:
!ifdef run_stock_reu_page {
    !if <run_stock_start | <run_stock_end | run_stock_reu_pages <> (run_stock_end-run_stock_start)/$100 {
        !error "Run stock REU packet has the wrong extent"
    }
    lda #run_stock_reu_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>run_stock_start
    sta dma_c64+1
    lda #run_stock_reu_pages
    sta dma_len+1
    lda #$91
    jsr dma
    clc
    rts
} else {
!ifdef run_stock_name_address {
    lda #run_stock_name_length
    ldx #<run_stock_name_address
    ldy #>run_stock_name_address
} else {
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
}
    jsr array_value_set_name
    jsr host_source_drive
    lda #2
    tay
    jsr array_value_set_file
    jsr array_value_open
    bcs .done
    ldx #2
    jsr array_value_input
    bcs .close
    lda #<run_stock_start
    sta .store+1
    lda #>run_stock_start
    sta .store+2
.byte:
    jsr array_value_read_byte
.store:
    sta run_stock_start
    jsr array_value_disk_status
    tax
    inc .store+1
    bne .more
    inc .store+2
    lda .store+2
    cmp #>run_stock_end
    beq .last
.more:
    cpx #0
    beq .byte
    bne .bad
.last:
    cpx #$40
    bne .bad
    clc
    bcc .close
.bad:
    sec
.close:
    php
    jsr array_value_clear_channels
    lda #2
    jsr array_value_close
    plp
.done:
    rts
!ifndef run_stock_name_address {
.name:
    !text run_stock_name
.end_name:
}
}
