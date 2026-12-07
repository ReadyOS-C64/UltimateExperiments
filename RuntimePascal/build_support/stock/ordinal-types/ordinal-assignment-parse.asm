; Parse stage for private unit ordinal assignments. Ordinary statements
; keep the native statement and expression paths.
ordinal_assignment_owner = ordinal_pending_end+1

!zone parse_ordinal_assignment
parse_ordinal_assignment:
    ldx statement_count
    dex
    lda statement_kind,x
    cmp #stmt_assign
!ifdef parse_ordinal_result_value {
    beq .storage
    cmp #stmt_result
    bne .ordinary
    jmp parse_ordinal_result_value
.storage:
} else {
    bne .ordinary
}
    lda statement_target,x
    cmp #max_vars
!ifdef ordinal_locals_parse_storage {
    bcc .unit
    jsr select_ordinal_local_assignment
    bcs .ordinary
    sta statement_mid,x
    bne .typed
.unit:
} else {
    bcs .ordinary
}
    tay
    lda ordinal_var_refs,y
    beq .ordinary
!ifdef ordinal_locals_parse_storage {
.typed:
}
    tay
    lda ordinal_buffer-1,y
    beq .numeric
    sta ordinal_assignment_owner
    lda #type_byte
!ifdef ordinal_locals_parse_storage {
    ldy statement_kind,x
    bne +
}
    sta statement_mid,x
!ifdef ordinal_locals_parse_storage {
+
}
!ifdef parse_ordinal_flow_value {
    jmp parse_ordinal_flow_value
} else {
    jmp parse_nominal_ordinal_value
}
.numeric:
    ; Evaluate in full word width and use existing byte operand promotion.
    ; Emit checks the result before it narrows to the storage width.
    lda #type_word
    sta expression_type
!ifdef ordinal_locals_parse_storage {
    ldy statement_kind,x
    beq +
    lda #stmt_assign|stmt_boolean_atom|stmt_word
    sta statement_kind,x
    bne ++
+
}
    sta statement_mid,x
!ifdef ordinal_locals_parse_storage {
++
}
    lda subscript_promotion
    pha
    lda #1
    sta subscript_promotion
    jsr parse_expression
    pla
    sta subscript_promotion
    rts
.ordinary:
    jmp parse_expression

; A member constant or private unit variable is represented by one
; ordinary expression term after identity has been checked.
!zone parse_nominal_ordinal_value
parse_nominal_ordinal_value:
    jsr read_nominal_ordinal_name
    bcs .bad
    cmp ordinal_assignment_owner
    bne .bad
    tya
    jmp append_generated_term
.bad:
    jmp syntax_at_name

; Consume one name and respect normal shadowing. Return the enum's
; owner reference in A, term kind in Y and operand in value.
!zone read_nominal_ordinal_name
read_nominal_ordinal_name:
    jsr name
    jsr lookup_parameter
!ifdef read_nominal_ordinal_formal {
    bcs .local
    jmp read_nominal_ordinal_formal
.local:
read_nominal_ordinal_local_name = *
} else {
    bcc .missing
}
    jsr lookup_routine_local
!ifdef ordinal_locals_parse_storage {
    bcs .unit
    and #ordinal_local_storage|var_string
    cmp #ordinal_local_storage|var_string
    bne .missing
    ldy routine_local_record_first,x
    lda ordinal_buffer-1,y
    pha
    jsr stack_local_term
    tay
    bne .found
.unit:
} else {
    bcc .missing
}
    jsr lookup_unit_variable
    bcc .variable
    jsr lookup_constant
    bcs .missing
    lda ordinal_decl_refs,x
    beq .missing
    pha
    lda #type_byte
    sta literal_type
    jsr read_constant
    ldy #term_literal
    beq .found
.variable:
    ldy ordinal_var_refs,x
    beq .missing
    lda ordinal_buffer-1,y
    beq .missing
    pha
    stx value
    lda #0
    sta value+1
    ldy #term_variable
.found:
    pla
    clc
    rts
.missing:
    sec
    rts

; Primitive expressions may read numeric subranges. An enum or its
; subrange reaches the checked nominal route only, including for calls.
!zone parse_ordinal_variable_operand
parse_ordinal_variable_operand:
    pha
    ldy ordinal_var_refs,x
    beq .ordinary
    lda ordinal_buffer-1,y
    bne .bad
.ordinary:
    pla
    jmp named_variable_operand
.bad:
    jmp syntax_at_name

!zone parse_ordinal_constant_operand
parse_ordinal_constant_operand:
    ldy ordinal_decl_refs,x
    bne .bad
    jmp expression_constant
.bad:
    jmp syntax_at_name

; An address or an implicit loop increment could write past the range
; guard. Reject both uses until their lowering carries the shape.
!zone lookup_nonordinal_unit_variable
lookup_nonordinal_unit_variable:
    jsr lookup_unit_variable
    bcs .done
    ldy ordinal_var_refs,x
    bne .bad
.done:
    rts
.bad:
    jmp syntax_at_name
