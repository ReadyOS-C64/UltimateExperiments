; Keep the existing destination shape. The last word carries the phase
; marker because the character must be parsed before finding the delimiter.
parse_character_arguments:
    lda string_assignment_mode
    pha
    lda #array_string_copy
    sta string_assignment_mode
    lda #0
    sta string_operand_shape+1
    jsr append_assignment_shape
    pla
    sta string_assignment_mode
    lda #type_byte
    sta expression_type
    lda term_count
    pha
    lda #0
    jsr term
    pla
    tay
    jsr finish_array_argument
    jsr select_string_assignment_mode
    lda string_assignment_mode
    sta value
    lda #string_character_bound
    sta value+1
    jsr array_literal_argument
    jmp finish_string_arguments
