; Template in the checked named-index page. Only the typed ABI loader
; copies it into the inactive shell and enters it.
!zone read_displaced_abi
read_displaced_abi:
!ifdef stock_rpnabi_page {
    ; The caller checks and decodes the complete ABI seed with this
    ; descriptor after the stock refill replaces its displaced page.
    ldx #dma_len+1-dma_c64
-   lda dma_c64,x
    pha
    dex
    bpl -
    lda #stock_rpnabi_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #<(asm_abi_packed_ram+$100)
    sta dma_c64
    lda #>(asm_abi_packed_ram+$100)
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    ldx #0
-   pla
    sta dma_c64,x
    inx
    cpx #dma_len+2-dma_c64
    bcc -
    clc
    rts
    !fill keep_packed_parse-named_index_ram-bankless_abi_reader_offset-(*-read_displaced_abi),0
} else {
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
    jsr $ffbd
    jsr host_source_drive
    lda #2
    tay
    jsr $ffba
    jsr $ffc0
    bcs .close
    ldx #2
    jsr $ffc6
    bcs .close
    ; IEC CHRIN and READST preserve X. Wrap it after exactly one page.
    ldx #0
.next:
    jsr $ffcf
    sta asm_abi_packed_ram+$100,x
    jsr $ffb7
    inx
    bne +
    eor #$40
+   cmp #1
    bcs .close
    txa
    bne .next
.close:
    php
    jsr $ffcc
    lda #2
    jsr $ffc3
    plp
    rts
.name: !text "RPNABI,S"
.end_name:
}
