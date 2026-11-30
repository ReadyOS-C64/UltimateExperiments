; X selects the incoming phase. The populated extension has one owner:
; contiguous CPU RAM in Edit and Disk, or its REU copy in Parse and Run.
!zone sync_source_extension
sync_source_extension:
    lda edit_length+1
    cmp #source_cpu_pages
    bcc .done
    lda source_parked
    cmp .parked_by_phase,x
    beq .done
    eor #1
    sta source_parked
    bne .save
    jsr park_source_pairs
    lda #$91
    bne .transfer
.save:
    lda #$90
.transfer:
    pha
    lda #>source_extension_reu
    jsr source_reu_setup
    lda #>source_extension
    sta dma_c64+1
    lda edit_length+1
    sec
    sbc #source_cpu_pages-1
    sta dma_len+1
    pla
    jmp dma
.done:
    rts
.parked_by_phase: !byte 0,1,1,1,0

park_source_pairs:
    lda #>source_extension
    ldy #>(source+source_pages*$100)
    jmp park_execution_range

source_reu_setup:
    ; A is the REU page in the compiler bank. Callers supply the C64 page
    ; and the number of pages. Keep X and Y for the caller's phase or index.
    sta dma_reu+1
!if hosted {
    lda parser_helpers_bank
} else {
    lda #0
}
    sta dma_reu+2
    lda #0
    sta dma_reu
    sta dma_c64
    sta dma_len
    sta dma_len+1
    rts

source_parked: !byte 0
!if hosted {
source_limit_page: !byte >source_cpu_limit
} else {
source_limit_page: !byte >source_limit
}
