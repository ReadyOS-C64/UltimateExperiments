; Use app-owned REU scratch. The seven borrowed CPU pages
; are restored even if the original packed seed fails validation.
!zone prewarm_asm_macro
prewarm_asm_macro:
    jsr .scratch
    lda #$90
    jsr dma

    lda #<asm_macro_reu
    sta dma_reu
    lda #>asm_macro_reu
    sta dma_reu+1
    lda #1
    sta dma_reu+2
    lda #<asm_macro_packed_ram
    sta dma_c64
    lda #>asm_macro_packed_ram
    sta dma_c64+1
    lda #<asm_macro_token_bytes
    sta dma_len
    lda #>asm_macro_token_bytes
    sta dma_len+1
    lda #$91
    jsr dma
    jsr .check_packed
    bne .bad

    lda asm_macro_packed_ram+asm_macro_token_bytes-4
    pha
    lda asm_macro_packed_ram+asm_macro_token_bytes-3
    pha
    jsr unpack_staged_block
    pla
    sta asm_macro_ram+asm_macro_size+1
    pla
    sta asm_macro_ram+asm_macro_size

    lda #>asm_prewarm_macro_reu
    jsr .stock
    lda #<(asm_macro_size+2)
    sta dma_len
    lda #>(asm_macro_size+2)
    sta dma_len+1
    lda #$90
    jsr dma
    clc
    bcc .restore
.bad:
    sec
.restore:
    php
    jsr .scratch
    lda #$91
    jsr dma
    plp
    rts

.scratch:
    lda #>asm_prewarm_scratch_reu
    jsr .stock
    lda #asm_prewarm_macro_pages
    sta dma_len+1
    rts

.stock:
    jsr source_reu_setup
    lda #2
    sta dma_reu+2
    lda #>asm_macro_ram
    sta dma_c64+1
    rts

; These two sums cover the packed bytes, including the decoded seal.
.salt = -asm_macro_token_bytes & 255
.check_packed:
    ldy #.salt
    sty .rolling+1
    lda #>(asm_macro_packed_ram-.salt)
    sta .input+2
    ldx #>(asm_macro_token_bytes+$ff)
    stx .pages
    tya
.next:
    clc
.input:
    adc asm_macro_packed_ram-.salt,y
    tax
    clc
.rolling:
    adc #0
    sta .rolling+1
    txa
    iny
    bne .next
    inc .input+2
    dec .pages
    bne .next
    ora .rolling+1
    rts
.pages: !byte 0

!if asm_macro_ram+asm_prewarm_macro_pages*$100 <> emitter_imports {
    !error "macro prewarm loan must end before live imports"
}
!if asm_macro_packed_ram < asm_macro_ram | asm_macro_packed_ram+asm_macro_token_bytes > emitter_imports {
    !error "packed macro prewarm input crosses its CPU loan"
}
!if asm_macro_size+2 > asm_prewarm_macro_pages*$100 {
    !error "decoded macro exceeds its prewarm REU extent"
}
!if asm_prewarm_macro_reu+asm_prewarm_macro_pages*$100 > asm_prewarm_scratch_reu {
    !error "prewarmed macro stock overlaps its cold scratch"
}
