; Ordinal span rows are [offset low, length low, length page:offset page].
; The caller owns wire admission and commits only after publication succeeds.
!zone public_ordinal_registry
!ifndef ordinal_public_parse_extension_enabled {
commit_public_ordinal_span:
    cpx #max_modules
    bcc +
    rts
+
    lda loaned_public_admitted
    beq .bad
    lda loaned_public_size
    sta .row+1
    ora loaned_public_size+1
    beq .clear
    lda loaned_public_size+1
    ora loaned_public_offset+1
    cmp #2
    bcs .bad
    lda loaned_public_offset
    sta .row
    lda loaned_public_size+1
    asl
    ora loaned_public_offset+1
    bpl .store
.clear:
    sta .row
.store:
    sta .row+2
    ldy #$90
    bne .transfer
}

; Prepare read_cached_code_span's address-independent geometry.
; Return the original slot in X for that routine.
prepare_public_ordinal_span:
    jsr prepare_optional_public_ordinal_span
    bcs .bad
    lda cache_span_length
    ora cache_span_length+1
    beq .bad
    clc
    rts

; A cleared row is a valid absence. A failed transfer or invalid row
; remains an error even when the other side has no ordinal signature.
prepare_optional_public_ordinal_span:
    cpx #max_modules
    bcs .bad
    lda slot_bits,x
    and module_slots
    beq .bad
    ldy #$91
    jsr .transfer
    bcs .bad
    lda .row+2
    cmp #4
    bcs .bad
    lsr
    tay
    lda #0
    rol
    sta cache_span_offset+1
    sty cache_span_length+1
    lda .row
    sta cache_span_offset
    lda .row+1
    sta cache_span_length
    ora cache_span_length+1
    bne .present
    lda cache_span_offset
    ora cache_span_offset+1
    bne .bad
.present:
    clc
    rts
.bad:
    sec
    rts

.transfer:
    stx .slot+1
    txa
    asl
.slot:
    adc #0
    sta dma_reu
    lda #>ordinal_public_registry_reu
    sta dma_reu+1
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    lda #<.row
    sta dma_c64
    lda #>.row
    sta dma_c64+1
    lda #3
    sta dma_len
    lda #0
    sta dma_len+1
    tya
    jsr dma
    lda $df00
    eor #$40
    and #$60
    cmp #1
    rts
.row: !fill 3,0

!if <ordinal_public_registry_reu | max_modules*3 > 256 {
    !error "Ordinal registry rows must fit their aligned REU page"
}
