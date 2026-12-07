; The ordinary Parse/Generate operations share this checked image.
; Only the lexical leaf operations use the native Parse error frame.
!zone ordinal_public_extension_control
ordinal_public_extension_control:
!ifdef ordinal_loop_shared_scope {
    cpx #$84
    beq ordinal_parse_loop_scoped
    cpx #$85
    beq ordinal_emit_loop_swap
}
    cpx #$80
    bcs .lexical
    jmp ordinal_public_call_control
.lexical:
    sta .argument+1
    stx .operation+1
    lda parse_sp
    pha
    lda $01
    pha
    and #$fc
    sta $01
    ; Native lexer failures unwind to their saved Parse frame. Point
    ; that frame at the scope's cleanup while the extension owns RAM.
    tsx
    dex
    dex
    stx parse_sp
.argument:
    lda #0
.operation:
    ldx #0
    jsr .dispatch
    tay
    pla
    sta $01
    pla
    sta parse_sp
    tya
    rts

.dispatch:
    cpx #$80
    bne .extended
    jsr scan_ordinal_name
    bcc +
    lda #0                      ; a regular missing ordinal name
+   rts
.extended:
!ifdef ordinal_public_nominal_result {
    cpx #$82
    bne .external
    jmp classify_extended_ordinal_flow
.external:
    cpx #$83
    bne .bad
    jmp verify_public_ordinal_external
}
.bad:
    lda #err_reu
    sec
    rts
