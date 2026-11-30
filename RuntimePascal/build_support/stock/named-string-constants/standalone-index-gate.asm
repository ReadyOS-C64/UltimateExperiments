* = named_index_gate

    lda named_index_ram+$fe
    cmp #named_index_sum_low
    bne .bad
    lda named_index_ram+$ff
    cmp #named_index_sum_rolling
    bne .bad
    lda #>named_index_ram
    sta dma_c64+1
    ldx #(>named_index_ram)+1
    jsr checksum_through_page
    bne .bad
    clc
    rts
.bad:
    lda #err_reu
    jmp fail

!if * > named_index_ram { !error "indexed-string gate crosses the first arena page" }
