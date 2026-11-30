; Enter with the old validator entry in Y and the candidate end in A/X.
; The plain validator and the extended one share the same entry offsets.
!zone catalog_native_link
catalog_native_link:
!if hosted = 0 {
    bit m_entry_pages
    bpl .plain
    pha
    lda magic+2
    cmp #object_image_relocation
    pla
    bcs .marked
.plain:
    jmp validate_plain_body
.marked:
}
    sty .call+1
    pha
    txa
    pha
!if hosted = 0 {
    lda #$90
    ldx #phase_transfer_validator_backup
    jsr transfer_phase_data
}
    lda #$90
    jsr catalog_transfer_tail
    jsr catalog_fetch_stock
    bcs .damaged
    lda #<catalog_packed_ram
    sta dma_c64
    lda #>catalog_packed_ram
    sta dma_c64+1
    jsr unpack_staged_block
    pla
    tax
    pla
.call:
    jsr link_validator_ram
.return:
    php
    pha
    lda #$91
    jsr catalog_transfer_tail
    pla
    plp
!if hosted {
    rts
} else {
    jmp restore_plain_validation
}
.damaged:
    pla
    tax
    pla
    sec
    bcs .return
