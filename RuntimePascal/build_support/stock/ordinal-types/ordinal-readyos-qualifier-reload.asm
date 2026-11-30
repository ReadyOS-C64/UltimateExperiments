; The previous qualification left its owner rows in the native window.
; Park their page in the candidate shadow until the cold image is back.
ordinal_qualifier_reload_flag = $80

!zone enter_readyos_qualifier
enter_readyos_qualifier:
    lda assembly_source
    bne .qualify
    bit record_qualifier_loaded
    bpl .qualify
    lda #$90
    jsr .owners
    jsr load_qualified_stock
    php
    pha
    lda #$91
    jsr .owners
    pla
    plp
    bcc .qualify
    rts
.qualify:
    jmp import_qualified_record
.owners:
    pha
    lda #>qualified_record_owners
    sta dma_c64+1
    lda #>qualified_candidate_reu
    ldy #1
    jsr prepare_snapshot_pages
    pla
    jmp dma

!if <qualified_candidate_reu | >qualified_record_owners <> >(qualified_roots_hi+15) {
    !error "Qualified owner backup must fit a single candidate shadow page"
}
!if * > qualified_stock_stage {
    !error "Warm qualifier entry must survive a partial stock read"
}
