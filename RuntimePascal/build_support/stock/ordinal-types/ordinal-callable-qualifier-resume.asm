; Run at the end of native Record qualification while its low window is
; still checked out. This page holds only spent qualifier scratch.
ordinal_callable_resume_stage = $7d00
!if record_schema_work > ordinal_callable_resume_stage | record_import_owners < ordinal_callable_resume_stage+$100 {
    !error "Callable restore staging crosses the qualifier scratch loan"
}

!zone restore_ordinal_callable_parse
restore_ordinal_callable_parse:
    php
    sei
    lda $01
    pha
    ora #5
    sta $01
    ldx #ordinal_callable_resume_pages-1
.page:
    txa
    pha
    clc
    adc #ordinal_callable_resume_first_page
    sta dma_reu+1
    lda #>ordinal_callable_resume_stage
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
    pla
    tax
    pha
    lda ordinal_callable_resume_stage
    cmp ordinal_callable_resume_address_lo,x
    bne .bad
    lda ordinal_callable_resume_stage+1
    cmp ordinal_callable_resume_address_hi,x
    bne .bad
    lda ordinal_callable_resume_stage+$fe
    cmp ordinal_callable_resume_seal_lo,x
    bne .bad
    lda ordinal_callable_resume_stage+$ff
    cmp ordinal_callable_resume_seal_hi,x
    bne .bad
    ldx #>(ordinal_callable_resume_stage+$100)
    jsr checksum_through_page
    bne .bad
    lda $01
    and #$f8
    sta $01
    jsr unpack_staged_block
    lda $01
    ora #5
    sta $01
    pla
    tax
    dex
    bpl .page
    pla
    sta $01
    plp
    clc
    rts
.bad:
    pla
    lda #0
    sta record_stock_loaded
    pla
    sta $01
    plp
    sec
    rts
