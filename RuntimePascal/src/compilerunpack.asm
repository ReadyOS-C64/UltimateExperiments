; Put the token loop first to keep its branches on one page.
!source "src/unpack.asm"

; All packed phases use the compact decoder and the raw-cache handoff.
!zone compiler_unpack
compiler_unpack:
    jsr unpack_staged_block
    ldx active_overlay
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    beq .done
}
    jsr overlay_cache_descriptor
    lda #>window
    sta dma_c64+1
    lda #$90
    jsr dma
    lda #1
    sta overlay_cached,x
.done:
    jmp finish_overlay_load

unpack_two_staged_blocks:
    lda #2
    bne unpack_staged
unpack_staged_block:
    lda #1
unpack_staged:
    sta .blocks
    ldx #3
-   lda ptr,x
    pha
    dex
    bpl -
    lda dma_c64
    sta ptr
    lda dma_c64+1
    sta ptr+1
.decode:
    jsr unpack_block
    dec .blocks
    bne .decode
    ldx #0
-   pla
    sta ptr,x
    inx
    cpx #4
    bne -
    rts
.blocks: !byte 0
