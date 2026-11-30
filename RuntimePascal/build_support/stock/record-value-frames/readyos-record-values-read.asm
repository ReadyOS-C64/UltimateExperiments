; The checked prelude mounted this continuation without closing the
; channel. The main packet can replace it after the final check.
* = read_readyos_record_values
!zone read_readyos_record_values
!ifdef native_string_signature_rows {
    jsr read_bounded_compiler_extension
    bcs .close
}
    lda #>record_value_packet_ram
    ldx #>record_value_packet_end
    jsr read_record_pages_at
    bcs .close
    tya
    eor #$40
    bne .bad
    sta dma_c64
    lda record_value_packet_end-2
    cmp #record_value_stock_low
    bne .bad
    lda record_value_packet_end-1
    cmp #record_value_stock_high
    bne .bad
    lda #>record_value_packet_ram
    sta dma_c64+1
    jsr check_record_packet
.close:
    jsr close_record_stock
    bcs .fail
    lda #record_value_parse_blocks
    jmp unpack_staged
.bad:
    sec
    bcs .close
.fail:
    jmp record_value_parse_failed
