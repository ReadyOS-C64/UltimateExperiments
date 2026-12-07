; Parse the contents of Succ or Pred after the caller has selected the
; operand shape and reserved the parent term. A is the descriptor (zero
; for an ordinary scalar), X is the direction, and Y is the width of
; an ordinary scalar (zero to use the expression's contextual width).
; The cursor is at '('.
; A nominal caller supplies its expected root in ordinal_assignment_owner.
!ifndef ordinal_step_probe_only {
!zone parse_ordinal_step_operand
parse_ordinal_step_operand:
    pha
    txa
    pha
    lda expression_type
    pha
    lda ordinal_assignment_owner
    pha
    tsx
    lda $0104,x
    beq .scalar
    tay
    lda ordinal_buffer-1,y
    cmp ordinal_assignment_owner
    bne .mismatch
    jsr ordinal_scalar_width
    bne .width
.scalar:
    lda ordinal_assignment_owner
    bne .mismatch
    tya
    beq .child
.width:
    jsr require_operand_type
    sta expression_type
.child:
    jsr enter_expression
    jsr bump
    lda ordinal_assignment_owner
    beq .numeric
    jsr parse_ordinal_flow_value
    jmp .close
.numeric:
    jsr parse_expression
.close:
    lda #')'
    jsr expect_char
    dec expression_depth
    pla
    sta ordinal_assignment_owner
    pla
    sta expression_type
    pla
    sta value+1
    pla
    sta value
    lda #term_ordinal_step
    clc
    rts
.mismatch:
    jmp syntax_at_name
}

!ifdef ordinal_step_shapes {
; This lookahead selects the exact bounds of a typed name or a private
; function result. An arithmetic expression uses its ordinary scalar
; type. The actual expression is still parsed once by the native parser.
!zone probe_ordinal_step_shape
probe_ordinal_step_shape:
    lda cursor
    pha
    lda source_read+2
    pha
    jsr bump
    jsr .probe
    tax
    pla
    sta source_read+2
    pla
    sta cursor
    txa
    rts
.probe:
    jsr peek
    ora #$20
    jsr is_letter
    bcc .context
    jsr name
    jsr peek
    cmp #'('
    beq .call
    cmp #')'
    bne .context
    jsr lookup_parameter
    bcc .formal
    jsr lookup_routine_local
    bcc .local
    jsr lookup_unit_variable
    bcc .unit
    jsr lookup_constant
    bcs .context
    lda ordinal_decl_refs,x
    bcc .shape
.formal:
    jsr select_ordinal_formal
    bne .shape
    jsr reference_parameter_type
    jmp .primitive
.local:
!ifdef ordinal_locals_parse_storage {
    and #ordinal_local_storage
    beq +
    lda routine_local_record_first,x
    bne .shape
+
}
    lda routine_local_types,x
    jmp .primitive
.unit:
    lda ordinal_var_refs,x
    bne .shape
    lda var_kinds,x
    jmp .primitive
.call:
    jsr probe_pointer_call_suffix
    bcs .context
    cmp #')'
    bne .context
    jsr lookup_routine
    bcs .context
    pha
    lda lookup_index
    asl
    asl
    tax
    lda ordinal_callable_rows+3,x
    beq .ordinary_call
    tay
    pla
    tya
    bne .shape
.ordinary_call:
    pla
    jsr compile_return_type
.primitive:
    and #signature_type_mask
    cmp #type_byte
    beq .width
    cmp #type_word
    beq .width
.context:
    lda #0
.shape:
    ldy #0
    rts
.width:
    tay
    lda #0
    rts
}
