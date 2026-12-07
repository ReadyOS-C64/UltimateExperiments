; Shell reports borrow the validator's CPU window after Build or Disk
; has returned. Keep the KERNAL visible for its character output.
!zone ordinal_public_display
ordinal_display_loader_start:
show_status:
    ldy #0
    beq .load
say_selected:
    ldy #3
    bne .load
show_library:
    ldy #6
.load:
    sty .report+1
    lda #$90
    ldx #phase_transfer_validator_backup
    jsr transfer_phase_data
    lda #stock_rporpt_page
    jsr source_reu_setup
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    lda #>link_validator_ram
    sta dma_c64+1
    lda #2
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>(link_validator_ram+$200)
    jsr checksum_through_page
    bne .restore
.report:
    jsr link_validator_ram
.restore:
    lda #$91
    ldx #phase_transfer_validator_backup
    jmp transfer_phase_data
