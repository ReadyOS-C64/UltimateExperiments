; Concatenation is associative. Flatten grouped operands while checking
; that every opening parenthesis is closed before the statement ends.
!zone string_assignment_delimiter
string_assignment_delimiter:
    jsr peek
    cmp #')'
    bne .operator
    ldx expression_depth
    beq .syntax
    dec expression_depth
    jsr bump
    jmp string_assignment_delimiter
.operator:
    cmp #'+'
    beq .done
    ldx expression_depth
    bne .syntax
.done:
    rts
.syntax:
    jmp syntax

; Store immutable operands in the same initializer as declared strings.
!zone parse_string_operand_literal
parse_string_operand_literal:
    lda array_next+1
    cmp #2
    bcs .limit
    sta string_operand_shape+1
    sta array_initializer_cursor+1
    lda array_next
    sta string_operand_shape
    sta array_initializer_cursor
    lda array_span
    ldy array_next+1
    beq .capacity
    lda array_next
    eor #$ff                     ; upper page bytes after the header
    cmp array_span
    bcc .capacity
    lda array_span
.capacity:
    sta array_span
    jsr read_string_literal
    sta string_operand_shape+2
    lda array_initializer_cursor
    sta array_next
    lda array_initializer_cursor+1
    sta array_next+1
    rts
.limit:
    jmp limit

; Consume a character or the closing apostrophe. A doubled apostrophe
; is one character. The caller has consumed the opening apostrophe.
!zone read_string_character
read_string_character:
    jsr read_char
    cmp #literal_quote
    bne .character
    jsr bump
    jsr read_char
    cmp #literal_quote
    bne .close
.character:
    cmp #0
    beq .invalid
    pha
    jsr bump
    pla
    clc
    rts
.close:
    sec
    rts
.invalid:
    jmp syntax
