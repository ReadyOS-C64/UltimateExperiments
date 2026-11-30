; The legacy assignment parser has consumed := and the leading name.
; Keep its existing destination encoding. Rewind the source so the
; descriptor capture is free to use the scanner's identifier buffer.
!zone parse_fixed_array_result_assignment
parse_fixed_array_result_assignment:
    jsr rewind_name
    lda #stmt_call
    jsr add_statement
    txa
    pha
    jsr .term
    pla
    tax
    jsr finish_statement_terms
    lda #stmt_call
    clc
    rts
.term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldx destination
    bmi .frame
    jsr read_owned_fixed_array_kind
    jsr .set_target
    jsr append_owned_array_actual
    jmp .right
.frame:
    txa
    and #max_routine_locals-1
    tax
    lda local_group_type
    jsr read_frame_fixed_array_kind
    jsr .set_target
    ora #packed_frame_array_tag
    ldy #frame_array_bound
    jsr append_packed_shape
.right:
    lda term_count
    pha
    jsr parse_fixed_array_descriptor
    pla
    tax
    lda term_kind,x
    cmp #term_fixed_array_result_call
    bne .bad
    lda #term_fixed_array_result_copy
    jmp seal_fixed_array_span

.set_target:
    jsr capture_fixed_array_descriptor_shape
    bcs .bad
    ldy #3
-   lda fixed_array_descriptor_shape,y
    sta .target_shape,y
    dey
    bpl -
    lda #<.target_shape
    ldy #>.target_shape
    jsr set_fixed_array_expected
    jmp select_fixed_array_argument_width
.bad:
    jmp syntax_at_name
.target_shape: !fill 4,0
