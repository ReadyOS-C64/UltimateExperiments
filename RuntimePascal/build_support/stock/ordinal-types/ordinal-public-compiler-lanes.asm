; Hold materialized callable descriptors for one candidate. A normalized
; typed gate marker selects four refs and an explicit presence byte, so a
; known scalar-only provider is distinct from a cache miss. The provider
; registry and the final object's interned import rows are independent.
ordinal_compiler_lanes_page = $37
ordinal_compiler_lane_rows = 32
ordinal_compiler_lane_bytes = 5
ordinal_compiler_lanes_bytes = ordinal_compiler_lane_rows*ordinal_compiler_lane_bytes
!if ordinal_compiler_lanes_bytes > $100 {
    !error "Ordinal compiler lane rows cross their reserved REU page"
}

!zone ordinal_public_compiler_lanes
reset_ordinal_compiler_lanes:
    jsr .page
    lda #ordinal_compiler_lanes_bytes
    sta dma_len
    jmp dma_zero_reu

; A is the one-based typed gate marker times four. A/C reports whether
; its row has already been qualified for this candidate. Each hit
; restores ordinal_import_row[0..3], including a known zero-lane row.
read_ordinal_compiler_lanes:
    jsr .descriptor
    bcs .missing
    jsr .fetch
    beq .missing
    clc
    rts
.missing:
    sec
    rts

; Write only a completely admitted qualifier result. An invalid marker
; leaves the existing rows alone.
save_ordinal_compiler_lanes:
    jsr .descriptor
    bcs .invalid
    lda #1
    sta ordinal_import_row+4
    lda #$90
    jsr dma
    clc
.invalid:
    rts

!ifdef ordinal_qualify_worker {
; Look up a checked gate marker on first use. The qualifier
; restores the active parser and returns four refs or an error. Only a
; successful row is admitted to this candidate's REU map.
qualify_ordinal_compiler_lanes:
    pha
    jsr read_ordinal_compiler_lanes
    bcc .cached
    pla
    pha
    jsr ordinal_qualify_worker
    bcs .qualify_error
    pla
    pha
    jsr save_ordinal_compiler_lanes
.cached:
    pla
    clc
    rts
.qualify_error:
    tax
    pla
    txa
    sec
    rts
}

.fetch:
    lda #$91
    jsr dma
    lda ordinal_import_row+4
    rts

.descriptor:
    tax
    and #3
    bne .bad
    cpx #4
    bcc .bad
    cpx #4*(ordinal_compiler_lane_rows+1)
    bcs .bad
    jsr .page
    txa
    sec
    sbc #4
    sta dma_reu
    lsr
    lsr
    adc dma_reu                 ; carry is clear after shifting a multiple of four
    sta dma_reu
    lda #<ordinal_import_row
    sta dma_c64
    lda #>ordinal_import_row
    sta dma_c64+1
    lda #ordinal_compiler_lane_bytes
    sta dma_len
    clc
    rts
.bad:
    sec
    rts

.page:
    lda #ordinal_compiler_lanes_page
    jsr source_reu_setup
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    rts

!ifdef ordinal_public_alias_rows {
!if ordinal_compiler_lanes_bytes+max_imports > $100 {
    !error "Compiler alias gates cross the ordinal sidecar page"
}

; Alias declarations own the final one-byte rows on this page.
; A is the zero-based alias. X supplies its registered gate on write.
read_ordinal_alias_gate:
    ldy #$91
    bne .alias
save_ordinal_alias_gate:
    stx ordinal_import_row+4
    ldy #$90
.alias:
    pha
    jsr .page
    pla
    clc
    adc #ordinal_compiler_lanes_bytes
    sta dma_reu
    lda #<(ordinal_import_row+4)
    sta dma_c64
    lda #>(ordinal_import_row+4)
    sta dma_c64+1
    lda #1
    sta dma_len
    tya
    jsr dma
    lda $df00
    eor #$40
    and #$60
    cmp #1
    lda ordinal_import_row+4
    rts
}
end_ordinal_public_compiler_lanes:
