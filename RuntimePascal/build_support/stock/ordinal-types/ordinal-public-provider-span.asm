restore_public_link_zp:
    ldx #3
-   lda compare_prior_zp,x
    sta ordinal_source,x
    dex
    bpl -
    rts

!zone fetch_provider_ordinal_annex
fetch_provider_ordinal_annex:
    lda #0
    sta compare_provider_has_annex
    lda compare_gate
    lsr
    lsr
    tax
    jsr prepare_optional_public_ordinal_span
    bcs .return
    lda cache_span_length
    ora cache_span_length+1
    beq .plain
    inc compare_provider_has_annex
    lda #<public_compare_buffer
    sta cache_span_address
    lda #>public_compare_buffer
    sta cache_span_address+1
    jmp read_cached_code_span
.plain:
    clc
.return:
    rts

compare_gate: !byte 0
compare_marker: !byte 0
compare_is_import: !byte 0
compare_provider_lane: !byte 0
compare_candidate_lane: !byte 0
compare_candidate_annex: !word 0
compare_provider_has_annex: !byte 0
compare_lanes_left: !byte 0
compare_prior_zp: !fill 4,0
public_nominal_gate_end:
