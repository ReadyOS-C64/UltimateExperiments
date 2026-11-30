; Only assignment accepts a whole field here. Record value actuals
; still require a nominal root and use the original copy-path entry.
read_assignment_copy_path:
    ldx copy_side
    lda #0
    sta copy_field_kind,x
    lda #1
!ifdef record_field_copy_ram {
    jsr record_copy_path_mode
    bcc .return
    bne .return
    jsr peek
    cmp #'.'
    bne .variable
    jsr check_record_result_owner
    bcs .variable
    jsr select_record_result_field
    lda record_selected_aggregate
    beq .miss
    txa
    pha
    jsr peek
    tay
    pla
    cpy #'['
    beq .miss
    ldx copy_side
    sta copy_owner,x
    lda #record_copy_frame
    sta copy_kind,x
    jmp capture_copy_field_shape
.miss:
    lda #1                      ; the selected scalar or indexed name was consumed
    sec
.return:
    rts
.variable:
    jmp select_ordinary_field_endpoint
} else {
    jmp record_copy_path_mode
}

!zone stage_record_field_copy
stage_record_field_copy:
    jsr capture_copy_field_shape
    lda record_offset
    sta copy_offset,x
    lda copy_path_owner
    sta copy_owner,x
    lda copy_path_kind
    sta copy_kind,x
    bne .done
    ldy record_offset
    lda record_copy_root_widths
    jsr frame_record_ordinal
    txa
    ldx copy_side
    clc
    adc copy_owner,x
    sta copy_owner,x
.done:
    clc
    rts

capture_copy_field_shape:
    ldx copy_side
    lda record_selected_aggregate
    sta copy_field_kind,x
!ifdef record_field_copy_ram {
    jsr capture_record_copy_origin
} else {
    lda array_lower
    sta copy_widths,x
    lda array_lower+1
    sta copy_type,x
}
    lda record_selected_aggregate
    jsr record_schema_aggregate_width
    bcs invalid_field_assignment
    sbc #0
    ldx copy_side
    sta copy_bound,x
    clc
    rts

!zone finish_record_field_assignment
finish_record_field_assignment:
    lda copy_field_kind
    cmp copy_field_kind+1
    bne invalid_field_assignment
    ldy #record_field_string_copy
    cmp #record_schema_field_string
    beq .emit
    lda copy_bound
    cmp copy_bound+1
    bne invalid_field_assignment
    lda copy_widths
    cmp copy_widths+1
    bne invalid_field_assignment
    lda copy_type
    cmp copy_type+1
    bne invalid_field_assignment
    ldy #record_field_array_copy
    bne .emit
invalid_field_assignment:
    jmp syntax_at_name
.emit:
    sty .tag+1
!ifdef record_field_copy_ram {
    jsr mark_record_run_use
}
    lda cursor
    pha
    lda source_read+2
    pha
    lda #stmt_call
    jsr add_statement
    txa
    pha
    jsr .term
    pla
    tax
    jsr finish_statement_terms
!ifdef stmt_record_field_write {
    jsr mark_record_field_write
}
    pla
    sta source_read+2
    pla
    sta cursor
    lda #stmt_call
    clc
    rts
.term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldy #18*8                    ; Array.WriteXB
    jsr reserve_array_key
    pha
    tya
    pha
    lda #record_row_projection_mode
    sta value+1
    lda copy_bound
    sta value
    jsr array_literal_argument
.tag:
    lda #0
    sta value+1
    lda copy_bound+1
    sta value
    jsr array_literal_argument
    lda #0
    sta copy_side
    jsr append_record_field_copy_endpoint
    inc copy_side
    jsr append_record_field_copy_endpoint
    lda #4*4+type_byte
    sta actual_signature
    lda #4
    ldx current_term
    jsr set_term_arity
    pla
    sta value+1
    pla
    sta value
    jsr seal_reserved_call
    ldx #0
    jmp save_term

!zone append_record_field_copy_endpoint
append_record_field_copy_endpoint:
    ldx copy_side
    lda copy_kind,x
!ifdef record_field_copy_ram {
    bmi .ordinary
}
    beq .frame
    cmp #record_copy_unit
    beq .unit
    cmp #record_copy_row
!ifdef record_field_copy_ram {
    bne +
    jmp append_record_field_copy_row
+
} else {
    beq append_record_field_copy_row
}
    ldy copy_owner,x
    cpy #local_stack_tag
    bcc +
    tya
    eor #local_stack_tag|pointer_frame_tag
    tay
+   sty array_reference_id
    lda copy_bound,x
    ldy copy_offset,x
    pha
    tya
    tax
    pla
    jmp append_record_pointer_projection
!ifdef record_field_copy_ram {
.ordinary:
    cmp #record_copy_ordinary_unit
    beq .unit
    ldy copy_owner,x
    ldx routine_local_packed_base,y
    jmp .reference
}
.frame:
    lda copy_owner,x
    tax
    lda #1
.reference:
    jmp reference_parameter_argument
.unit:
    ldy copy_owner,x
    lda array_base_by_var,y
    clc
    adc copy_offset,x
    sta value
    lda array_base_hi,y
    and #1
    adc #0
    sta value+1
    jmp array_literal_argument

!ifndef record_field_copy_ram { copy_accept_whole_field: !byte 0 }
!ifndef record_field_copy_ram { copy_field_kind: !word 0 }
