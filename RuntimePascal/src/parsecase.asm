; Case state is indexed by syntactic nesting level. The arm match and
; label position are only needed until the arm's statement begins.
case_selectors = term_high+max_terms
case_labels = case_selectors+max_nesting+1
case_exits = case_labels+max_nesting+1
case_matches = case_exits+max_nesting+1
case_label_offset = case_matches+1
case_label_page = case_label_offset+1
!if case_label_page+1 > meta { !error "case state overlaps candidate metadata" }

!zone parse_case
parse_case:
    jsr enter_nesting
    lda #type_word
    jsr infer_expression_type
    lda expression_type
    cmp #type_boolean
    bne +
    jmp syntax
+
    ldx var_count
    cpx #max_vars
    bcc +
    jmp limit
+   inc var_count
    lda expression_type
    sta var_kinds,x
    ldy nesting
    txa
    sta case_selectors,y
    jsr parse_generated_assignment
    +kw key_of
    ldx nesting
    lda #0
    sta case_labels,x
    sta case_exits,x
    +try_kw key_else
    bcs .arm
    jmp .default
.arm:
    lda #0
    sta case_matches
.label:
    jsr peek
    lda cursor
    sta case_label_offset
    lda source_read+2
    sta case_label_page
    ldx nesting
    ldy case_selectors,x
    lda var_kinds,y
    sta literal_type
    cmp #type_word
    lda #stmt_ne
    bcc +
    ora #stmt_word
+   jsr add_statement
    txa
    pha
    tya
    jsr append_variable_term
    jsr parse_scalar_value
    jsr remember_case_label
    lda #term_literal
    jsr append_generated_term
    pla
    tax
    jsr finish_statement_terms
    sec
    sbc #1
    sta statement_mid,x
    lda case_matches
    sta statement_target,x
    inx
    stx case_matches
    jsr peek
    cmp #','
    bne .colon
    jsr bump
    jmp .label
.colon:
    +punctuation ':'
    ; A single label needs only a comparison with a miss edge. A list
    ; needs one hit edge per label and a shared miss jump over the arm.
    ldx case_matches
    dex
    lda statement_target,x
    bne .many_labels
    dec statement_kind,x        ; NE (hit edge) becomes EQ (miss edge)
    inx
    txa
    pha
    bne .body
.many_labels:
    lda #0
    jsr add_condition_jump
    txa
    pha
    ldx case_matches
    lda statement_count
    jsr patch_condition_chain
.body:
    jsr parse_statement
    ldx nesting
    lda case_exits,x
    jsr add_condition_jump
    txa
    ldy nesting
    sta case_exits,y
    pla
    tax
    lda statement_count
    jsr patch_condition_chain
    +try_kw key_end
    bcc .done
    +try_kw key_else
    bcc .default
    +punctuation ';'
    +try_kw key_end
    bcc .done
    +try_kw key_else
    bcc .default
    jmp .arm
.default:
    jsr parse_statement_sequence
.done:
    ldx nesting
    lda case_exits,x
    tax
    lda statement_count
    jsr patch_condition_chain
    dec nesting
    lda #stmt_assign
    rts

; A label is a literal, so its otherwise unused argument endpoint can
; link to the preceding label. A zero link terminates the local list.
!zone remember_case_label
remember_case_label:
    ldx nesting
    lda case_labels,x
.next:
    beq .add
    tax
    dex
    lda term_low,x
    cmp value
    bne .advance
    lda term_high,x
    cmp value+1
    beq .duplicate
.advance:
    lda argument_end,x
    jmp .next
.add:
    ldx nesting
    ldy term_count
    lda case_labels,x
    sta argument_end,y
    iny
    tya
    sta case_labels,x
    rts
.duplicate:
    lda case_label_offset
    sta cursor
    lda case_label_page
    sta source_read+2
    jmp syntax
