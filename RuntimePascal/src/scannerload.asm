; X selects the primary scanner descriptor. The shared decoder is
; already in RAM.
expand_parse_scanner:
    jsr overlay_descriptor
    lda #<scanner_packed_ram
    sta dma_c64
    lda #>scanner_packed_ram
    sta dma_c64+1
    lda #$91
    jsr dma
    jmp unpack_two_staged_blocks
