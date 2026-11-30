* = record_string_expression_ram
    !if * <> try_record_string_operand { !error "Record string operand entry moved" }
    jmp parse_record_string_operand
    !if * <> parse_record_string_assignment { !error "Record string assignment entry moved" }
    jmp compile_record_string_assignment
    !if * <> probe_record_string_operand { !error "Record string probe entry moved" }
    jmp scan_record_string_operand

; Emit will snapshot this checked endpoint in the caller's string pool.
!zone parse_record_string_operand
parse_record_string_operand:
    jsr select_record_string_operand
    bcs .miss
    jsr mark_record_run_use
    jsr .snapshot
    jsr end_argument_at_x
    clc
.miss:
    rts
.snapshot:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    lda copy_bound+1
    pha
    jsr .copy
    pla
    sta value
    ldx #0
    stx value+1
    lda #term_record_string_source
    jmp save_term
.copy:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr append_saved_record_field_endpoint
    lda #1
    ldx current_term
    jsr set_term_arity
    jsr seal_bounded_copy_key
    ldx #0
    jmp save_term

; Parse a string assignment after consuming its left endpoint and :=.
!zone compile_record_string_assignment
compile_record_string_assignment:
    sty cursor
    stx source_read+2
    jsr mark_record_run_use
    lda #stmt_call
    jsr add_statement
    jsr mark_record_field_write
    txa
    pha
    jsr .term
    pla
    tax
    jsr finish_statement_terms
    lda #stmt_call
    ldx #0
    rts
.term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldx #0
    stx copy_side
    lda copy_bound
    pha
    sta value
    lda #record_row_projection_mode
    sta value+1
    jsr array_literal_argument
    ; The literal append leaves the low value intact for the source bound.
    lda #record_field_string_copy
    sta value+1
    jsr array_literal_argument
    jsr append_saved_record_field_endpoint
    pla
    jsr parse_bounded_value_term
    lda #term_record_string_actual
    sta term_kind,x
    jsr seal_bounded_copy_key
    lda #term_bounded_external|4
!if hosted {
    sta bounded_runtime_requested
}
    ldx #0
    jmp save_term

; A projected row may borrow the source cursor when it lowers its index.
append_saved_record_field_endpoint:
    lda cursor
    pha
    lda source_read+2
    pha
    jsr record_append_field_copy_endpoint
    pla
    sta source_read+2
    pla
    sta cursor
    rts

; The comparison lookahead returns A=1 for a whole Record string field.
!zone scan_record_string_operand
scan_record_string_operand:
    jsr folded
    jsr is_letter
    bcc .miss
    jsr name
    jsr peek
    jsr select_record_string_operand
    lda #1
    bcc .done
    jsr rewind_name
.miss:
    lda #0
    clc
.done:
    rts
