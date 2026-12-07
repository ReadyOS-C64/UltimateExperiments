; Parse restored its callable worker over the materializer after the last
; qualification. Park the live owner rows while reloading the materializer.
ordinal_qualifier_reload_flag = $80

!zone enter_readyos_qualifier
enter_readyos_qualifier:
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
!ifdef ordinal_readyos_modal_scope {
    jsr prepare_ordinal_qualified_pages
} else {
    jsr prepare_snapshot_pages
}
    pla
    jmp dma

!ifdef ordinal_readyos_modal_scope {
; Pascal candidate and owner pages use ordinal scratch. A late native
; assembler fixup can still select the host's original macro staging.
!zone prepare_ordinal_qualified_pages
prepare_ordinal_qualified_pages:
    cmp #>qualified_candidate_reu
    bne .host_page
    jsr prepare_snapshot_pages
    lda ordinal_stock_bank
    sta dma_reu+2
    rts
.host_page:
    jmp prepare_snapshot_pages
}

!if <qualified_candidate_reu | >qualified_record_owners <> >(qualified_roots_hi+15) {
    !error "Qualified owner backup must fit a single candidate shadow page"
}
!if * > qualified_stock_stage {
    !error "Warm qualifier entry must survive a partial stock read"
}
