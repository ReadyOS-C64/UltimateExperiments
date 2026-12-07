; Resolve a scalar reference after the native caller reads its name.
; Return the continuation in ordinal_import_row and the slot in X/Y.
!zone resolve_private_ordinal_actual
resolve_private_ordinal_actual:
    jsr private_ordinal_reference_lane
    beq .ordinary
    jsr check_private_ordinal_reference
    bcs .mismatch
    cmp #3
    beq .unit
    ldy #7
    cmp #2
    bne +
    jmp .select
+
    lda #0
    ldy #4
    jmp .select
.unit:
    jsr capture_private_ordinal_unit
    bcs .failure
    ldy #8
    jmp .select
.mismatch:
    lda #err_syntax
    sec
.failure:
    rts

.ordinary:
    ; Indexed lookahead can page source through REU. Finish that work
    ; before any native continuation can open a different scope.
    lda $01
    ora #$05
    sta $01
    lda parse_sp
    pha
    tsx
    dex
    dex
    stx parse_sp
    jsr .classify
    tax
    pla
    sta parse_sp
    txa
    ldx last_error
    beq .ready
    txa
    sec
    rts
.ready:
    pha
    tya
    tax
    pla
    clc
    rts

.classify:
    jsr indexed_parse_var_actual
    cmp #'^'
    beq .pointer
!if public_pointer_var_calls {
    cmp #'('
    beq .pointer
}
    cmp #'.'
    beq .qualified
    jsr lookup_parameter
    bcs .owned
    lda parameter_kinds,x
    eor parser_scratch_end
    beq .forward
    cmp #8
    beq .frame
    ldy #6
    bne .select
.pointer:
    ldy #1
    bne .select
.qualified:
    ldy #2
    bne .select
.owned:
    ldy #3
    bne .select
.forward:
    ldy #4
    bne .check_parameter
.frame:
    ldy #5
.check_parameter:
    pha
    tya
    pha
    jsr ordinal_compiler_open_data
    jsr select_private_ordinal_formal
    jsr ordinal_compiler_close_data
    tay
    pla
    cpy #0
    beq +
    pla
    lda #err_syntax
    sta last_error
    rts
+   tay
    pla
.select:
    pha
    lda .targets_low-1,y
    sta ordinal_import_row
    lda .targets_high-1,y
    sta ordinal_import_row+1
    txa
    tay
    pla
    clc
    rts
.targets_low:
    !byte <pointer_reference_term,<compile_qualified_reference,<compile_owned_reference,<reference_parameter_argument
    !byte <private_ordinal_native_frame,<borrowed_element_argument,<compile_validated_ordinal_local_reference,<private_ordinal_var_return
.targets_high:
    !byte >pointer_reference_term,>compile_qualified_reference,>compile_owned_reference,>reference_parameter_argument
    !byte >private_ordinal_native_frame,>borrowed_element_argument,>compile_validated_ordinal_local_reference,>private_ordinal_var_return
