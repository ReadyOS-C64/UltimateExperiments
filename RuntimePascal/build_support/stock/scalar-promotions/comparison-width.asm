; Inspect an identifier in the shared expression probe. Return carry
; set for non-identifiers and remember any word-valued operand.
!zone note_ordinal_name
note_ordinal_name:
    jsr folded
    jsr is_letter
    bcc .missing
    jsr condition_scalar_type
    bcs .done
    cmp #type_word
    bne .done
    sta ordinal_width_hint
.done:
    clc
    rts
.missing:
    sec
    rts

!zone infer_comparison_width
infer_comparison_width:
    ; The shared probe skips actual arguments and array indices. Its
    ; word hint widens both operands before the parser folds products.
    jsr infer_expression_type
    lda ordinal_width_hint
    beq .done
    sta expression_type
.done:
    rts

ordinal_width_hint: !byte 0

