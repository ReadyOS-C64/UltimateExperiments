* = mount_bounded_signatures
    ; ZX02 reads previously written bytes when expanding backreferences.
    lda #<bounded_signature_packed_stage
    sta dma_c64
    lda #>bounded_signature_packed_stage
    sta dma_c64+1
    !if * <> unpack_bounded_compiler { !error "Bounded compiler unpack entry moved" }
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
