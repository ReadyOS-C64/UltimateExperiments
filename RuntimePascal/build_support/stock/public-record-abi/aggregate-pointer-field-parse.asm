; The caret path has selected the field and retained the original
; pointer's ID. Pass the original handle and the checked field extent
; to the projection gate so it can check both before indexing.
!zone indexed_record_pointer_access
indexed_record_pointer_access:
    pha
    and #$7f
    bne .invalid
    lda expression_type
    pha
    lda subscript_promotion
    pha
    jsr enter_expression
    jsr append_aggregate_pointer_handle
    pla
    sta subscript_promotion
    pla
    sta expression_type
    pla
    ora record_selected_aggregate
    jmp finish_record_arena_index
.invalid:
    jmp syntax_at_name

!ifndef record_arena_compiler_ram {
    record_pointer_index_width:
        jsr read_record_pointer_field
        jmp record_index_comparison_width
}

!zone append_aggregate_pointer_handle
append_aggregate_pointer_handle:
    lda record_selected_aggregate
    pha
    lda array_lower+1
    pha
    lda array_lower
    pha
    lda array_span
    pha
    lda record_selected_aggregate
    jsr record_schema_aggregate_width
    bcc +
    jmp invalid_record_arena_projection
+   sec
    sbc #1
    ldx record_offset
    jsr append_record_pointer_projection
    pla
    sta array_span
    pla
    sta array_lower
    pla
    sta array_lower+1
    pla
    sta record_selected_aggregate
    rts

; A is the inclusive byte extent and X is the field's packed offset.
!zone append_record_pointer_projection
append_record_pointer_projection:
    sta .extent+1
    stx .offset+1
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldy #19*8                    ; the same projection gate as a Record row
    jsr reserve_array_key
    pha
    tya
    pha
    lda #0
    sta value
    lda #record_pointer_projection_mode
    sta value+1
    jsr array_literal_argument
    lda #0
    sta value
    lda #record_projection_bound
    sta value+1
    jsr array_literal_argument

.offset:
    lda #0
    pha
.extent:
    lda #0
    pha
    lda #0
    sta record_offset            ; pointer_handle_argument emits the root
    jsr pointer_handle_argument
    pla
    sta value+1
    pla
    sta record_offset
    sta value
    jsr array_literal_argument
    jmp seal_record_arena_projection
