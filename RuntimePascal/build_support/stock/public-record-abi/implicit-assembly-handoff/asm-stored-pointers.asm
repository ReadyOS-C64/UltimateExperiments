; Private handles use one-based arena pages and carry no DLL owner.
; The low key bit selects this form inside Emit. It is cleared when
; interning the ordinary Array.WriteXB import.
abi_owned_value_key = 18*8
abi_private_value_key = abi_owned_value_key+1

abi_stored_pointer_error:
    jmp abi_call_error

; A record alias has the same first field as its root. Only a record
; declaration can supply the nominal handle kind for this field table.
!zone abi_find_record_declaration
abi_find_record_declaration:
    sta .origin+1
    ldx #0
    ldy #0
.next:
    lda declaration_types,x
    cmp #var_record|type_byte
    bne .advance
.origin:
    lda #0
    cmp declaration_shapes,y
    beq .found
.advance:
    iny
    iny
    iny
    iny
    inx
    cpx #max_named_declarations
    bcc .next
    bcs abi_stored_pointer_error
.found:
    txa
    rts

!zone abi_pointer_decl_kind
abi_pointer_decl_kind:
    lda #<abi_scalar_types
    ldy #>abi_scalar_types
    ldx #4
    jsr abi_match_name
    bcs .named
    cpx #2
    lda #signature_pointer
    bcc .done
    ora #signature_pointer_word
.done:
    rts
.named:
    lda #<declaration_names
    ldy #>declaration_names
    ldx declaration_count
    jsr abi_match_name
    bcs abi_stored_pointer_error
    lda declaration_types,x
    cmp #var_record|type_byte
    bne abi_stored_pointer_error
    txa
    ora #abi_nominal_record
    rts

!zone abi_pointer_destination_kind
abi_pointer_destination_kind:
    lda var_kinds,x
    cmp #var_record_pointer
    beq abi_unit_record_pointer_kind
    jmp abi_owned_pointer_type

abi_unit_record_pointer_kind:
    txa
    pha
    lda array_origin_lo,x
    jsr abi_find_record_declaration
    ora #abi_nominal_record
    tay
    pla
    tax
    tya
    rts

!zone abi_find_stored_pointer_reference
abi_find_stored_pointer_reference:
    lda var_kinds,x
    cmp #var_record_pointer
    bne .other
    jsr abi_unit_record_pointer_kind
    jmp abi_classify_stored_pointer
.other:
    jmp abi_find_unit_reference

abi_classify_stored_pointer:
    cmp #abi_nominal_record
    bcc .ordinary
    ldy #1
    jsr abi_record_owned
    ora #abi_nominal_child-abi_nominal_record ; compare the declaration's shape
    rts
.ordinary:
    jmp abi_record_one_reference

; A nominal .setptr source must be an owned address with the same
; declared root as the destination. The caller checks its lifetime.
!zone abi_match_pointer_target
abi_match_pointer_target:
    ldx abi_source_reference
    cpx #abi_stored_field_reference
    beq .bad                     ; projected invocation handles cannot escape
    cpy #abi_nominal_record
    bcc .scalar
    cmp #abi_nominal_owned
    bcc .bad
    sty abi_call_reference
    jmp abi_match_owned_record
.scalar:
    sta .actual+1
.actual:
    cpy #0
    rts
.bad:
    lda #1
    rts

!zone abi_load_value_pointer
abi_load_value_pointer:
    lda abi_value_slot
    ldx abi_value_source_key
    cpx #abi_private_value_key
    bne .frame
abi_load_private_handle:
    cmp #local_stack_tag
    bcs .frame
    ldx #type_word
    stx emit_type
    ldy scratch_offset
    jsr load_variable_id
    sty scratch_offset
    rts
.frame:
    jmp abi_load_word

