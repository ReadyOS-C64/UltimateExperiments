!zone ordinal_enter_public_parse
; The typed Parse image is loaded afresh for a new candidate. Its
; initialized byte makes the first call clear the sidecar exactly once.
ordinal_enter_public_parse:
    pha
    lda ordinal_parse_lane_started
    bne .parse_marker
    jsr reset_ordinal_compiler_lanes
    inc ordinal_parse_lane_started
.parse_marker:
    ldx expression_depth
    lda #0
    sta ordinal_import_gate_by_depth-1,x
    pla
!ifdef ordinal_var_stock {
    cmp #typed_body_marker
    bcc .public_gate
    cmp #typed_body_marker+4*max_bodies
    bcs .public_gate
    sta ordinal_import_gate_by_depth-1,x
    clc
    rts
.public_gate:
}
    jsr ordinal_compiler_public_marker
    bcs .no_refs
    jsr qualify_ordinal_compiler_lanes
    bcs .return
    tax
!ifdef ordinal_public_nominal_result {
    ldy ordinal_import_row+3
    beq .refs
    jsr ordinal_compiler_open_data
    lda ordinal_buffer-1,y
    beq .scalar_result
    txa
    cmp ordinal_public_nominal_result
    bne .bad_result
    lda #0
    sta ordinal_public_nominal_result
.scalar_result:
    jsr ordinal_compiler_close_data
.refs:
}
    jsr ordinal_compiler_any_refs
    beq .no_refs
    txa
    ldx expression_depth
    sta ordinal_import_gate_by_depth-1,x
.no_refs:
    clc
.return:
    rts

!ifdef ordinal_public_nominal_result {
.bad_result:
    jsr ordinal_compiler_close_data
    lda #err_syntax
    sec
    rts
}
