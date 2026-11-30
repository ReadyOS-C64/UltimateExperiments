; Shared buffer micro-module. Y selects the importing DLL's private pages.
; Fetch/stash transfer a prefix between the buffer and a checked heap extent.
!zone buffer_transfer
buffer_fetch:
    lda #$91
    bne .begin
buffer_stash:
    lda #$90
.begin:
    sta heap_command
    sty dma_c64+1
    lda #0
    sta dma_c64
    ldy #5
    jsr read_word_arg
    cpx #buffer_pages
    bcc .length
    bne .too_long
    cmp #0
    beq .length
.too_long:
    jmp buffer_range
.length:
    sta dma_len
    stx dma_len+1
    ldy #7
    jsr read_word_arg
    sta heap_offset
    stx heap_offset+1
    ldy #9
    jsr read_word_arg
    jsr transfer_unit_buffer
    bcc +
    jmp heap_fail
+
    lda heap_command
    and #1
    beq +
    sta buffer_dirty
+   lda dma_len
    ldx dma_len+1
    rts
end_buffer_transfer:

!zone read_write_buffer
buffer_read:
    lda #0
    beq .begin
buffer_write:
    lda #1
.begin:
    sta buffer_write_flag
    sty buffer_page
    ldy #5
    jsr read_word_arg
    ldy buffer_write_flag
    beq .offset
    sta buffer_value
    stx buffer_value+1
    ldy #7
    jsr read_word_arg
.offset:
    cpx #buffer_pages
    bcs .range
    cpx #buffer_pages-1
    bne +
    cmp #$ff
    beq .range
+   pha
    ldy buffer_page
    jsr select_unit_buffer
    sty buffer_page
    pla
    sta buffer_load_lo+1
    sta buffer_store_lo+1
    clc
    adc #1
    sta buffer_load_hi+1
    sta buffer_store_hi+1
    txa
    adc buffer_page
    sta buffer_load_hi+2
    sta buffer_store_hi+2
    txa
    clc
    adc buffer_page
    sta buffer_load_lo+2
    sta buffer_store_lo+2
    lda buffer_write_flag
    bne .write
buffer_load_hi:
    ldx $ffff
buffer_load_lo:
    lda $ffff
    rts
.write:
    lda buffer_value
    ldx buffer_value+1
buffer_store_lo:
    sta $ffff
buffer_store_hi:
    stx $ffff
    ldy #1
    sty buffer_dirty
    rts
.range:
    jmp buffer_range

buffer_page: !byte 0
buffer_write_flag: !byte 0
buffer_value: !word 0
end_buffer_access:
