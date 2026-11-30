; Enter from the shared CPU-port veneer with the Emit term and cursor
; in X and Y. The normal Emit abort path returns to this scope first.
!zone bounded_scoped_emit
bounded_scoped_emit:
    lda emit_sp
    pha
    jsr .dispatch
    sta .result+1
    pla
    sta emit_sp
    bcc .result
    tax
.result:
    lda #0
    rts
.dispatch:
    txa
    tsx
    stx emit_sp
    tax
    lda term_kind,x
    cmp #term_bounded_string_copy
    bne +
    jmp emit_bounded_copy
+
    cmp #term_bounded_string_actual
!ifdef native_record_string_expressions {
    beq .actual
    cmp #term_record_string_actual
}
    bne +
.actual:
    jmp emit_bounded_actual
+
!ifdef native_record_string_expressions {
    cmp #term_record_string_source
    beq emit_bounded_result
}
!ifdef native_fixed_array_actuals {
    cmp #term_fixed_array_actual
    bne +
    jmp fixed_array_emit_actual_entry
+
}
!ifdef native_fixed_array_results {
    cmp #term_fixed_array_result_call
    bne +
    jmp fixed_array_emit_call_entry
+
    cmp #term_fixed_array_result_copy
    bne +
    jmp fixed_array_emit_write_entry
+
}
    cmp #term_bounded_string_result
    bne emit_bounded_call
    jmp emit_bounded_result

; A call with a pooled argument owns one checkpoint for all its actuals.
; An inner call gets its own checkpoint above the already emitted words.
emit_bounded_call:
    lda #object_string_value
    jsr require_control_version
    lda #emit_string_checkpoint
    jsr emit_string_value_operation
    inc expression_stack
    inc expression_stack
    jsr emit_arguments
    dec expression_stack
    dec expression_stack
    txa
    pha
    lda #emit_string_skip_faulted_call
    jsr emit_string_value_operation
    pla
    tax
    jsr emit_call_target
    txa
    pha
    lda #emit_string_release_word
    jsr emit_string_value_operation
    pla
    tax
    clc
    rts

; The parent owns the lifetime of the returned descriptor. Reserve its
; span before evaluating actuals and place the hidden words before them.
; Popping the second checkpoint cleans only the snapshots made by this
; call's actuals. The returned descriptor is then contiguous with any
; other arguments already on the stack.
!zone emit_bounded_result
emit_bounded_result:
    lda emit_type
    pha
    lda expression_stack
    pha
    clc
!ifdef native_record_string_expressions {
    lda term_kind,x
    cmp #term_bounded_string_result
    lda #6                     ; saved pool address and two hidden words
    bcs +
    lda #8                     ; saved pool address and three hidden words
+
    sta .stack+1
    lda #emit_string_result_arguments
    bcs +
    lda #emit_string_record_source_arguments
+
    sta .hidden+1
    clc
}
    lda outer_stack
.stack:
    adc #6
    sta expression_stack
    lda term_high,x
    pha
    lda term_low,x
    pha
    inx                        ; the ordinary typed call follows the result term
    stx emit_term_index
    tax
    lda #emit_string_reservation
    jsr emit_string_value_operation
    pla
    pha
    tax
.hidden:
    lda #emit_string_result_arguments
!ifdef native_record_string_expressions { pha }
    jsr emit_string_value_operation
    jsr emit_arguments
!ifdef native_record_string_expressions {
    pla
    cmp #emit_string_record_source_arguments
    lda #2
    adc emitted_args            ; carry adds the Record helper's third word
} else {
    lda emitted_args
    clc
    adc #2                     ; discard the hidden words with the explicit actuals
}
    sta emitted_args
    lda #type_procedure
    sta emit_type
    txa
    pha
    lda #emit_string_skip_faulted_call
    jsr emit_string_value_operation
    pla
    tax
    jsr emit_call_target
    stx .next+1
    lda #emit_string_release
    jsr emit_string_value_operation
    pla
    tax
    pla
    ora #emit_string_reference
    jsr emit_string_value_operation
    pla
    sta expression_stack
    pla
    sta emit_type
.next:
    ldx #0
    lda #2
    clc
    rts

!source "string-value-emit.asm"
