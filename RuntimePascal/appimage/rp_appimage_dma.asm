; Common page DMA. The caller provides $df04-$df06 and masks IRQs.
; Returns 0 on success or a nonzero error. Read clears stale status.
!zone rp_image_dma
rp_image_dma:
    ldx #<rp_image_buffer
    ldy #>rp_image_buffer
rp_image_dma_at:
    pha
    lda $df00
    stx $df02
    sty $df03
    lda rp_image_chunk
    sta $df07
    lda #0
    ldx rp_image_chunk
    bne +
    lda #1
+   sta $df08
    lda #0
    sta $df09
    sta $df0a
    pla
    sta $df01
    lda $df00
    and #$40
    bne .ok
    lda #rp_image_err_reu
    rts
.ok:
    lda #0
    rts
