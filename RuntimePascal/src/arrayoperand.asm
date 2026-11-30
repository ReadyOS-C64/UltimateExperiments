!zone named_variable_operand
named_variable_operand:
    ldy var_kinds,x
    cpy #var_record_array|type_byte
    bne +
    lda #0
    jmp record_array_access
+   jsr require_operand_type
    lda var_kinds,x
    and #(var_array|var_pointer)
    beq .scalar
    cmp #var_pointer
    bne array_read_operand
    jmp pointer_read_operand
.scalar:
    stx value
    lda #0
    sta value+1
    lda #term_variable
    rts

!zone array_read_operand
array_read_operand:
    lda var_kinds,x
    and #var_pointer|signature_type_mask
    cmp #var_pointer
    bcs .invalid
    ora #2*4
    jmp array_call
.invalid:
    jmp syntax
