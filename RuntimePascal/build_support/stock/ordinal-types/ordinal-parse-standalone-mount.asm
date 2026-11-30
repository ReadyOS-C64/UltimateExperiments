; The resident Build path checks out this helper before borrowing Parse
; tables. Cold file CRC admits the seven compressed pages into bank one.
!zone mount_ordinal_parse_stock
mount_ordinal_parse_stock:
    lda record_stock_loaded
    bne .ready
    jsr read_standalone_record_stock
    bcs .done
.ready:
    ldx #ordinal_parse_stock_pages
.page:
    txa
    pha
    clc
    adc #ordinal_parse_stock_reu_page-1
    sta dma_reu+1
    lda #>load_stage
    sta dma_c64+1
    lda #1
    sta dma_reu+2
    sta dma_len+1
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    lda #$91
    jsr dma
    ldx #>(load_stage+$100)
    jsr checksum_through_page
    bne .invalid
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
    jsr unpack_staged_block
    pla
    sta $01
    plp
    pla
    tax
    dex
    bne .page
    clc
.done:
    rts
.invalid:
    pla
    dec record_stock_loaded
    sec
    rts

read_standalone_record_stock:
