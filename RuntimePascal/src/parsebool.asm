; A condition falls through on success. X returns the head of its
; failure chain. Pending statement targets contain indices plus one,
; with zero ending the chain.
!zone parse_condition
parse_condition:
    lda #0
    pha                          ; successful OR arms jump over later arms
.arm:
    jsr parse_conjunction
    txa
    pha
    +try_kw key_or
    bcs .finish
    pla
    sta condition_pending
    pla
    jsr add_condition_jump
    txa
    pha
    ldx condition_pending
    lda statement_count
    jsr patch_condition_chain
    jmp .arm
.finish:
    pla
    sta condition_pending
    pla
    tax
    lda statement_count
    jsr patch_condition_chain
    ldx condition_pending
    rts

!zone parse_conjunction
parse_conjunction:
    jsr parse_predicate
.next:
    txa
    pha
    +try_kw key_and
    bcs .done
    jsr parse_predicate
    pla                          ; earlier false exits follow the new chain
    jsr join_condition_chains
    jmp .next
.done:
    pla
    tax
    rts

!zone parse_predicate
parse_predicate:
    lda #0
    pha                          ; parity of leading NOTs
.prefix:
    jsr peek
    ora #$20
    cmp #'n'
    bne .atom
    ldx #key_not-keywords
    jsr match_word_at_cursor
    bcs .operand
    pla
    eor #1
    pha
    jmp .prefix
.operand:
    jsr peek
.atom:
    cmp #'('
    bne .comparison
    jsr boolean_group
    bcc .comparison
    jsr enter_expression
    jsr bump
    jsr parse_condition
    txa
    pha
    +punctuation ')'
    pla
    tax
    dec expression_depth
    jmp .negate
.comparison:
    jsr try_boolean_predicate
    bcc +
    jsr try_string_comparison
    bcc +
    jsr parse_comparison
+   lda #0
    sta statement_target,x
    inx
.negate:
    pla
    beq .done
    txa
    pha
    lda #0
    jsr add_condition_jump       ; old success jumps to the new false target
    txa
    tay
    pla
    tax
    tya
    pha
    lda statement_count
    jsr patch_condition_chain    ; old failure becomes success fallthrough
    pla
    tax
.done:
    rts

; A leading parenthesis encloses a condition if it contains a relation
; or starts with a Boolean operand after opening parentheses and NOTs.
!zone boolean_group
boolean_group:
    lda cursor
    pha
    lda source_read+2
    pha
    ldx #0
.scan:
    jsr read_char
    beq .scalar
    cmp #'('
    bne +
    inx
    txa
    pha
    jsr bump
.prefix:
    +try_kw key_not
    bcc .prefix
    jsr boolean_operand_type
    pla
    tax
    bcs .scan
    bcc .group
+   cmp #')'
    bne +
    dex
    beq .scalar
    bne .advance
+   cmp #literal_quote
    bne +
    txa
    pha
    jsr skip_string_literal
    pla
    tax
    jmp .peek
+   cmp #'='
    beq .group
    cmp #'<'
    beq .group
    cmp #'>'
    beq .group
.advance:
    jsr bump
.peek:
    jsr peek                     ; skip whitespace and comments
    jmp .scan
.scalar:
    clc
    bcc .restore
.group:
    sec
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
    rts

; Return 1 for a character token and 2 for empty or longer text.
!zone skip_string_literal
skip_string_literal:
    jsr bump
    ldx #0
.next:
    jsr read_string_character
    bcs .done
    cpx #2
    beq .next
    inx
    bne .next
.done:
    txa
    cmp #1
    beq +
    lda #2
+   rts
