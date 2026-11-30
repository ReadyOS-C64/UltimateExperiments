; Return a constant ID in X. Name matching uses the scanner's folded bytes.
; Check the shared name table without restricting the declaration kind.
!zone lookup_named_declaration
lookup_named_declaration:
    lda declaration_count
    beq .missing
    ldy #0
    sty lookup_index
.next:
    sty scan_offset
    ldx #0
.compare:
    lda ident,x
    cmp declaration_names,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldx lookup_index
    clc
    rts
.skip:
    inc lookup_index
    lda lookup_index
    cmp declaration_count
    beq .missing
    lda scan_offset
    clc
    adc #8
    tay
    bne .next
.missing:
    sec
    rts

; Declarations borrow the usual expression stream and discard it after
; evaluation, so their terms do not count against any emitted body.
!zone parse_scalar_value
parse_scalar_value:
    lda literal_type
    sta expression_type
    lda term_count
    pha
    inc constant_expression
    jsr parse_expression
    pla
    pha
    jsr sum_constant_terms
    pla
    sta term_count
    dec constant_expression
    rts

; Products are already folded. Groups call this before becoming literal
; factors, leaving a sibling chain of signed additive literals.
!zone sum_constant_terms
sum_constant_terms:
    ldy #0
    sty value
    sty value+1
.next:
    tay
    tax
    lda value
    clc
    adc term_low,x
    sta value
    lda value+1
    adc term_high,x
    sta value+1
    lda term_next,y
    cmp term_count
    bne .next
    lda expression_type
    cmp #type_word
    beq .done
    lda #0
    sta value+1
.done:
    rts

read_constant:
    txa
    asl
    tax
    lda constant_values,x
    sta value
    lda constant_values+1,x
    sta value+1
    jmp check_literal_width

; Comparison lookahead treats a bare constant like a numeric literal.
; Keep the cursor on a miss, including parameters that shadow a constant.
!zone consume_constant_prefix
consume_constant_prefix:
    lda declaration_count
    beq .missing
    jsr folded
    jsr is_letter
    bcc .missing
    lda cursor
    pha
    lda source_read+2
    pha
    jsr name
    jsr lookup_constant
    bcs .restore
    jsr lookup_parameter
    bcc .restore
    jsr peek
    cmp #'.'
    beq .restore
    cmp #'('
    beq .restore
    pla
    pla
    clc
    rts
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
.missing:
    sec
    rts
