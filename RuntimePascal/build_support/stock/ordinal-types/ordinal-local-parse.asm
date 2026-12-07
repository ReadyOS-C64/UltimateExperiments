; Defined types retain their descriptor in a Parse-only local shape
; slot. The local's initial bytes still live in the native frame row.
!macro ordinal_local_parse {
!zone read_ordinal_local_type
read_ordinal_local_type:
    lda #0
    sta ordinal_var_type
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .ordinary
    and #signature_type_mask
    sta variable_group_type
!ifdef ordinal_public_names {
    lda ordinal_decl_root
} else {
    lda ordinal_decl_refs,x
}
    sta ordinal_var_type
    sta array_lower
    ldy local_group_first
-   sta routine_local_record_first,y
    iny
    cpy routine_local_count
    bcc -
    tay
    lda ordinal_buffer-1,y
    beq +
    lda #var_string
+   ora variable_group_type
    ora #ordinal_local_storage
    rts
.ordinary:
    jmp compact_ordinal_native_reader

; Use only the original scalar stack slots. Record assignments and
; borrowed argument stores have their own distinct encoded targets.
!zone select_ordinal_local_assignment
select_ordinal_local_assignment:
    and #$ff-local_word_tag
    eor #local_stack_tag
    cmp #max_routine_locals
    bcs .ordinary
    tay
    lda routine_local_types,y
    and #ordinal_local_storage
    beq .ordinary
    lda #stmt_assign|stmt_boolean_atom
    sta statement_kind,x
    lda routine_local_record_first,y
    clc
    rts
.ordinary:
    sec
    rts
}

!macro ordinal_local_initialize {
parse_ordinal_local_initializer:
    jsr parse_ordinal_variable_initializer
    lda #0
    sta ordinal_var_type
    rts
}
