; Match and collect signed dependencies while the body graph scans source.
!source "layout.sym"
!source "usedlookup.asm"

* = asm_graph_reset_external
    lda #0
    sta asm_external_gate_count
    rts

!fill asm_graph_call_target-*,0
!zone graph_signed_target
    jsr macro_space
    cmp #'.'
    beq .qualified
    jsr asm_graph_find_routine
    bcs .unqualified
    rts
.unqualified:
    jsr .explicit_alias
    bcc .external
    jsr .symbol
    jsr discover_used_target
    jmp .resolved
.qualified:
    ldx #7
-   lda macro_name,x
    sta import_name,x
    dex
    bpl -
    jsr macro_step
    jsr macro_space
    jsr macro_token
    jsr .symbol
    !ifdef raw_qualified_signature {
        jsr raw_qualified_signature
    } else {
        jsr qualified_signature
    }
.resolved:
    bcs .external
    cmp #4
    bcc .external
    cmp #typed_body_marker
    bcs .external
    tay
    and #signature_type_mask
    bne .external
    tya
    sta .candidate+1
    jsr compile_gate_descriptor
    pha
    txa
    jsr .has_extension
    pla
    bcs .extension
    jsr .has_extension
    bcc .external
.extension:
    ldx asm_external_gate_count
.candidate:
    lda #0
.scan:
    dex
    bmi .append
    cmp asm_external_gates,x
    bne .scan
.external:
    sec
    rts
.append:
    ldx asm_external_gate_count
    sta asm_external_gates,x
    !ifdef asm_graph_note_source {
        jmp asm_graph_note_source
    } else {
    inc asm_external_gate_count
    bne .external
    }
.has_extension:
!ifdef native_string_signature_rows {
    pha
    lsr
    lsr
    lsr
    lsr
    jsr .test_lane
    pla
    bcs .shape_done
.test_lane:
    and #15
    cmp #pointer_result_word        ; the word-pointer result has no shape row
    bne .shape
    lda #0
.shape:
    cmp #typed_argument_limit      ; Record lanes and bounded string lanes
.shape_done:
    rts
} else {
    pha
!ifdef asm_value_worker_ram {
    and #record_argument_kind_mask*16
} else {
    and #$f0
}
    cmp #$c0
    beq .match_high
    pla
!ifdef asm_value_worker_ram {
    and #record_argument_kind_mask
} else {
    and #$0f
}
    cmp #$0c
    beq .match
    clc
    rts
.match_high:
    pla
.match:
    sec
    rts
}
.symbol:
    ldx #7
-   lda macro_name,x
    sta ident,x
    dex
    bpl -
    rts
.explicit_alias:
    lda extern_count
    sta .remaining
    beq .missing
    ldy #0
.alias:
    ldx #0
-   lda externs,y
    cmp macro_name,x
    bne .next
    iny
    inx
    cpx #8
    bcc -
    clc
    rts
.next:
    tya
    ora #7
    tay
    iny
    dec .remaining
    bne .alias
.missing:
    sec
    rts
.remaining: !byte 0

!zone discover_used_target
discover_used_target:
    +search_used_routines 0
    sec
    rts
