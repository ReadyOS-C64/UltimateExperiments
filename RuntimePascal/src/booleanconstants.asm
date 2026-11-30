!zone try_boolean_literal
try_boolean_literal:
    jsr peek
    ora #$20
    cmp #'t'
    beq .true
    cmp #'f'
    bne .absent
    ldx #key_false-keywords
    jsr match_word_at_cursor
    bcs .absent
    lda #0
    rts
.true:
    ldx #key_true-keywords
    jsr match_word_at_cursor
    bcs .absent
    lda #1
    rts
.absent:
    sec
    rts

; Compile-time Boolean values accept literals and earlier constants.
!zone try_boolean_constant
try_boolean_constant:
    jsr try_boolean_literal
    bcc .done
    jsr folded
    jsr is_letter
    bcc .miss
    lda cursor
    pha
    lda source_read+2
    pha
    jsr name
    jsr lookup_constant
    bcs .rewind
    bpl .rewind
    txa
    asl
    tax
    lda constant_values,x
    tay
    pla
    pla
    tya
    clc
.done:
    rts
.rewind:
    pla
    sta source_read+2
    pla
    sta cursor
.miss:
    sec
    rts

; Return the declaration tag in Y and its contents in value.
!zone parse_declared_constant
parse_declared_constant:
    lda literal_type
    beq .inferred
    cmp #type_boolean
    bne .numeric
    jsr try_boolean_constant
    bcc .boolean
    jmp syntax
.inferred:
    jsr try_boolean_constant
    bcc .boolean
    lda #type_word
    sta literal_type
.numeric:
    jsr parse_scalar_value
    lda #0
    beq .save
.boolean:
    sta value
    lda #0
    sta value+1
    lda #constant_boolean
.save:
    tay
    rts
