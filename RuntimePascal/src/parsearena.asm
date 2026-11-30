; The first page of the loan holds code. The source extension follows
; it. The REU source remains available for the next Edit or Disk phase.
parse_from_arena:
    lda #>source_extension_reu
    jsr source_reu_setup
    lda #>parse_source_arena
    sta dma_c64+1
    lda edit_length+1
    sec
    sbc #source_cpu_pages-1
    sta dma_len+1
    lda #$91
    jsr dma
    lda #<read_mapped_char
    sta source_read_route+1
    lda #>read_mapped_char
    sta source_read_route+2
    jsr parse_with_retry
    ldx #<source_read
    stx source_read_route+1
    ldx #>source_read
    stx source_read_route+2
    rts

; Keep the logical page separate from the physical read. Most reads
; use the same page, including lookahead that rewinds within that page.
; EOR preserves the caller's carry on the short path.
!zone read_mapped_char
read_mapped_char:
    lda source_read+2
.logical:
    eor #0
    bne .remap
.read:
    lda source,y
    rts
.remap:
    php
    lda source_read+2
    sta .logical+1
    cmp #>source_extension
    bcc +
    adc #((>parse_source_arena)-(>source_extension)-1)
+   sta .read+2
    plp
    jmp .read
