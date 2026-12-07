; The replacement and import callers keep the existing physical type
; check. Save the real published gate before that check reuses X.
!zone compare_public_ordinal
find_public_export:
    jsr lookup_export_name
    bcs .missing
    jsr compare_public_import
    jmp find_export_compare_done
.missing:
    rts

compare_public_import:
    pha
    lda (aux),y
    tay
    lda #1
    bne .start
compare_public_export:
    pha
    lda #0
.start:
    sta compare_is_import
    pla
    stx compare_gate
    sty compare_marker
    jsr compare_bound_signature
    bcs .return
    ldx #3
-   lda ordinal_source,x
    sta compare_prior_zp,x
    dex
    bpl -
    jsr compare_public_group
    jsr restore_public_link_zp
.return:
    ldx compare_gate
    rts

!zone compare_public_group
compare_public_group:
    lda compare_gate
    and #3
    asl
    asl
    sta compare_provider_lane
    sta compare_candidate_lane
    jsr fetch_provider_ordinal_annex
    bcs .bad
    lda compare_provider_has_annex
    bne .mount
    lda magic+2
    cmp #object_ordinal_types
    bcc .same
.mount:
    jsr mount_public_ordinal_link
    bcs .bad
    jsr find_candidate_ordinal_annex
    bcs .bad
    lda #4
    sta compare_lanes_left
.lane:
    jsr find_candidate_ordinal_lane
    bcs .candidate_plain
    jsr find_provider_ordinal_lane
    bcs .bad
    lda compare_candidate_annex
    sta ordinal_source
    lda compare_candidate_annex+1
    sta ordinal_source+1
    lda #<public_compare_buffer
    sta ordinal_target
    lda #>public_compare_buffer
    sta ordinal_target+1
    lda compare_candidate_lane
    ldx compare_provider_lane
    jsr compare_ordinal_annex_lanes
    bcc .next
.bad:
    sec
    rts
.candidate_plain:
    jsr find_provider_ordinal_lane
    bcc .bad
.next:
    inc compare_candidate_lane
    inc compare_provider_lane
    dec compare_lanes_left
    bne .lane
.same:
    clc
    rts

find_candidate_ordinal_lane:
    lda compare_candidate_annex+1
    beq .plain
    sta ordinal_source+1
    lda compare_candidate_annex
    sta ordinal_source
    lda compare_candidate_lane
    jmp find_ordinal_annex_lane
find_provider_ordinal_lane:
    lda compare_provider_has_annex
    beq .plain
    lda #<public_compare_buffer
    sta ordinal_source
    lda #>public_compare_buffer
    sta ordinal_source+1
    lda compare_provider_lane
    jmp find_ordinal_annex_lane
.plain:
    sec
    rts

!zone find_candidate_ordinal_annex
find_candidate_ordinal_annex:
    lda #0
    sta compare_candidate_annex+1
    lda magic+2
    cmp #object_ordinal_types
    bcc .plain
    jsr array_payload_start
    bcs .return
    jsr open_signed_ordinal_trailer
    bcs .return
    lda ordinal_wire_size
    ora ordinal_wire_size+1
    beq .plain
    lda compare_is_import
    beq .address
    lda compare_marker
    and #3
    bne .plain                  ; a legacy marker cannot bind an ordinal
    jsr compact_symbol_start
    clc
    adc #9
    tay
    ldx #0
.import:
    cpx m_imports
    bcs .return
    lda meta,y
    cmp compare_marker
    beq .found
    tya
    clc
    adc #10
    tay
    inx
    bne .import
.found:
    txa
    asl
    asl
    ora #$40
    sta compare_candidate_lane
.address:
    lda ordinal_wire_offset
    sta compare_candidate_annex
    lda ordinal_wire_offset+1
    clc
    adc object_code_page
    sta compare_candidate_annex+1
    rts
.plain:
    clc
.return:
    rts
