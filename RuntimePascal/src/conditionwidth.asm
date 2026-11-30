; Return the first named scalar's declared width, or carry set.
!zone condition_scalar_type
condition_scalar_type:
    jsr folded
    jsr is_letter
    bcs +
    sec
    rts
+
    jsr name
    jsr peek
    cmp #'.'
    beq .qualified_width
    cmp #'('
    beq .call_width
    jsr lookup_parameter
    bcs .variable
    jsr reference_parameter_type
    bcc .known
.word:
    lda #type_word
    bne .known
.variable:
    jsr lookup_routine_local
    bcs +
    and #boolean_type_flag|signature_type_mask
    rts
+
    jsr lookup_unit_variable
    bcc .variable_found
    jsr lookup_constant
    bcs .call_width
    bpl .unknown
    lda #type_boolean
    bne .known
.variable_found:
    ldy var_kinds,x
    cpy #var_record_array|type_byte
    bne .known
    jmp record_array_condition_width
.call_width:
    jsr lookup_routine
    bcc .return_type
    jsr lookup_external
    bcs .used_width
    lda lookup_index
    jsr external_key_offset
    lda extern_keys+16,y
    bne .return_type
.used_width:
    jsr lookup_used_routine
    bcc .return_type
    jsr is_length_name
    beq .word
    bne .unknown
.qualified_width:
    jsr select_record_field
    bcc .known
    jsr qualified_tail
    jsr peek
    cmp #'('
    beq +
    jsr qualified_variable_type
    bcc .return_type
+
    jsr qualified_signature
    bcs .unknown
.return_type:
    and #(signature_type_mask|boolean_type_flag)
    cmp #type_procedure
    beq .unknown
.known:
    clc
    rts
.unknown:
    sec
    rts
