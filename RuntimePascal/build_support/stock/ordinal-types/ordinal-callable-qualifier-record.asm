; The immutable two-page Record materializer is initial compiler stock.
; Its compressed input trails the decoded worker under I/O.
ordinal_record_materializer_stage = $dd00
ordinal_record_materializer_reu = $0800
ordinal_record_materializer_dma = $7d00

!zone mount_ordinal_qualifier_record
mount_ordinal_qualifier_record:
    php
    sei
    lda $01
    pha
    ora #5
    sta $01
    lda #>ordinal_record_materializer_reu
    sta .page+1
    lda #>ordinal_record_materializer_stage
    sta .store+2
.page:
    lda #0
    sta dma_reu+1
    lda #>ordinal_record_materializer_dma
    sta dma_c64+1
    lda #1
    sta dma_reu+2
    sta dma_len+1
    lda #0
    sta dma_reu
    sta dma_c64
    sta dma_len
    lda #$91
    jsr dma
    lda $01
    and #$f8
    sta $01
    ldy #0
.copy:
    lda ordinal_record_materializer_dma,y
.store:
    sta ordinal_record_materializer_stage,y
    iny
    bne .copy
    inc .store+2
    inc .page+1
    lda .page+1
    cmp #>(ordinal_record_materializer_reu+$200)
    beq .check
    lda $01
    ora #5
    sta $01
    bne .page
.check:
    lda #>ordinal_record_materializer_stage
    sta dma_c64+1
    lda ordinal_record_materializer_stage+$1fe
    cmp #ordinal_qualifier_record_seal_lo
    bne .bad
    lda ordinal_record_materializer_stage+$1ff
    cmp #ordinal_qualifier_record_seal_hi
    bne .bad
    ldx #>(ordinal_record_materializer_stage+$200)
    jsr checksum_through_page
    bne .bad
    jsr unpack_staged_block
    clc
    bcc .return
.bad:
    lda #0
    sta record_stock_loaded
    sec
.return:
    pla
    sta $01
    pla
    and #4
    beq .irq
    rts
.irq:
    cli
    rts
