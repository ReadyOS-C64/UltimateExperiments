; Parse a left-associative product. Each factor has its usual sibling link.
; The first factor's endpoint tells the emitter where addition can resume.
; Return the first non-product token to the enclosing sum.
!zone parse_product
parse_product:
    pha
    tax
    lda term_count
    pha
    txa
    jsr term
    jsr read_product_operator
    bcc .single
.factor:
    pha
    lda term_count
    pha
    lda #0
    jsr term
    pla
    tax
    pla
    ora term_flags,x
    sta term_flags,x
    jsr read_product_operator
    bcs .factor
    pla
    tax
    lda term_count
    sta term_products,x
    pla
    bpl .fold
    ora term_flags,x
    sta term_flags,x             ; apply the sign to the whole chain
    lda term_kind,x
    bne .fold
    lda #0                       ; undo the parser's literal negation
    sec
    sbc term_low,x
    sta term_low,x
    lda #0
    sbc term_high,x
    sta term_high,x
.fold:
    jsr fold_product_prefix
    jmp read_char
.single:
    tay
    pla
    pla
    tya
    rts

read_product_operator:
    jsr peek
    cmp #'*'
    bne .keywords
    jsr bump
    lda #0                      ; operator codes occupy bits 1 and 2
    sec
    rts
.keywords:
    tay
    ora #$20
    cmp #'d'
    beq .divide
    cmp #'m'
    bne .first_char
    ldx #key_mod-keywords
    jsr match_word_at_cursor
    bcs .rewound
    lda #4
    sec
    rts
.divide:
    ldx #key_div-keywords
    jsr match_word_at_cursor
    bcs .rewound
    lda #2
    sec
    rts
.rewound:
    jsr read_char
    clc
    rts
.first_char:
    tya
    clc
    rts

; Collapse the literal prefix in the parser's term stream. Reachability
; still sees all records. The sibling link skips the consumed literals.
!zone fold_product_prefix
fold_product_prefix:
    lda term_kind,x
    beq +
    rts
+
    stx fold_first
    lda term_low,x
    sta folded_product
    lda term_high,x
    sta folded_product+1
    txa
    sta fold_next
    jsr .advance
.next:
    lda fold_next
    cmp term_count
    beq .complete
    lda term_kind,x
    bne .store
    lda term_flags,x
    and #term_operator_mask
    beq .evaluate
    lda term_low,x
    ora term_high,x
    bne .evaluate
    lda constant_expression
    beq .store
    ldx fold_next
    lda term_source_lo,x
    sta cursor
    jsr term_page_of_x
    ora #>source
    sta source_read+2
    lda #err_divide_zero
    jmp abort
.evaluate:
    lda term_flags,x
    and #term_operator_mask
    lsr
    tay
    lda folded_product
    pha
    lda folded_product+1
    pha
    lda term_low,x
    pha
    lda term_high,x
    tax
    pla
    jsr scalar_operands
    sta folded_product
    lda expression_type
    cmp #type_word
    beq +
    ldx #0
+   stx folded_product+1
    jsr .advance
    jmp .next
.complete:
    ldx fold_first
    lda #0
    sta term_products,x
    lda term_flags,x
    bpl .store
    and #$ff-term_subtract
    sta term_flags,x
    lda #0
    sec
    sbc folded_product
    sta folded_product
    lda #0
    sbc folded_product+1
    sta folded_product+1
.store:
    ldx fold_first
    lda folded_product
    sta term_low,x
    lda folded_product+1
    sta term_high,x
    lda fold_next
    sta term_next,x
    rts
.advance:
    ldx fold_next
    lda term_next,x
    sta fold_next
    tax
    rts

folded_product: !word 0
fold_first: !byte 0
fold_next: !byte 0

; Keep the common call keys in their original workspace. Borrow the low
; execution pages only when the next packed record would hit the codec.
!zone prepare_call_key_space
prepare_call_key_space:
    lda call_write+2
    cmp #>compiler_key_ram
    bcc .done
    bne .overflow
    lda call_write+1
    cmp #<compiler_key_ram
    bne .done
    lda #>module_ram
    ldy #>((overflow_call_end+$ff) & $ff00)
    jsr park_execution_range
    lda #>overflow_call_names
    sta call_write+2
    rts
.overflow:
    lda call_write+1             ; the first matching offset in this extent is its end
    cmp #<overflow_call_end
    bne .done
    jmp limit
.done:
    rts

!zone parse_comparison
parse_comparison:
    lda body_type
    cmp #type_procedure
    beq .word
    cmp #type_boolean
    bne +
.word:
    lda #type_word
+   jsr infer_expression_type
    lda expression_type
    cmp #type_boolean
    bne +
    jmp syntax
+
    lda #stmt_eq
    jsr add_statement
    txa
    pha
    jsr parse_expression
    jsr read_relation
    sta condition_kind
    lda expression_type
    cmp #type_word
    bne +
    lda condition_kind
    ora #stmt_word
    sta condition_kind
+   pla
    tax
    lda condition_kind
    sta statement_kind,x
    lda term_count
    sta statement_mid,x
    txa
    pha
    jsr parse_expression
    pla
    tax
    lda term_count
    sta statement_end,x
    rts

; A is the default width. A leading scalar can override it.
infer_expression_type:
    sta expression_type
    jsr peek
    lda cursor
    pha
    lda source_read+2
    pha
    lda #0
    sta width_groups
    jsr width_prefix
    jsr literal_condition_left
    bcs +
    jsr condition_scalar_type
    bcs +
    sta expression_type
+   pla
    sta source_read+2
    pla
    sta cursor
    rts

