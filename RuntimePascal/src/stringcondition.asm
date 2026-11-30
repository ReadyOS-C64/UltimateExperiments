!zone parse_string_comparison
parse_string_comparison:
    lda #stmt_eq
    jsr add_statement
    txa
    pha
    jsr .term
    pla
    tax
    lda condition_kind
    sta statement_kind,x
    lda term_count
    sta statement_mid,x
    txa
    pha
    lda #1                       ; compare the ordering result to equal
    sta value
    lda #0
    sta value+1
    jsr append_generated_term
    pla
    tax
    jsr finish_statement_terms
    clc
    rts
.term:
    lda current_term
    pha
    jsr reserve_term
    jsr peek
    jsr record_constant_term_source
    jsr .arguments
    ldx #0
    jmp save_term
.arguments:
    ldy #16*8                    ; Array.ReadXB
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    jsr parse_comparison_string_operand
    lda string_operand_shape+1
    pha
    lda #array_string_compare_mode
    jsr append_string_operand
    jsr read_relation
    sta condition_kind
    jsr parse_comparison_string_operand
    lda #0
    jsr append_string_operand
    pla
    ora string_operand_shape+1
    bmi .borrowed
    lda #term_string_compare
    bne .finish
.borrowed:
    lda #term_string_reference_compare
.finish:
    jmp finish_string_operation
