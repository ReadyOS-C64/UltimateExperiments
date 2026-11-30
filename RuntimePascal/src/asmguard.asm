; X selects a packed tool. The DMA descriptor still describes its input.
; Start Y at minus the fractional page length, so every later page ends
; when Y wraps to zero. The check reads the staged bytes in transfer order.
!zone verify_asm_seed
verify_asm_seed:
    stx .seed+1
    lda #0
    sec
    sbc dma_len
    tay
    sty .first+1
    lda dma_c64
    sec
.first:
    sbc #0
    sta .input+1
    lda dma_c64+1
    sbc #0
    sta .input+2
    lda dma_len+1
    cpy #1
    adc #0
    sta .pages
    sty .rolling+1
    tya
.next:
    clc
.input:
    adc $ffff,y
    tax
    clc
.rolling:
    adc #0
    sta .rolling+1
    txa
    iny
    bne .next
    inc .input+2
    dec .pages
    bne .next
.seed:
    ldx #0
    cmp asm_seed_sum_lo,x
    bne .done
    lda .rolling+1
    cmp asm_seed_sum_hi,x
.done:
    rts
.pages: !byte 0
; Seed ordinals shared with the boot packer.
asm_seed_validate = 6
asm_seed_macro_control = 7
asm_seed_owned = 8

verify_asm_owned_exchange:
    txa
    ora #asm_seed_owned
    tax
    jsr verify_asm_swapped_seed
    txa
    and #3                       ; recover the layout-local selector
    tax
    rts

verify_asm_swapped_seed:
    jsr verify_asm_seed
    beq +
    lda #$92
    jsr dma
    jmp asm_tool_unavailable
+   rts

; Filled by pack_boot.py, then wrapped in the checked declaration transfer.
asm_seed_count = 11
asm_seed_sum_lo: !fill asm_seed_count,0
asm_seed_sum_hi: !fill asm_seed_count,0
