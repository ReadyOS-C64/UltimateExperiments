; The shape in A/X is shared by the reservation, hidden descriptor,
; and checked copy. The code cursor remains in Y throughout Emit.
!ifndef array_value_reserve_result_entry { array_value_reserve_result_entry = reserve_array_result }
!ifndef array_value_copy_result_entry { array_value_copy_result_entry = copy_array_result }
emit_array_result_reservation:
!ifdef native_fixed_array_admission {
    +emit_fixed_array_extent array_value_reserve_result_entry
} else {
    jsr emit_array_value_extent_inputs
    lda #<array_value_reserve_result_entry
    ldx #>array_value_reserve_result_entry
    jmp emit_array_value_target
}

emit_array_result_copy:
!ifdef native_fixed_array_admission {
    +emit_fixed_array_extent array_value_copy_result_entry
} else {
    jsr emit_array_value_extent_inputs
    lda #<array_value_copy_result_entry
    ldx #>array_value_copy_result_entry
    jmp emit_array_value_target
}

!ifdef native_fixed_array_results {
; A result statement emits the two hidden words and the two source
; words with the regular argument stack accounting.
!zone emit_fixed_array_result_write
emit_fixed_array_result_write:
    lda term_flags,x
    and #term_has_bounded_actual
    beq .copy
    txa
    pha
    lda #emit_string_checkpoint
    jsr emit_string_value_operation
    inc expression_stack
    inc expression_stack
    pla
    tax
    jsr .copy
    dec expression_stack
    dec expression_stack
    lda #emit_string_release
    jsr emit_string_value_operation
    ldx emit_term_index        ; .copy advanced the term, release only emits bytes
    clc
    rts
.copy:
    stx emit_term_index
    lda #4
    jsr emit_argument_span
    lda term_low,x
    pha
    lda term_high,x
    tax
    pla
    jsr emit_array_result_copy
    lda #type_procedure
    sta emit_type
    lda #4
    sta emitted_args
    jsr emit_call_cleanup
    clc                         ; the scoped Emit veneer reserves carry for errors
    jmp advance_term

; The containing statement or actual list owns the outer checkpoint.
; The result stays live when the explicit actuals are released.
!zone emit_fixed_array_result_call
emit_fixed_array_result_call:
    lda emit_type
    pha
    lda expression_stack
    pha
    lda outer_stack
    clc
    adc #6
    sta expression_stack
    lda term_high,x
    pha
    lda term_low,x
    pha
    inx
    stx emit_term_index
    jsr .shape
    jsr emit_array_result_reservation
    jsr .shape
    jsr emit_array_result_checkpoint_reference
    jsr emit_arguments
    inc emitted_args
    inc emitted_args
    clc
    lda #type_procedure
    sta emit_type
    txa
    pha
    lda #emit_string_skip_faulted_call
    jsr emit_string_value_operation
    pla
    tax
    jsr emit_call_target
    lda #emit_string_release
    jsr emit_string_value_operation
    tsx
    lda $0102,x
    tax
    pla
    jsr emit_array_result_reference
    pla                         ; discard the shape high byte
    pla
    sta expression_stack
    pla
    sta emit_type
    ldx emit_term_index        ; the call target advanced the term
    lda #2
    clc
    rts
.shape:
    tsx
    lda $0103,x
    pha
    lda $0104,x
    tax
    pla
    rts
}

; The raw CPU address is in A/X at Run time. The first form also
; retains that address below the hidden words for the inner checkpoint.
!zone emit_array_result_reference
emit_array_result_checkpoint_reference:
    pha
    lda #0
    beq .entry
emit_array_result_reference:
    pha
    lda #.reference-.code
.entry:
    sta .start+1
    pla
    sta .span+1
    txa
    and #$40
    ora #array_reference
    sta .page+1
    txa
    and #1
    ora #array_value_bound_tag
    sta .bound+1
.start:
    ldx #0
-   lda .code,x
    jsr put
    inx
    cpx #.end-.code
    bne -
    rts

.code:
    tay
    pha
    txa
    pha
    tya
.reference:
    pha
    txa
    and #$0f
.page:
    ora #0
    pha
.span:
    lda #0
    pha
.bound:
    lda #0
    pha
.end:
