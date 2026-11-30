; Classify a declared variable independently of the borrowed frame words.
; Bit 7 selects a variable ID. Bit 6 marks explicit address syntax
; bit 5 means a checked index remains in the source, and bit 4 selects a frame local.
!zone abi_named_owned
abi_named_owned:
    jsr abi_match_nil
    bne .variable
    ldx #$ff
    ldy #1
    lda #abi_nil_kind
    jmp abi_record_owned
.variable:
    jsr abi_find_local
    bcs .unit
    ldy abi_local_types,x
    tya
    and #signature_pointer
    bne +
    jmp abi_bad_owned
+   txa
    ora #$10
    tax
    tya
    ldy #1
    bne abi_record_owned
.unit:
    jsr abi_find_owned_name
    lda var_kinds,x
    and #var_pointer|var_array
    cmp #var_pointer
    beq abi_owned_pointer_type
    jsr owned_reference_kind
    cmp #signature_array
    beq .aggregate
    cmp #signature_array|signature_array_word
    beq .aggregate
    cmp #signature_array|signature_string
    bne abi_bad_owned
.aggregate:
    ldy #2
    bne abi_record_owned

abi_address_owned:
    jsr abi_find_arg
    bcc abi_bad_owned
    jsr abi_find_local
    bcc abi_bad_owned
    jsr abi_find_owned_name
    lda var_kinds,x
    and #var_reu|var_external|var_boolean
    bne abi_bad_owned
    lda var_kinds,x
    and #var_record_array
    beq .scalar
    cmp #var_record
    beq .field
    cmp #var_record_array
    beq .row
    cmp #var_array
    bne abi_bad_owned
    jsr asm_space
    cmp #'['
    bne abi_bad_owned
    txa
    ora #$60
    tax
    bne abi_owned_pointer_type
.scalar:
    txa
    asl
    ora #1
    sta abi_owned_address_lo
    lda #0
    sta abi_owned_address_hi
    txa
    ora #$40
    tax
    bne abi_owned_pointer_type
.field:
    jmp abi_record_address
.row:
    jmp abi_begin_record_address

abi_owned_pointer_type:
    txa
    and #max_vars-1
    tay
    lda var_kinds,y
    and #type_word
    asl
    asl
    asl
    ora #signature_pointer
    ldy #1

abi_record_owned:
    sta abi_source_reference
    sty abi_source_reference_words
    pha
    txa
    ora #$80
    sta abi_reference_slot
    pla
    rts

abi_find_owned_name:
    jsr abi_find_variable
    bcs abi_bad_owned
    rts

abi_bad_owned:
    jmp abi_call_error

!zone abi_capture_owned
abi_capture_owned:
    lda abi_reference_slot
    cmp #$ff
    bne +
    lda #0
    tay
    jmp abi_emit_constant_handle
+   lda abi_source_reference_words
    cmp #2
    bne .pointer
    jsr abi_owned_slot
    lda #array_capture
    jsr abi_push_owned_mode
    jsr abi_push_literal_zero
    jsr abi_push_literal_zero
    jmp abi_call_capture
.pointer:
    ldy #array_pointer_capture
    lda #0
    jsr abi_push_literal_word
    jsr abi_push_literal_zero
    bit abi_reference_slot
    bvs .address
    lda abi_reference_slot
    and #$10
    bne .local
    jsr abi_owned_slot
    txa
    ldy scratch_offset
    ldx #type_word
    stx emit_type
    jsr load_variable_id
    sty scratch_offset
    jmp .push_handle
.local:
    lda abi_reference_slot
    and #$8f
    jsr abi_load_word
    jmp .push_handle
.address:
    lda abi_reference_slot
    and #$20
    bne .element
    lda abi_owned_address_lo
    ldy abi_owned_address_hi
    jsr abi_push_literal_word
    jmp abi_call_capture
.element:
    jsr abi_element_handle
.push_handle:
    jsr abi_push_register_word
    jsr abi_add_word_depth
    jmp abi_call_capture

abi_element_handle:
    lda abi_reference_slot
    and #$10
    beq +
    jmp abi_capture_record_index
+   jsr abi_owned_slot
    lda #array_element_address
    jsr abi_push_owned_mode
    jsr abi_push_owned_bound
abi_push_address_index:
    jsr asm_step                  ; consume the opening bracket
    jsr abi_read_scalar_operand
    jsr asm_space
    cmp #']'
    beq +
    jmp abi_bad_owned
+   jsr asm_step
    jmp abi_call_capture          ; returns the private logical handle

abi_push_owned_mode:
    pha
    lda array_base_hi,x
    and #1
    tay
    pla
    sta .mode+1
    lda var_kinds,x
    and #type_word
    asl
    asl
    asl
    asl
    asl
.mode:
    ora #0
    sty .base+1
.base:
    ora #0
    tay
    lda array_base_by_var,x
    jmp abi_push_literal_word

abi_push_owned_bound:
    jsr abi_owned_slot
    ldy array_span_hi,x
    lda abi_source_reference
    cmp #signature_array|signature_string
    bne +
    ldy #string_reference_bound
+   lda array_span_by_var,x
    jmp abi_push_literal_word

abi_owned_slot:
    lda abi_reference_slot
    and #max_vars-1
    tax
    rts

; Resolve a record field after the declarations are complete. The two
; field-table offsets and encoded width are the same as Pascal's.
!zone abi_record_address
abi_record_address:
    stx .owner
    jsr asm_space
    cmp #'.'
    bne .bad
    jsr asm_step
    jsr abi_read_name
    jsr abi_call_match_name
    ldx .owner
    lda array_origin_hi,x
    sta array_lower+1
    lda array_origin_lo,x
    tax
    jsr find_record_field
    bcs .bad
    lda record_names,x
    sta .field
    and #$7f
    ldx .owner
    clc
    adc array_base_by_var,x
    sta abi_owned_address_lo
    lda array_base_hi,x
    and #1
    adc #1
    sta abi_owned_address_hi
    txa
    ora #$40
    tax
    lda #signature_pointer
    bit .field
    bpl +
    ora #signature_pointer_word
+   ldy #1
    jmp abi_record_owned
.bad:
    jmp abi_bad_owned
.owner: !byte 0
.field: !byte 0
abi_owned_address_lo: !byte 0
abi_owned_address_hi: !byte 0
