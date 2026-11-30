!ifdef native_fixed_array_actuals {
; The child span uses the existing two-word argument lowering. The
; suffix replaces those words in place at Run time.
emit_fixed_array_actual:
    stx emit_term_index
    lda #2
    jsr emit_argument_span
!ifdef native_fixed_array_results {
    inx
    lda term_kind,x
    dex
    cmp #term_fixed_array_result_call
    beq .finish                 ; the result is already a private cell
}
    lda term_low,x
    pha
    lda term_high,x
    tax
    pla
    jsr emit_snapshot_array_actual
.finish:
    ldx emit_term_index
    lda argument_end,x
    tax
    lda #2
    sta emitted_args
    clc
    rts
}

; Emit the final step after the two source words are on the stack.
; A holds the inclusive element span low byte, X holds its high bit
; and the word flag in bit six, and Y is the usual Emit cursor.
!ifndef array_value_snapshot_entry { array_value_snapshot_entry = snapshot_array_actual }
emit_snapshot_array_actual:
    jsr emit_array_value_extent_inputs
    lda #<array_value_snapshot_entry
    ldx #>array_value_snapshot_entry
    jmp emit_array_value_target

emit_array_value_extent_inputs:
    pha
    lda #$a9                    ; LDA #span low
    jsr put
    pla
    jsr put
    lda #$a2                    ; LDX #span high
    jsr put
    txa
    and #1
    jsr put
    lda #$a0                    ; LDY #width
    jsr put
    txa
    and #$40
    jsr put
    lda #$20                    ; JSR the checked Run overlay entry
    jmp put

emit_array_value_target:
    jsr put
    txa
    jmp put
