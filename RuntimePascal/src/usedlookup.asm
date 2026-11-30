; A successful lookup fills the unit half of the import key and returns
; its signature. Plain Pascal names cannot match encoded state accessors.
!macro search_used_routines .emit_phase {
    lda used_units
    ora used_providers
    bne .search
    sec
    rts
.search:
    lda used_units
    sta used_search
    lda aux
    pha
    lda aux+1
    pha
    lda #<import_name
    sta aux
    lda #>import_name
    sta aux+1
    lda #$ff
    sta used_match
    ldx #0
    stx used_slot
.next:
    lsr used_search
    bcc .advance
    ldx used_slot
    jsr lookup_export_name
    bcs .advance
    ldx used_match
    bpl .ambiguous
    sta used_signature
    lda used_slot
    sta used_match
.advance:
    inc used_slot
    lda used_search
    bne .next
    jsr finish_used_lookup
    bcc .restore
    cmp #err_ambiguous_use
    beq .ambiguous
    sec
.restore:
    tax
    pla
    sta aux+1
    pla
    sta aux
    txa
    rts
.ambiguous:
    pla
    sta aux+1
    pla
    sta aux
    lda #err_ambiguous_use

    !if .emit_phase {
        jmp asm_ambiguous_call
    }
}
