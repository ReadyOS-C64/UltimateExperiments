!zone append_assignment_shape
append_assignment_shape:
    ldx destination
    bmi .borrowed
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcs .owned
    bit string_operand_shape+1
    bpl .owned
    lda #array_string_reference_copy
.owned:
    jmp append_string_shape
.borrowed:
    txa
    and #$7f
    tax
    lda #array_string_reference_copy
    jsr reference_parameter_argument
    lda destination
    and #$7f
    tax
    inx
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcs +
    lda #0
+   and #$7f                    ; OR the append phase into the captured capacity
    jmp reference_parameter_argument

; A supplies the operation bits for the base word.
append_string_operand:
    ldx string_operand_shape+1
    bmi append_string_parameter
    ora string_operand_shape+1
    sta value+1
    lda string_operand_shape
    sta value
    jsr array_literal_argument
    lda string_operand_shape+2
    sta value
    lda #0
    sta value+1
    jmp array_literal_argument

append_string_parameter:
    cmp #array_string_compare_mode
    bne +
    lda #array_string_reference_compare
+
    stx array_reference_id
    pha
    txa
    and #$7f
    tax
    pla
    jmp array_parameter_words
