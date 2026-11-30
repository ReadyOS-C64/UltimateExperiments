    ; Short and mapped sources use the checked page before the live bytes
    ; return to the upper Array.
    jsr swap_parse_arena
    jsr .parse
    php
    pha
    jsr swap_parse_arena
    pla
    plp
.done:
    rts
.parse:
    lda named_index_ram+$fe
named_index_check_low = *+1
    cmp #0
    bne .invalid
    lda named_index_ram+$ff
named_index_check_rolling = *+1
    cmp #0
    bne .invalid
    lda #>named_index_ram
    sta dma_c64+1
    ldx #>(named_index_ram+$100)
    jsr checksum_through_page
    bne .invalid
    lda source_parked
    beq parse_with_retry
    jmp parse_from_arena
.invalid:
    lda #err_reu
    jmp fail
