; Scalar owned, local and borrowed pointer operands already arrive here
; with the pointee type in A and the handle source encoded in X.
select_indexed_pointer_operand:
    stx array_reference_id
    pha
    jsr peek
    cmp #'['
    beq .indexed
    pla
    jmp pointer_operand+3        ; stock entry after STX array_reference_id
.indexed:
    pla
    jmp parse_indexed_pointer

; The statement parser sends any named bracket lvalue to the array path.
; Select an indexed pointer only after resolving the name in normal order.
select_indexed_pointer_store:
    jsr find_indexed_named_pointer
    bcs .array
!ifdef indexed_pointer_results {
    jmp pointer_store_term
} else {
    stx array_reference_id
    ora #$80
    tay
    lda current_term
    pha
    tya
    pha
    jsr reserve_term
    jsr record_term_source
    pla
    jsr parse_indexed_pointer
    ldx #0
    jmp save_term
}
.array:
    lda current_term
    jmp array_store_term+3

; Dispatch a bracketed var actual through the same checked capture path
; as a caret. Leave the bracket for the indexed argument parser.
select_indexed_var_argument:
    jsr peek
    cmp #'['
    bne .done
    jsr find_indexed_named_pointer
!ifdef indexed_pointer_results {
    lda #'['
    bcs .done
    lda #'^'
.done:
    rts
} else {
    bcc .pointer
    lda #'['
.done:
    rts
.pointer:
    lda #'^'
    rts
}

; An indexed scalar belongs to ordinary scalar comparison.
peek_indexed_pointer_comparison:
    jsr peek
    cmp #'['
    bne +
    lda #'^'
+   rts

!ifdef indexed_pointer_results {
!ifdef indexed_parse_argument_ram {
pointer_call_compare_entry:
    jmp classify_indexed_call_suffix
}
}

!zone find_indexed_named_pointer
find_indexed_named_pointer:
    jsr lookup_parameter
    bcs .local
    jsr pointer_parameter_type
    bcs .missing
    jsr mark_pointer_parameter
    bne .found
.local:
    jsr lookup_routine_local
    bcs .unit
    tay
    and #var_array|var_pointer
    cmp #var_pointer
    bne .missing
    tya
    jsr encode_frame_pointer
    bne .found
.unit:
    jsr lookup_unit_variable
!ifdef find_saved_scalar_pointer {
    bcc .unit_kind
    jmp find_saved_scalar_pointer
.unit_kind:
} else {
    bcs .missing
}
    lda var_kinds,x
    and #var_array|var_pointer
    cmp #var_pointer
    bne .missing
    lda var_kinds,x
    and #signature_type_mask
.found:
    clc
    rts
.missing:
    sec
    rts

!ifdef indexed_parse_argument_ram {
indexed_parse_dispatch_end = *
    !if * > branch_target { !error "indexed dispatch overlaps branch targets" }
    * = indexed_parse_argument_ram
}

!zone parse_indexed_pointer
parse_indexed_pointer:
    pha
    jsr .arguments
    pla
    bmi .write
    lda #term_pointer_read
    rts
.write:
    lda #term_pointer_write
    rts

.arguments:
!ifdef emit_pointer_mode_argument {
    ora #4*4
}
    sta actual_signature
!ifdef indexed_parse_argument_ram {
    ; A named scalar pointer has no Record field projection.
    lda #0
    sta record_offset
}
    jsr reserve_indexed_pointer_key
    tax
    tya
    pha
    txa
    pha
!ifdef emit_pointer_mode_argument {
    jsr emit_pointer_mode_argument
    jsr pointer_handle_argument
} else {
    lda actual_signature
    and #$81|array_pointer_check_flag
    eor #array_pointer_read|1
    bit array_reference_id
    bpl +
    ora #array_pointer_borrowed
+   sta value+1
    lda #0
    sta value
    jsr array_literal_argument
    lda array_reference_id
    bmi .borrowed
    cmp #pointer_frame_tag
    bcc +
    eor #pointer_frame_tag|local_stack_tag
+   jsr append_variable_term
    jsr single_term_argument
    jmp .index
.borrowed:
    and #$7f
    tax
    lda #0
    jsr reference_parameter_argument
}
.index:
!ifdef indexed_pointer_results {
    ; Scalar call results arrive with the suffix still pending. A caret
    ; uses the same checked gate with displacement zero.
    jsr peek
    cmp #'^'
    beq .caret
}
    lda actual_signature
    pha
    lda expression_type
    pha
    lda #type_word
    sta expression_type
    lda #'['
    jsr expect_char
    jsr argument_expression
    lda #']'
    jsr expect_char
    pla
    sta expression_type
    pla
!ifdef finish_pointer_arguments {
    sta actual_signature
    jmp finish_pointer_arguments
} else {
    pha
    bpl .empty
    and #signature_type_mask
    jsr parse_array_value
    jmp .finish
.empty:
    jsr record_zero_argument
.finish:
    pla
    and #pointer_address_signature|signature_type_mask
    cmp #pointer_address_signature
    bcc +
    lda #type_word
+   ora #4*4
    sta actual_signature
    ldx current_term
    lda term_count
    sta argument_end,x
    jmp finish_pointer_gate
}

!ifdef indexed_pointer_results {
.caret:
    jsr bump
    jsr record_zero_argument
    jmp finish_pointer_arguments
}

!zone reserve_indexed_pointer_key
reserve_indexed_pointer_key:
    ldx #15
-   lda .name,x
    sta import_name,x
    dex
    bpl -
    lda actual_signature
    and #pointer_address_signature|1
    cmp #type_byte
    bne +
    lda #'b'
    sta import_name+13
+   jmp reserve_call_key
.name: !text "array",0,0,0,"indexw",0,0

!ifdef indexed_pointer_results {
!ifdef indexed_parse_argument_ram {
classify_indexed_call_suffix:
    cmp #'^'
    beq .done
    cmp #'['
    beq .done
    clc
.done:
    rts
}
}
