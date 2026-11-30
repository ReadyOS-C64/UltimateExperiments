; REU page allocator. Handle low byte = slot+1, high = generation.
; A retired generation never wraps into a previously issued handle.
; Each code slice uses the same resident heap directory.

!zone heap_alloc
heap_alloc:
    ldy #5                        ; one word argument
    jsr read_word_arg
    sta heap_len
    stx heap_len+1
    cmp #0
    beq +
    inx
    beq .range                   ; rounding $ffxx overflowed
+   cpx #heap_pages+1
    bcs .range
    cpx #0
    beq .range
    stx heap_need
    ldx #0
.slot:
    lda heap_counts,x
    bne .next_slot
    lda heap_gen,x
    cmp #255
    bne .find
.next_slot:
    inx
    cpx #heap_slots
    bne .slot
    beq .full
.find:
    stx heap_slot
    ldx #0
    ldy #0
.scan:
    lda heap_page_end,x
    beq .available
    tax                          ; skip the rest of the occupied block
    ldy #0
    beq .check_page
.available:
    inx
    iny
    cpy heap_need
    beq .reserve
.check_page:
    cpx #heap_pages
    bcc .scan
.full:
    lda #err_heap_full
    jmp heap_fail
.range:
    lda #err_heap_range
    jmp heap_fail
.reserve:
    txa                           ; X is the exclusive end page
    sec
    sbc heap_need
    ldy heap_slot
    sta heap_first,y
    lda heap_len
    sta heap_lengths,y
    lda heap_len+1
    sta heap_lengths_hi,y
    lda heap_need
    sta heap_counts,y
    lda heap_gen,y
    clc
    adc #1
    sta heap_gen,y
    txa                           ; every occupied page points past the block
    dex
    ldy heap_need
-   sta heap_page_end,x
    dex
    dey
    bne -
    jsr heap_clear_block
    ldx heap_slot
    txa
    clc
    adc #1
    pha
    lda heap_gen,x
    tax
    pla
    rts

!zone heap_clear_block
heap_clear_block:
    lda #0
    sta dma_reu
    lda host_reu_bank
    sta dma_reu+2
    lda heap_len
    sta dma_len
    lda heap_len+1
    sta dma_len+1
    ldx heap_slot
    lda host_reu_page
    clc
    adc #heap_data_page
    adc heap_first,x
    sta dma_reu+1
    jmp dma_zero_reu

!zone heap_free
heap_free:
    ldy #5
    jsr read_word_arg
    jsr heap_validate
    bcc +
    jmp heap_fail
+
    ldy heap_first,x
    lda heap_counts,x
    tax
    lda #0
-   sta heap_page_end,y
    iny
    dex
    bne -
    ldx heap_slot
    sta heap_counts,x
    ldx #0
    lda #1
    rts
end_heap_alloc:

!zone heap_word_access
heap_read:
    lda #$91
    bne .entry

heap_write:
    lda #$90
.entry:
    sta heap_command
    lsr                          ; carry distinguishes read from write
    tsx
    txa
    tay
    iny                          ; skip the two-byte return address
    iny                          ; increment Y so reads wrap inside page one
    bcs .offset
    iny
    lda $0100,y
    sta heap_word+1
    iny
    lda $0100,y
    sta heap_word
.offset:
    iny
    lda $0100,y
    sta heap_offset+1
    iny
    lda $0100,y
    sta heap_offset
    lda #<heap_word
    sta dma_c64
    lda #>heap_word
    sta dma_c64+1
    lda #2
    sta dma_len
    lda #0
    sta dma_len+1
    iny
    ldx $0100,y
    iny
    lda $0100,y
    jsr heap_transfer
    bcc +
    jmp heap_fail
+
    lda heap_word
    ldx heap_word+1
    rts
end_heap_word:

; Internal block ABI. A/X=handle, heap_offset=byte offset, dma_c64=buffer,
; dma_len=nonzero length, heap_command=$90 or $91. Bounds use the requested
; length, not the rounded allocation. Return carry/A error on failure.
!zone heap_transfer
heap_transfer:
    jsr check_heap_transfer
    bcs .return
copy_heap_transfer:
    lda heap_offset
    sta dma_reu
    lda host_reu_page
    clc
    adc #heap_data_page
    adc heap_first,x
    adc heap_offset+1
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    lda heap_command
    jsr dma
    clc
.return:
    rts
check_heap_transfer:
    jsr heap_validate
    bcs .return
    lda dma_len
    ora dma_len+1
    beq .range
    lda heap_offset
    clc
    adc dma_len
    tay
    lda heap_offset+1
    adc dma_len+1
    bcs .range
    cmp heap_lengths_hi,x
    bcc .valid
    bne .range
    tya
    cmp heap_lengths,x
    bcc .valid
    bne .range
.valid:
    clc
    rts
.range:
    lda #err_heap_range
    sec
    rts

heap_fail = runtime_value_error
end_heap_transfer:
