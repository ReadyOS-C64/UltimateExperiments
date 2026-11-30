; The Record file's CRC covers both this loader and its packed input.
* = bounded_signature_stage
    lda #<bounded_signature_input
    sta dma_c64
    lda #>bounded_signature_input
    sta dma_c64+1
    jsr decode_bounded_compiler_block
    ldx #bounded_tail_loader_end-bounded_tail_loader-1
-   lda bounded_tail_loader,x
    sta load_stage,x
    dex
    bpl -
    jmp load_stage

decode_bounded_compiler_block:
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    jsr unpack_staged_block
    pla
    sta $01
    plp
    rts

bounded_tail_loader:
!pseudopc load_stage {
!ifdef bounded_signature_middle_pages {
    lda #>(bounded_signature_stock_reu+bounded_signature_head_pages*$100)
    ldx #bounded_signature_middle_pages
    jsr .read_block
    lda #>(bounded_signature_stock_reu+(bounded_signature_head_pages+bounded_signature_middle_pages)*$100)
    ldx #bounded_signature_stock_pages-bounded_signature_head_pages-bounded_signature_middle_pages
!ifdef native_fixed_array_compiler {
    jsr .read_block
    lda #>fixed_array_compiler_cold_reu
    ldx #fixed_array_compiler_pages
}
.read_block:
    sta dma_reu+1
    stx dma_len+1
}
    lda #0
    sta dma_c64
    lda #>bounded_signature_stage
    sta dma_c64+1
!ifndef bounded_signature_middle_pages {
    lda #>(bounded_signature_stock_reu+bounded_signature_head_pages*$100)
    sta dma_reu+1
    lda #bounded_signature_stock_pages-bounded_signature_head_pages
    sta dma_len+1
}
    lda #$91
    jsr dma
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    jsr unpack_staged_block
    pla
    sta $01
    plp
    rts
    !if * > argument_end { !error "Bounded tail loader crosses the argument rows" }
}
bounded_tail_loader_end:
bounded_signature_input:

!ifdef bounded_signature_middle_pages {
    bounded_signature_tail_pages = bounded_signature_stock_pages-bounded_signature_head_pages-bounded_signature_middle_pages
    !if bounded_signature_stage+bounded_signature_middle_pages*$100 > compiler_key_ram { !error "Bounded compiler middle block crosses the live call-key codec" }
} else {
    bounded_signature_tail_pages = bounded_signature_stock_pages-bounded_signature_head_pages
}
!if bounded_signature_stage+bounded_signature_tail_pages*$100 > compiler_key_ram {
    !error "Bounded compiler stock crosses the live call-key codec"
}
!ifdef native_fixed_array_compiler {
    !if bounded_signature_stage+fixed_array_compiler_pages*$100 > compiler_key_ram {
        !error "Fixed-array Pascal stock staging crosses the live call-key codec"
    }
}
