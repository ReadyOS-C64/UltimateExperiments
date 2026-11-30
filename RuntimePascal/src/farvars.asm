; A/X is the little endian word. Y is the slot-relative byte address in
; the far-variable page. Read and write each move one two-byte block.
far_var_read:
    lda #$91
    jsr far_var_dma
    lda far_var_value
    ldx far_var_value+1
    rts

far_var_write:
    sta far_var_value
    stx far_var_value+1
    lda #$90
    jmp far_var_dma

; Fetch with autoload, then reuse the same descriptor to write back.
; Mask IRQ across both commands so the descriptor remains ours.
far_var_byte_inc:
    ldx #1
    bne far_var_increment
far_var_word_inc:
    ldx #2
far_var_increment:
    php
    sei
    lda #$b1
    jsr far_var_dma_width
    inc far_var_value
    bne +
    cpx #2
    bne +
    inc far_var_value+1
+   lda #$90
    sta $df01
    plp
    rts

far_var_dma:
    ldx #2
far_var_dma_width:
    pha
    lda #<far_var_value
    sta dma_c64
    lda #>far_var_value
    sta dma_c64+1
    sty dma_reu
    lda host_reu_page
    clc
    adc #far_var_data_page
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    stx dma_len
    lda #0
    sta dma_len+1
    pla
    jmp dma

far_var_value: !word 0
