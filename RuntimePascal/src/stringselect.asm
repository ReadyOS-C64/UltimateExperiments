; Classify a whole string before reserving argument records. A scalar
; operand is rewound so ordinary byte-term parsing has its full name.
!zone parse_string_assignment_source
parse_string_assignment_source:
    cmp #literal_quote
    bne .name
    jsr parse_string_operand_literal
    clc
    rts
.name:
    ora #$20
    jsr is_letter
    bcc .character
    jsr name
    jsr peek
    cmp #'['
    beq .rewind
    cmp #'.'
    beq .rewind
    cmp #'('
    beq .rewind
    jsr lookup_string_target
    bcs .rewind
    jmp save_string_operand_shape
.rewind:
    jsr rewind_name
.character:
    sec
    rts
