; This Parse overlay uses the Assembly packet aperture between Builds.
* = record_arena_compiler_ram
!zone compile_record_arena
    jmp .dispatch
    !if * <> record_arena_pointer_kind { !error "Record pointer scratch moved" }
    !byte 0,0
.dispatch:
    cmp #bounded_parse_record_row
    bcc .value
    bne .pointer
    ldx array_reference_id
    lda literal_type
    jmp record_array_or_field_access
.value:
    cmp #bounded_parse_record_field_copy
    bne +
    jmp record_field_copy_ram
+
    cmp #bounded_parse_record_formal_field
    bne +
    jmp select_record_formal_field
+   jmp select_record_result_field
.pointer:
    lda record_selected_aggregate
    beq .scalar
    jsr mark_record_run_use
    lda record_arena_pointer_mode
    jmp indexed_record_pointer_access
.scalar:
    ldy record_arena_pointer_mode
    lda record_arena_pointer_kind
    cpy #$80
    bcs .gate
    cpy #pointer_address_signature
    beq .reference
    jsr require_operand_type
    jmp .gate
.reference:
    jsr match_pointer_type
.gate:
    ora record_arena_pointer_mode
    jmp prepare_pointer_operand

record_scalar_array_access = record_array_access

; A selected row already has a nominal root. Recognize synthetic frame
; and pointer owners without treating their tags as unit variable indexes.
!if * > validate_arena_record_owner { !error "Record owner entry moved" }
!fill validate_arena_record_owner-*,0
!zone validate_arena_record_owner
    cpx #max_vars
    bcs .tagged
    lda var_kinds,x
    cmp #var_record|type_byte
    beq .valid
    cmp #var_record_array|type_byte
    beq .valid
    cmp #var_record_pointer
    beq .valid
    sec
    rts
.tagged:
    cpx #pointer_record_parameter_tag
    bcc .invalid
    cpx #local_stack_tag+max_routine_locals
    bcc .valid
    cpx #record_result_leaf_tag
    bcc .invalid
    cpx #record_result_leaf_tag+max_routine_locals
    bcc .valid
    cpx #record_formal_owner_tag
    bcc .invalid
    cpx #record_formal_owner_tag+parameter_kind_slots
    bcc .valid
.invalid:
    sec
    rts
.valid:
    clc
    rts

!if * > compile_scalar_frame_record_store { !error "Frame scalar store moved" }
!fill compile_scalar_frame_record_store-*,0
    jsr encode_local_target
    stx destination
    sta expression_type
    lda #stmt_assign
    jmp local_record_assignment_target

!if * <> append_checked_frame_record_index { !error "Record index spoke moved" }
!zone append_record_frame_index
    ldx array_reference_id
    cpx #record_formal_owner_tag
    bcc .address
    txa
    and #$1f
    tax
.address:
    lda #1
    jsr reference_parameter_argument
    lda actual_signature
    jsr mark_record_run_use
    and #signature_type_mask|4
    lsr
    ora #frame_record_index_bound
    ldy array_span
    jmp record_frame_bound_entry

!zone select_record_formal_field
select_record_formal_field:
    ldx array_reference_id
    jsr record_value_root
    pha
    lda array_reference_id
    ora #record_formal_owner_tag
    sta array_reference_id
    jsr select_record_path
    cmp #var_record|type_byte
    beq .aggregate
    sta .kind+1
    pla
    ldy record_offset
    jsr frame_record_ordinal
    txa
    clc
    adc array_reference_id
    and #$1f
    tax
.kind:
    lda #0
    rts
.aggregate:
    jmp syntax_at_name

!zone select_record_result_field
select_record_result_field:
    ldx active_body
    jsr record_result_identity
    sta array_lower
    lda declaration_shapes+1,y
    sta array_lower+1
    jsr describe_frame_record
    clc
    adc #record_result_leaf_tag-1
    sta .last+1
    asl
    asl
    asl
    asl
    ora #saved_result_frame
    ldx active_body
    ora body_local_counts,x
    sta body_local_counts,x
    ldx #record_result_leaf_tag
    stx array_reference_id
!if hosted {
    jsr select_scalar_record_path
} else {
    jsr resolve_record_field
}
    pha
    ldy record_offset
    lda aux
    jsr frame_record_ordinal
    txa
    eor #$ff
    sec
.last:
    adc #0
    tax
    pla
    rts
