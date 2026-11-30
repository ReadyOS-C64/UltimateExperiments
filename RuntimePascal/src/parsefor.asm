; Lower an inclusive counted loop to existing assignments and branches.
; The final value has a private slot so calls in a loop cannot change it.
!zone parse_for
parse_for:
    jsr enter_nesting
    jsr name
    jsr resolve_for_control
    sta expression_type
    sta .control_type
    stx .control
    lda for_controls
    pha
    lda local_for_controls
    pha
    jsr activate_for_control
    +punctuation ':'
    +punctuation '='
    lda .control
    jsr .assignment
    +try_kw key_downto
    bcc .descending
    +kw key_to
    lda #stmt_le
    bne .direction
.descending:
    lda #stmt_ge
.direction:
    sta .entry_kind
    ldx var_count
    cpx #max_vars
    bcc +
    jmp limit
+   stx .bound
    inc var_count
    lda .control_type
    sta expression_type
    sta var_kinds,x
    txa
    jsr .assignment
    +kw key_do
    lda .entry_kind
    ldx .bound
    ldy var_kinds,x
    cpy #type_word
    bne +
    ora #stmt_word
+   ora #stmt_for
    jsr add_statement
    stx .entry_test
    lda .control
    jsr .variable
    ldx .entry_test
    lda term_count
    sta statement_mid,x
    lda .bound
    jsr .variable
    ldx .entry_test
    jsr .end_terms
    lda loop_pending
    pha
    lda #0
    sta loop_pending
    lda .control
    pha
    lda .entry_test
    pha
    jsr parse_statement
    pla
    sta .entry_test
    tay
    pla
    sta .control

    ; Continue reaches the strict test. It exits at the bound before
    ; incrementing or decrementing, including zero and the maximum value.
    lda statement_kind,y
    sec
    sbc #1                       ; LE becomes LT, GE becomes GT
    jsr add_statement
    stx .step_test
    lda statement_first,y
    sta statement_first,x
    lda statement_mid,y
    sta statement_mid,x
    lda statement_end,y
    sta statement_end,x

    lda .control
    jsr .store
    txa
    pha
    lda .control
    jsr .variable
    ldy .entry_test
    lda statement_kind,y
    and #stmt_kind_mask
    cmp #stmt_ge
    lda #1
    ldx #0
    bcc +
    lda #$ff
    tax
+   sta value
    stx value+1
    lda #term_literal
    jsr .term
    pla
    tax
    jsr .end_terms

    lda #stmt_jump
    jsr add_statement
    lda .entry_test
    tay
    clc
    adc #1
    sta statement_target,x
    lda statement_count
    sta statement_target,y
    ldx .step_test
    sta statement_target,x
    txa
    jsr patch_loop_jumps
    pla
    sta loop_pending
    pla
    sta local_for_controls
    pla
    sta for_controls
    dec nesting
    lda #stmt_assign
    rts

.assignment:
parse_generated_assignment:
    jsr .store
    txa
    pha
    jsr parse_expression
    pla
    tax
.end_terms:
finish_statement_terms:
    lda term_count
    sta statement_end,x
    rts
.store:
    pha
    lda #stmt_assign
    jsr add_statement
    pla
    sta statement_target,x
    rts
.variable:
append_variable_term:
    sta value
    lda #0
    sta value+1
    bit value
    bmi .frame_term
    lda #term_variable
    bne .term
.frame_term:
    lda #term_parameter
.term:
append_generated_term:
    tay
    lda current_term
    pha
    tya
    pha
    jsr reserve_term
    pla
    ldx #0
    jmp save_term

for_controls: !byte 0
.control: !byte 0
.control_type: !byte 0
.bound: !byte 0
.entry_kind: !byte 0
.entry_test: !byte 0
.step_test: !byte 0

enter_nesting:
    inc nesting
    lda nesting
    cmp #max_nesting+1
    bcc +
    jmp limit
+   rts

; Use the bound's address directly. A/X can hold the control value while
; comparing, so the generated code never needs expression scratch here.
emit_for_compare:
    pha
    sta expr_end
    lda statement_first,x
    jsr emit_expression
    lda emit_control_abi
    bne +
    lda #object_counted
    sta emit_control_abi
+
    pla
    tax
    lda term_low,x
    asl
    sta emitted_variable
    lda emit_type
    cmp #type_word
    bne .low
    inc emitted_variable
    lda #$ec                     ; CPX bound high
    jsr near_operand
    dec emitted_variable
    lda #$d0                     ; BNE over low-byte comparison
    jsr put
    lda #3
    jsr put
.low:
    lda #$cd                     ; CMP bound low
    jmp near_operand

select_control_object:
    jsr select_array_object
    ldx emit_control_abi
    beq +
    jsr normalize_array_object
    lda emit_control_abi
+   cmp #0
    rts

word_bound:
    lda #type_word
    sta literal_type
    jmp parse_scalar_value

; Constants and named types share the table. A hit returns the constant tag
; in A and its table index in X.
!zone lookup_constant
lookup_constant:
    jsr lookup_named_declaration
    bcs .done
    lda declaration_types,x
    asl                          ; numeric and Boolean constants differ in bit 7
    beq .constant
    sec
.done:
    rts
.constant:
    ror
    rts

