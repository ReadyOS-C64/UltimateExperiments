; Try whole strings before scalar width inference. A one-character
; literal selects string semantics only beside a whole string.
!zone try_string_comparison
try_string_comparison:
    lda cursor
    pha
    lda source_read+2
    pha
    jsr .operand
    cmp #2
    beq .restore
    cmp #1
    bne .scalar
    jsr peek
    cmp #'<'
    bcc .scalar
    cmp #'>'+1
    bcs .scalar
    jsr read_relation
    jsr .operand
    cmp #2
    beq .restore
.scalar:
    clc
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
    bcc +
    jmp parse_string_comparison
+   jmp try_pointer_comparison
.operand:
    jsr peek
    cmp #literal_quote
    bne +
    jmp skip_string_literal
+   jsr folded
    jsr is_letter
    bcc .other
    jsr name
    jsr lookup_string_target
    bcs .other
    jsr peek
    cmp #'['
    beq .other
    lda #2
    rts
.other:
    lda #0
    rts
