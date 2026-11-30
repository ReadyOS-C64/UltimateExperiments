; Protect control variables by storage class while parsing a loop body.
!zone resolve_for_control
resolve_for_control:
    jsr lookup_routine_local
    bcs .unit
    cmp #type_word+1
    bcs .invalid
    tay
    lda local_for_controls
    and slot_bits,x
    bne .invalid
    tya
    jmp encode_local_target
.unit:
    jsr lookup_unit_variable
    bcs .invalid
    tay
    lda var_kinds,x
    and #(var_array|var_external|var_boolean|var_pointer)
    bne .invalid
    lda for_controls
    and slot_bits,x
    bne .invalid
    tya
    rts
.invalid:
    jmp syntax_at_name

!zone activate_for_control
activate_for_control:
    txa
    bmi .local
    lda slot_bits,x
    ora for_controls
    sta for_controls
    rts
.local:
    and #max_routine_locals-1
    tax
    lda slot_bits,x
    ora local_for_controls
    sta local_for_controls
    rts
