; Borrow the RAM beneath KERNAL for one synchronous public-ordinal
; operation. Disk I/O takes place before or after library validation.
!zone ordinal_link_scope
!ifndef ordinal_readyos_modal_scope { ordinal_readyos_modal_scope = 0 }
!if ordinal_readyos_modal_scope {
; The resident Build wrapper restored the shell before jumping here.
ordinal_publish_after_gateway:
    pla
    plp
    bcs .compile_failed
    ldx #publish_source
    jmp link_with_saved_zp
.compile_failed:
    rts
}
ordinal_publish_scoped:
!if ordinal_readyos_modal_scope = 0 {
    pha
}
    lda #<ordinal_publish_entry
    bne .enter
ordinal_library_scoped:
!if ordinal_readyos_modal_scope = 0 {
    pha
}
    lda #<ordinal_library_entry
!if ordinal_readyos_modal_scope = 0 {
!ifdef ordinal_public_compiler_control_enabled {
    bne .enter
ordinal_compiler_scoped:
    pha
    lda #<ordinal_compiler_entry
}
!ifdef ordinal_public_qualify_control_enabled {
!ifndef ordinal_public_compiler_control_enabled {
    bne .enter
ordinal_qualify_scoped:
    pha
    lda #<ordinal_qualify_entry
}
}
!ifdef ordinal_public_emit_control_enabled {
    bne .enter
ordinal_finalize_scoped:
    jsr ordinal_prepare_scoped
    bcs .emit_error
    jmp finalize_candidate
.emit_error:
    jmp abort_emit
ordinal_prepare_scoped:
    pha
    lda #<ordinal_prepare_entry
    bne .enter
ordinal_append_scoped:
    pha
    lda #<ordinal_append_entry
}
}
.enter:
    sta .call+1
!if ordinal_readyos_modal_scope = 0 {
    stx .argument_x+1
    sty .argument_y+1
    pla
    sta .argument_a+1
}
    php
    sei
    lda $01
    pha
!ifdef stock_rpostp_page {
    lda #$35                    ; I/O visible, KERNAL shadow retained
} else {
    and #$fd                    ; enable I/O while KERNAL ROM is hidden
    ora #$05
}
    sta $01
    ldy #$90
    jsr .backup
    bcs .failed
    lda #stock_rpocor_page
!ifdef ordinal_public_parse_extension_enabled {
!if ordinal_readyos_modal_scope = 0 {
    ldy .call+1
    cpy #<ordinal_compiler_entry
    bne +
    lda #stock_rpopar_page
!ifdef stock_rpovar_page {
!ifdef stock_rpoarr_page {
    ordinal_var_scope_has_arrays = 1
} else {
    ordinal_var_scope_has_arrays = 0
}
!ifdef stock_rpostp_page {
    ordinal_var_scope_has_steps = 1
} else {
    ordinal_var_scope_has_steps = 0
}
    ldy .argument_x+1
!if ordinal_var_scope_has_arrays | ordinal_var_scope_has_steps {
    cpy #$86
    bcc +
    cpy #$8b
    bcs +
    lda .parse_pages-$86,y
} else {
    cpy #$8a
    bne +
    lda #stock_rpovar_page
}
} else {
!ifdef stock_rpostp_page {
    ldy .argument_x+1
!ifdef stock_rpoarr_page {
    cpy #$86
    bcc +
    lda #stock_rpoarr_page
}
    cpy #$88
    bcc +
    lda #stock_rpostp_page
} else {
!ifdef stock_rpoarr_page {
    ldy .argument_x+1
    cpy #$86
    bne +
    lda #stock_rpoarr_page
}
}
}
+
}
}
!ifdef stock_rpovar_page {
    ldx #>(ordinal_coordinator_limit-ordinal_coordinator_ram)
    ldy #$91
    jsr .checkout
} else {
    jsr .setup
    ldx #>(ordinal_coordinator_limit-ordinal_coordinator_ram)
    lda #$91
    jsr .transfer
}
    bcs .return_bad
    ldx #>ordinal_coordinator_limit
    jsr checksum_through_page
    bne .return_bad
!if ordinal_readyos_modal_scope = 0 {
.argument_x:
    ldx #0
.argument_y:
    ldy #0
.argument_a:
    lda #0
}
.call:
    jsr ordinal_coordinator_ram
!if ordinal_readyos_modal_scope = 0 {
    sta .result_a+1
    stx .result_x+1
    sty .result_y+1
}
    php
    ldy #$91
    jsr .backup
    bcs .restore_failed
    pla
    tay
    pla
    sta $01
    plp
    tya
    lsr
!if ordinal_readyos_modal_scope = 0 {
.result_a:
    lda #0
.result_x:
    ldx #0
.result_y:
    ldy #0
}
    rts
.restore_failed:
    pla
!ifdef stock_rpovar_page {
    bcs .failed                ; Being in this path already proves carry set.
} else {
    jmp .failed
}
.return_bad:
    ldy #$91
    jsr .backup
.failed:
    pla
    sta $01
    plp
    lda #err_reu
    jmp fail
.backup:
    lda #>ordinal_coordinator_backup
!ifdef stock_rpovar_page {
    ldx #ordinal_coordinator_loan_pages
.checkout:
    jsr .setup
    tya
} else {
    jsr .setup
    ldx #ordinal_coordinator_loan_pages
    tya
.transfer:
}
    stx dma_len+1
    jsr dma
!ifdef stock_rpostp_page {
    ; This scope issues only read and write commands. A compare status
    ; has already been cleared by the shared DMA entry.
    clc
    bit $df00
    bvs +
    sec
+
} else {
    lda $df00
    eor #$40
    and #$60
    cmp #1
}
    rts
.setup:
    jsr source_reu_setup
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    lda #>ordinal_coordinator_ram
    sta dma_c64+1
    rts

!ifdef stock_rpovar_page {
!if ordinal_readyos_modal_scope = 0 {
!if ordinal_var_scope_has_arrays | ordinal_var_scope_has_steps {
.parse_pages:
!ifdef stock_rpoarr_page {
    !byte stock_rpoarr_page,stock_rpoarr_page
} else {
    !byte stock_rpopar_page,stock_rpopar_page
}
!ifdef stock_rpostp_page {
    !byte stock_rpostp_page,stock_rpostp_page
} else {
    !byte stock_rpopar_page,stock_rpopar_page
}
    !byte stock_rpovar_page
}
}
}
