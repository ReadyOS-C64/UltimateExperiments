; The named coordinator owns this wrapper while the live array rows
; are exchanged. It returns before Parse calls an expression.
!zone ordinal_loop_public_scope
ordinal_parse_loop_scoped:
    tay
    lda $01
    pha
    and #$f8
    sta $01
    tya
    ldx aux+1
    jsr .swap
    jsr ordinal_loop_parse_ram
    stx aux+1
    jsr .swap
    tax
    pla
    sta $01
    txa
    rts

ordinal_emit_loop_swap:
    jsr .swap
    clc
    rts

.swap:
    php
    pha
    txa
    pha
    ldx #6
-
    lda .descriptor,x
    sta dma_c64,x
    dex
    bpl -
!if hosted {
    lda ordinal_stock_bank
    sta dma_c64+4
}
    lda #$92
    jsr ordinal_parse_dma_entry
    pla
    tax
    pla
    plp
    rts
.descriptor:
    !word ordinal_loop_parse_ram,stock_rposyn_page*$100
!if hosted {
    !byte 0
} else {
    !byte ordinal_stock_bank
}
    !word ordinal_syntax_swap_bytes
