; A projected private pointer uses the same invocation handle as a
; borrowed field. The marker belongs to Emit, not the signed ABI.
abi_stored_field_reference = $18
abi_stored_field_private = abi_stored_field_reference+1
!if abi_stored_field_reference < typed_argument_limit | abi_stored_field_private >= signature_array | (abi_stored_field_private & abi_checked_pointer) {
    !error "stored field marker overlaps a reference kind"
}

    jmp abi_dereference_stored_field
    jmp abi_address_stored_field
    jmp abi_load_stored_field
    jmp abi_stored_field_mode

!zone abi_dereference_stored_field
abi_dereference_stored_field:
    cmp #abi_nominal_child
    bcc .ordinary
    jsr abi_parse_stored_field
    jmp abi_component_var_kind
.ordinary:
    jmp abi_dereference_borrowed_or_scalar

!zone abi_address_stored_field
abi_address_stored_field:
    jsr abi_find_local
    bcs .unit
    ldy abi_local_types,x
    cpy #abi_nominal_record
    bcc .bad
    txa
    ora #$10                     ; private pointer in a routine local
    tax
    tya
    bne .pointer
.unit:
    jsr abi_find_owned_name
    lda var_kinds,x
    cmp #var_record_pointer
    beq .nominal
    jmp abi_address_shape
.nominal:
    jsr abi_unit_record_pointer_kind
.pointer:
    ldy #1
    jsr abi_record_owned
    jsr asm_space
    cmp #'^'
    bne .bad
    lda abi_source_reference
    jsr abi_parse_stored_field
    jmp abi_finish_selected_reference
.bad:
    jmp abi_bad_owned

abi_parse_stored_field:
    pha
    jsr asm_step                 ; caret
    pla
    jsr abi_select_nominal_field
    ldx #abi_stored_field_reference
    stx abi_source_reference
    rts

!zone abi_load_stored_field
abi_load_stored_field:
    lda abi_reference_slot
    ldx abi_source_reference
    cpx #abi_stored_field_private
    beq .private
    cpx #abi_stored_field_reference
    bne .ordinary
    ldx #signature_pointer
    stx abi_source_reference
    jsr abi_capture_owned_selected
    jmp abi_emit_captured_projection
.ordinary:
    jmp abi_capture_owned_selected
.private:
    and #$1f
    cmp #$10
    bcc +
    eor #$10|local_stack_tag
+   jsr abi_load_private_handle
    jmp abi_emit_private_projection

!zone abi_stored_field_mode
abi_stored_field_mode:
    ldx abi_source_reference
    cpx #abi_stored_field_reference
    bne .ordinary
    inc abi_source_reference
    eor #array_pointer_borrowed
    rts
.ordinary:
    ora abi_access_scalar_mode
    rts

!if * > asm_value_storage_ram { !error "stored field worker exceeds the signed root page by ", *-asm_value_storage_ram }
