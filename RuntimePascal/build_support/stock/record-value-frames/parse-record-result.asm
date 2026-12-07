; A value operand is either a Record lvalue or a nominal result call.
!zone parse_pascal_record_result
!if hosted = 0 {
!if * <> parse_pascal_record_result { !error "Pascal Record result entry moved" }
    lda expression_type
    cmp #typed_record_value_result
    beq +
!ifdef native_string_signature_rows {
    jmp bounded_actual_veneer
} else {
    jmp parse_saved_pointer_result
}
+   ldx active_body
    jsr record_result_identity
}
!if * <> parse_pascal_record_value { !error "Pascal Record value entry moved" }
    sta .expected+1
    jsr name
    jsr peek
    cmp #'('
    beq .routine
    jsr lookup_parameter
    bcc .value
    jsr lookup_routine_local
    bcc .value
    jsr lookup_unit_variable
    bcc .value
    jsr peek
    cmp #'.'
    beq .qualified
.routine:
    jsr lookup_routine
    bcc .call
    jsr lookup_imported_routine
    bcc .call
.value:
    lda .expected+1
    jmp parse_record_storage_value
.qualified:
    jsr qualified_tail
    jsr qualified_signature
    bcs .bad
.call:
    tax
    and #signature_type_mask
    bne .bad
    txa
    cmp #typed_body_marker
    bcc .bad
    jsr compile_header_descriptor
    txa
    and #$f0
    cmp #typed_record_value_result*16
    bne .bad
    sty record_result_call_row+1
    tya
    tax
    jsr record_result_identity
.expected:
    cmp #0
    bne .bad
    sta array_lower
    lda declaration_shapes+1,y
    sta array_lower+1
    jsr describe_frame_record
    tay
    ldx expression_depth
    beq .append
    clc
    adc #record_argument_ordinal-1
    adc compile_arg_words-1,x
    sta compile_arg_words-1,x
.append:
append_parsed_record_result_snapshot = *
    lda current_term
    pha
    tya
    pha
    lda aux
    pha
    jsr reserve_term
    lda expression_type
    pha
    lda #typed_record_value_result
    sta expression_type
    jsr record_result_call_child
    jmp save_record_result_term
.bad:
    jmp syntax_at_name
