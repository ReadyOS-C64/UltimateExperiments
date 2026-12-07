; The cold launcher admits the whole immutable bank before entering the
; shell. Packet starts and lengths come from the signed build layout.
!zone cached_stock_reader
open_cached_stock:
    ; A = first archive page, X = packet pages.
    sta .next_page
    stx .remaining
    clc
    rts

read_cached_stock_pages:
    ; A/X = ascending CPU page range, end exclusive. Preserve X.
    sta dma_c64+1
    txa
    sec
    sbc dma_c64+1
    beq .invalid
    bcc .invalid
    tay
    eor #$ff
    sec
    adc .remaining
    bcc .invalid
    sta .remaining
    lda .next_page
    jsr source_reu_setup
    sty dma_len+1
    tya
    clc
    adc .next_page
    sta .next_page
    lda stock_cache_bank
    sta dma_reu+2
    lda #$91
    jsr dma
    ldy #0
    lda .remaining
    bne +
    ldy #$40                    ; exact packet end, like KERNAL READST
+   tya
    clc
close_cached_stock:             ; no external channel to release
    rts
.invalid:
    sec
    rts

.next_page: !byte 0
.remaining: !byte 0
