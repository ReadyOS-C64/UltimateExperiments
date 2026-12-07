; A/X is the expected two-sum seal. Y is the exclusive end page of a
; packet staged in the caller's saved Link loan. All checks precede
; the first write beneath I/O.
!zone checkout_ordinal_link_stock
checkout_ordinal_link_stock:
    sta .expected_lo+1
    stx .expected_hi+1
    cpy #(>ordinal_stock_stage)+1
    bcc .bad
    cpy #(>ordinal_stock_limit)+1
    bcs .bad
    sty .end_page+1
    dey
    sty .seal_lo+2
    sty .seal_hi+2
.seal_lo:
    lda ordinal_stock_stage+$fe
.expected_lo:
    cmp #0
    bne .bad
.seal_hi:
    lda ordinal_stock_stage+$ff
.expected_hi:
    cmp #0
    bne .bad
    lda ordinal_stock_stage
    cmp #<ordinal_stock_target
    bne .bad
    lda ordinal_stock_stage+1
    cmp #>ordinal_stock_target
    bne .bad
    lda #<ordinal_stock_stage
    sta dma_c64
    lda #>ordinal_stock_stage
    sta dma_c64+1
.end_page:
    ldx #0
    jsr checksum_through_page
    bne .bad
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    jsr unpack_staged_block
    pla
    sta $01
    plp
    clc
    rts
.bad:
    sec
    rts

!if <ordinal_stock_stage | <ordinal_stock_limit {
    !error "Ordinal checked packet needs a page-aligned Link loan"
}
