; Nominal comparisons and Case use the usual byte branches and hidden
; selector storage after the parser checks the enum's root identity.
ordinal_operand_groups = ordinal_assignment_owner+1
ordinal_case_owners = ordinal_operand_groups+1
!if ordinal_case_owners+max_nesting+1 > ordinal_scratch {
    !error "Ordinal Case owner rows cross the codec scratch"
}

!zone parse_ordinal_comparison
parse_ordinal_comparison:
    jsr probe_nominal_ordinal
    bcc .nominal
    jmp parse_comparison
.nominal:
    sta ordinal_assignment_owner
    lda #type_byte
    sta expression_type
    lda #stmt_eq
    jsr add_statement
    txa
    pha
    jsr parse_grouped_nominal_operand
    jsr read_relation
    sta condition_kind
    pla
    tax
    lda condition_kind
    sta statement_kind,x
    lda term_count
    sta statement_mid,x
    txa
    pha
    jsr parse_grouped_nominal_operand
    pla
    tax
    jmp finish_statement_terms

; Look through operand grouping without taking the ordinary condition
; scanner's cursor. Carry clear returns the nominal root reference.
!zone probe_nominal_ordinal
probe_nominal_ordinal:
    lda cursor
    pha
    lda source_read+2
    pha
    jsr nominal_operand_prefix
    bcc .missing
    jsr read_nominal_ordinal_name
    bcc .restore
.missing:
    sec
.restore:
    tay
    pla
    sta source_read+2
    pla
    sta cursor
    tya
    rts

!zone nominal_operand_prefix
nominal_operand_prefix:
    lda #0
    sta ordinal_operand_groups
.next:
    jsr peek
    cmp #'('
    bne .name
    inc ordinal_operand_groups
    ldx ordinal_operand_groups
    cpx #max_expression_depth+1
    bcs .depth
    jsr bump
    jmp .next
.name:
    ora #$20
    jmp is_letter
.depth:
    jmp limit

!zone parse_grouped_nominal_operand
parse_grouped_nominal_operand:
    jsr nominal_operand_prefix
    bcs .name
    jmp syntax
.name:
    jsr parse_nominal_ordinal_value
.close:
    lda ordinal_operand_groups
    beq .done
    +punctuation ')'
    dec ordinal_operand_groups
    bne .close
.done:
    rts

!zone infer_ordinal_case_type
infer_ordinal_case_type:
    pha
    jsr probe_nominal_ordinal
    ldx nesting
    bcs .ordinary
    sta ordinal_case_owners,x
    lda #type_byte
    sta expression_type
    pla
    rts
.ordinary:
    lda #0
    sta ordinal_case_owners,x
    pla
    jmp infer_expression_type

; The hidden Case value is always a scalar storage slot. Preserve its
; enum type separately so no range store or extra relocation is needed.
!zone parse_ordinal_case_selector
parse_ordinal_case_selector:
    pha
    ldx nesting
    lda ordinal_case_owners,x
    bne .nominal
    pla
    jmp parse_generated_assignment
.nominal:
    sta ordinal_assignment_owner
    lda #stmt_assign
    jsr add_statement
    pla
    sta statement_target,x
    txa
    pha
    jsr parse_grouped_nominal_operand
    pla
    tax
    jmp finish_statement_terms

; Only enumerators of the selector's root enum are valid labels.
; Native Case continues to enforce duplicate values and patch branches.
!zone read_ordinal_case_label
read_ordinal_case_label:
    ldx nesting
    lda ordinal_case_owners,x
    bne .nominal
    jmp parse_scalar_value
.nominal:
    sta ordinal_assignment_owner
    jsr read_nominal_ordinal_name
    bcs .bad
    cmp ordinal_assignment_owner
    bne .bad
    cpy #term_literal
    bne .bad
    rts
.bad:
    jmp syntax_at_name
