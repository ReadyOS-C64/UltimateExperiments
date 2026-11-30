; Boolean values use the byte representation 0/1. Keep their type
; distinct while parsing and lower them to ordinary branches and stores.
; Return 0 or 1 for a literal, or type_boolean for a named operand.
; A named operand stays at its start so term can parse the complete call.
!zone boolean_operand_type
boolean_operand_type:
    jsr try_boolean_literal
    bcc .done
    jsr folded
    jsr is_letter
    bcc .miss
    lda cursor
    pha
    lda source_read+2
    pha
    jsr condition_scalar_type
    bcs .rewind
    cmp #type_boolean
    beq +
    sec
    bcs .rewind
+   clc
.rewind:
    pla
    sta source_read+2
    pla
    sta cursor
    lda #type_boolean
.done:
    rts
.miss:
    sec
    rts

append_boolean_operand:
    cmp #type_boolean
    bne .literal
    sta expression_type
    lda #0
    jmp term
.literal:
    sta value
    lda #0
    sta value+1
    jmp append_generated_term

!zone parse_boolean_assignment
parse_boolean_assignment:
    jsr parse_condition
    txa
    pha
    lda #1
    jsr .store
    lda #0
    jsr add_condition_jump
    txa
    tay
    pla
    tax
    tya
    pha
    lda statement_count
    jsr patch_condition_chain
    lda #0
    jsr .store
    pla
    tax
    lda statement_count
    jsr patch_condition_chain
    lda boolean_target_kind
    rts
.store:
    tay
    lda boolean_target_kind
    jsr add_statement
    lda destination
    sta statement_target,x
    txa
    pha
    tya
    jsr append_boolean_operand
    pla
    tax
    jmp finish_statement_terms

!zone try_boolean_predicate
try_boolean_predicate:
    jsr boolean_operand_type
    bcs .done
    tay
    lda #stmt_ne
    jsr add_statement
    txa
    pha
    tya
    jsr append_boolean_operand
    pla
    tax
    lda term_count
    sta statement_mid,x
    txa
    pha
    jsr peek
    cmp #'='
    beq .relation
    cmp #'<'
    beq .relation
    lda #0
    beq .right
.relation:
    jsr read_relation
    cmp #stmt_eq
    beq +
    cmp #stmt_ne
    bne .bad
+   sta condition_kind
    jsr peek
    jsr boolean_operand_type
    bcs .bad
    tay
    pla
    tax
    pha
    lda condition_kind
    sta statement_kind,x
    tya
.right:
    jsr append_boolean_operand
    pla
    tax
    jsr finish_statement_terms
    clc
.done:
    rts
.bad:
    jmp syntax
