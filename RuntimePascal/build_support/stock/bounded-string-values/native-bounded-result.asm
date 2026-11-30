; The caller pushes the hidden descriptor before its explicit arguments.
; Stack offset arithmetic is modulo 128 words, so these pseudo-ordinals
; address the two words before parameter zero. Named parameters retain
; their existing physical slots and frame offsets.
!if bounded_result_destination <> $fe { !error "Hidden string words must precede the explicit arguments" }
!if typed_bounded_string_result & signature_type_mask <> type_procedure {
    !error "The bounded result is returned through its hidden descriptor"
}

!zone parse_bounded_result_write
parse_bounded_result_write:
    ldx statement_count
    dex
    lda statement_kind,x
    cmp #stmt_result
    beq .copy
    cmp #stmt_saved_result
!ifdef native_fixed_array_results {
    beq +
    jmp syntax
+
} else {
    bne .bad
}
    lda #stmt_result
    sta statement_kind,x
    ldx active_body
    lda body_local_counts,x
    and #$ff-saved_result_frame
    sta body_local_counts,x
.copy:
!ifdef native_fixed_array_results {
    jmp fixed_array_parse_write_entry
}
copy_bounded_string_result = *
    lda destination
    pha
    lda string_assignment_mode
    pha
    lda bounded_string_groups
    pha
    lda #0
    sta bounded_string_groups
    jsr .copy_term
    pla
    sta bounded_string_groups
    pla
    sta string_assignment_mode
    pla
    sta destination
    clc
    rts
.copy_term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldx current_term
    lda #bounded_copy_sequence
    sta argument_end,x
    lda #bounded_result_destination
    sta destination
    lda #array_string_copy
    sta string_assignment_mode
.next:
    jsr .piece
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcc .complete
    cmp #array_string_concat_last
    bcc .next
.complete:
    lda #term_bounded_string_copy
    ldx #0
    jmp save_term
.piece:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr parse_bounded_source_words
    jsr finish_bounded_source_words
    jsr finish_bounded_copy_arguments
    lda #0
    tax
    lda #term_bounded_string_copy
    jmp save_term
!ifndef native_fixed_array_results {
.bad:
    jmp syntax
}

; A string-producing call contributes both source words to the outer
; provider. Its child remains an ordinary local call for reachability.
!zone parse_bounded_result_operand
parse_bounded_result_operand:
    jsr name
    jsr lookup_bounded_callable
    bcs .bad
parse_known_bounded_result_operand:
    tay
    lda term_count
    pha
    tya
    jsr .term
    pla
    tax
    jmp end_argument_at_x
.term:
    tay
    lda current_term
    pha
    tya
    pha
    jsr reserve_term
    jsr record_term_source
    pla
    jsr .arguments
    lda #term_bounded_string_result
    ldx #0
    jmp save_term
.arguments:
    cmp #typed_body_marker
    bcc .bad
    pha
    jsr compile_return_type
    cmp #typed_bounded_string_result
    bne .bad
    tya
    tax
    ldy #max_args
    jsr read_string_signature
    beq .bad
    tay
    pla
    tax
    tya
    pha
    lda expression_type
    pha
    lda #typed_bounded_string_result
    sta expression_type
    txa
    jsr .child
    pla
    sta expression_type
    pla
    sta value
    lda #0
    sta value+1
    rts
.child:
append_managed_result_call = *
    tay
    lda current_term
    pha
    tya
    pha
    jsr reserve_term
    jsr record_term_source
    pla
    cmp #typed_body_marker+4*max_bodies
    bcc .local
    jsr typed_call_known
    bne .save
.local:
    jsr parse_known_local_call
.save:
    ldx #0
    jmp save_term
.bad:
    jmp syntax_at_name


