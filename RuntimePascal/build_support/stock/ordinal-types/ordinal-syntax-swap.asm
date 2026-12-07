; Exchange only the loop image and the fixed-array gate rows it borrows.
; The native scopes retain their inputs and outputs across the exchange.
!zone ordinal_syntax_swap
!ifndef ordinal_syntax_swap_bytes {
    ordinal_syntax_swap_bytes = end_loop_emit-ordinal_loop_parse_ram
}
    php
    pha
    txa
    pha
    ldx #6
.descriptor_byte:
    lda .descriptor,x
    sta dma_c64,x
    dex
    bpl .descriptor_byte
    lda #$92
    jsr ordinal_parse_dma_entry
    pla
    tax
    pla
    plp
    rts
.descriptor:
    !word ordinal_loop_parse_ram, stock_rposyn_page*$100
.bank:
    !byte 0
    !word ordinal_syntax_swap_bytes
    !if .bank <> $fefd | * <> $ff00 { !error "RPSTAGE syntax exchange boundary moved" }
