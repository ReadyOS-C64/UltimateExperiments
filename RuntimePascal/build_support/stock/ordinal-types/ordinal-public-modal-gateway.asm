; ReadyOS mounts this gate in the checked indexed-gateway page for
; the whole compilation. Its borrowed $4900 page is restored before
; the calling Parse or Emit worker regains control.
; The native veneers need A, Y and carry on return.
!zone ordinal_public_modal_gateway
modal_compiler:
    pha
    lda #0
    beq .enter
modal_finalize:
    jsr .prepare
    bcs .abort
    jmp finalize_candidate
.abort:
    jmp abort_emit
.prepare:
    pha
    lda #3
    bne .enter
modal_append:
    pha
    lda #6
.enter:
    sta .call+1
    txa
    pha
    tya
    pha
    lda #ordinal_modal_backup_page
    ldx #$90
    jsr .transfer
    bcs .no_backup
    lda #stock_rposcp_page
    ldx #$91
    jsr .transfer
    bcs .bad_packet
    ldx #>(ordinal_modal_ram+$100)
    jsr checksum_through_page
    bne .bad_packet
    pla
    tay
    pla
    tax
    pla
.call:
    jsr ordinal_modal_ram
.restore:
    php
    pha
    lda #ordinal_modal_backup_page
    ldx #$91
    jsr .transfer
    pla
    plp
    rts
.bad_packet:
    pla
    pla
    pla
    lda #err_reu
    sec
    bcs .restore
.no_backup:
    pla
    pla
    pla
    lda #err_reu
    rts
.transfer:
    jsr source_reu_setup
    lda ordinal_stock_bank
    sta dma_reu+2
    lda #>ordinal_modal_ram
    sta dma_c64+1
    inc dma_len+1
    txa
    jsr dma
    clc
    bit $df00                 ; only ordinary writes and reads are issued
    bvs +
    sec
+   rts
