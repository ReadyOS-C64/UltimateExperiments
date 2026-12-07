; The first checked segment restored the frame emitter and installed
; this continuation. The same open channel now supplies the Emit body.
!zone read_readyos_assignment_emit
read_readyos_assignment_emit:
!ifdef ordinal_emit_stock_ram {
    lda #>record_value_emit_stage
    ldx #>(record_value_emit_stage+$100)
    jsr read_record_pages_at
    bcs .close
    tya                         ; the ordinary Emit body follows
    bne .damaged
    lda record_value_emit_stage+$fe
    cmp #ordinal_emit_disk_low
    bne .damaged
    lda record_value_emit_stage+$ff
    cmp #ordinal_emit_disk_high
    bne .damaged
    ; KERNAL I/O stays visible during the read. The retired ordinal
    ; Parse dispatcher now carries this stock across the phase switch.
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    ldx #0
.park:
    lda record_value_emit_stage,x
    sta ordinal_emit_stock_ram,x
    inx
    bne .park
    pla
    sta $01
    plp
}
    lda #>record_value_emit_stage
    ldx #>record_value_emit_end
    jsr read_record_pages_at
    bcs .close
    tya
    eor #$40
    bne .damaged
    sta dma_c64
    lda record_value_emit_end-2
    cmp #record_value_emit_low
    bne .damaged
    lda record_value_emit_end-1
    cmp #record_value_emit_high
    bne .damaged
    lda #>record_value_emit_stage
    sta dma_c64+1
    jsr check_record_packet
.close:
    jsr close_record_stock
    bcs .error
!ifdef record_selector_emit_park {
    jsr .restore_selector
    bne .error
    lda #>record_value_emit_stage
    sta dma_c64+1
}
    lda #record_value_emit_offset
    sta dma_c64
    lda #4
    jmp unpack_staged
.damaged:
    sec
    bcs .close
.error:
    pla
    pla
    pla
    pla
    jmp record_compile_source_error

!ifdef record_selector_emit_park {
.restore_selector:
    ; Parse installed its scalar VAR worker in the retired Emit row.
    ; Reopen the verified Emit row and compare against the admitted copy.
    jsr record_selector_emit_address_setup
    lda #<emit_record_selector_dispatch
    sta dma_c64
    lda #>emit_record_selector_dispatch
    sta dma_c64+1
    lda #record_selector_emit_bytes+2
    sta dma_len
    lda #$91
    jsr dma
    lda #stock_rprsel_page
    sta dma_reu+1
    lda #$93
    jsr dma
    lda $df00
    and #$60
    cmp #$40
    rts
}
