; Lower packed Record actuals through the checked Array snapshot gate.
; The borrowed form uses a distinct DLL import for its captured owner.
* = asm_value_storage_ram
    jmp abi_value_match_argument
    jmp abi_pointer_decl_kind
    jmp abi_pointer_destination_kind
    jmp abi_match_pointer_target
    jmp abi_find_stored_pointer_reference
    jmp abi_classify_stored_pointer
    !source "asm-stored-pointers.asm"

abi_read_unit_pointer_value:
    stx abi_value_slot
    jsr abi_unit_record_pointer_kind
    bne abi_read_private_pointer_value

abi_read_local_pointer_value:
    txa
    ora #local_stack_tag
    sta abi_value_slot
    lda abi_local_types,x
    cmp #abi_nominal_record
    bcc abi_storage_error
abi_read_private_pointer_value:
    ldx #abi_private_value_key
    stx abi_value_source_key
    jmp abi_read_pointer_value

!zone abi_read_stored_value
abi_read_stored_value:
    jsr abi_find_local
    bcc abi_read_local_pointer_value
    jsr abi_find_variable
    bcs abi_storage_error
    stx abi_value_owner
    lda var_kinds,x
    cmp #var_record_pointer
    beq abi_read_unit_pointer_value
    cmp #var_record|type_byte
    beq .owned
    cmp #var_record_array|type_byte
    bne abi_storage_error
.owned:
    jsr load_asm_owned
    ldx abi_value_owner
    jsr abi_address_shape
    cmp #abi_nominal_child
    bcs .child
    cmp #abi_nominal_owned
    bcc abi_storage_error
    ldx abi_value_owner
    lda array_origin_lo,x
    jsr abi_find_record_declaration
.child:
    ldx #abi_owned_value_key
    stx abi_value_source_key
abi_describe_stored_value:
    and #15
    ora #abi_value_record
    pha
    jsr abi_value_leaf_count
    sta abi_value_words
    pla
    rts

abi_storage_error:
    jmp abi_call_error

!zone abi_read_borrowed_value
abi_read_borrowed_value:
    ldx #provider_snapshot_index*8 ; Array.SnapRec
    stx abi_value_source_key
abi_read_pointer_value:
    pha
    jsr asm_space
    cmp #'^'
    bne abi_storage_error
    jsr asm_step
    jsr asm_space
    cmp #'.'
    beq .child
    lda #0
    sta asm_projected_offset
    pla
    jmp .kind
.child:
    pla
    jsr abi_select_nominal_field
    cmp #abi_nominal_record
    bcc abi_storage_error
.kind:
    jmp abi_describe_stored_value

abi_select_nominal_field:
    and #15
    asl
    asl
    tax
    lda declaration_shapes,x
    sta array_lower
    lda declaration_shapes+1,x
    sta array_lower+1
    jmp asm_address_field

; Local and imported aliases of the same Record share their field
; rows. Prepared calls must keep X on their logical argument.
!zone abi_value_match_argument
abi_value_match_argument:
    cmp #abi_value_record
    bcc .reference
    cmp #abi_nominal_record
    bcs .reference
    and #15
    asl
    asl
    tay
    lda declaration_shapes,y
    pha
    lda abi_call_reference
    and #$f0
    cmp #abi_value_record
    bne .mismatch
    lda abi_call_reference
    and #15
    asl
    asl
    tay
    pla
    cmp declaration_shapes,y
    rts
.mismatch:
    pla
    lda #1
    rts
.reference:
    jmp abi_match_reference

!zone abi_push_stored_value
abi_push_stored_value:
!ifdef native_assembly_record_results {
    lda abi_value_words
    jsr abi_reserve_record_words
    lda abi_reserved_record_bytes
    ldx #array_record_copy
    jsr abi_emit_stack_record_reference
} else {
    jsr abi_storage_guard
    lda abi_value_words
    asl
    sta .bytes
    clc
    adc abi_depth
    cmp #65
    bcc +
    jmp abi_storage_error
+
    sta abi_depth
    ldy scratch_offset
    lda #$a2                     ; LDX #reservation bytes
    jsr put
    lda .bytes
    jsr put
    ldx #0
.reserve:
    lda .loop,x
    jsr put
    inx
    cpx #.end-.loop
    bne .reserve
    lda .bytes
    sta parameter_offset
    jsr emit_stack_address       ; A is the low byte of the first reserved word
    lda #$48
    jsr put
    sty scratch_offset
    lda #array_record_copy
    jsr abi_immediate
    lda #$48
    jsr asm_put
    jsr abi_add_word_depth
}
    lda #0
    ldy #record_snapshot_tag
    jsr abi_push_literal_word
    lda abi_value_source_key
    cmp #abi_owned_value_key
    bne .pointer
    lda abi_reference_slot
    and #$20
    bne .indexed
    lda abi_owned_address_lo
    ldy abi_owned_address_hi
    dey                          ; private pointer pages are one-based
    jsr abi_push_literal_word
    jmp .layout
.pointer:
    jsr abi_checked_value_handle
    lda abi_value_source_key
    cmp #abi_private_value_key
    beq .page_bias
    jsr abi_normalize_borrowed_value
    jmp .register
.indexed:
    jsr abi_capture_record_index
.page_bias:
    lda #$ca                     ; DEX, same page conversion at Run time
    jsr asm_put
.register:
    jsr abi_push_register_word
    jsr abi_add_word_depth
.layout:
    lda abi_value_words
    clc
    adc #frame_record_metadata+frame_record_unpack-1
    tay
    lda abi_value_mask
    jsr abi_push_literal_word
abi_emit_value_snapshot:
    lda abi_value_source_key
    and #$f8
    tay
    jsr make_array_key
    lda #4*4+type_byte
    sta import_name+16
    jsr abi_intern_current_key
    ldx #0
    ldy #0
    jsr abi_emit_jsr
    lda #4
!ifdef native_assembly_record_results {
    ldx #type_procedure           ; the snapshot and copy gates have no register result
} else {
    ldx #type_byte
}
    jmp abi_cleanup_words
!ifndef native_assembly_record_results {
.loop:
    !byte $a9,0,$48,$ca,$d0,$fc  ; LDA #0 / PHA / DEX / BNE PHA
.end:
.bytes: !byte 0
}

!ifdef native_assembly_record_results {
!zone abi_reserve_record_words
abi_reserve_record_words:
    pha
    jsr abi_storage_guard
    pla
    asl
    sta abi_reserved_record_bytes
    clc
    adc abi_depth
    cmp #65
    bcc +
    jmp abi_storage_error
+   sta abi_depth
    ldx #0
.emit:
    lda .reserve,x
    jsr asm_put
    inx
    cpx #.end-.reserve
    bne .emit
    rts
.reserve: !byte $a2               ; LDX #bytes
abi_reserved_record_bytes: !byte 0
    !byte $a9,0,$48,$ca,$d0,$fc  ; LDA #0 / PHA / DEX / BNE PHA
.end:

!zone abi_emit_stack_record_reference
abi_emit_stack_record_reference:
    stx .tag+1
    sta parameter_offset
    ldy scratch_offset
    jsr emit_stack_address
    sty scratch_offset
    lda #$48
    jsr asm_put
.tag:
    lda #0
    jsr abi_immediate
    lda #$48
    jsr asm_put
    jmp abi_add_word_depth
}

; Validate the owner and non-nil root with an ordinary borrowed read.
; Reload the handle for projection. Array.SnapRec checks the full extent.
!zone abi_checked_value_handle
abi_checked_value_handle:
    lda #0
    ldy #array_pointer_read
    ldx abi_value_source_key
    cpx #abi_private_value_key
    beq +
    ldy #array_pointer_read|array_pointer_borrowed
+
    jsr abi_push_literal_word
    jsr abi_push_literal_zero
    jsr abi_load_value_pointer
    jsr abi_push_register_word
    jsr abi_add_word_depth
    jsr abi_call_capture
    lda abi_value_source_key
    cmp #abi_private_value_key
    beq abi_project_private_value
    lda abi_value_slot
    ldx asm_projected_offset
    bne .child
    jmp abi_load_word
.child:
    jmp asm_value_projection

!zone abi_project_private_value
abi_project_private_value:
    jsr abi_load_value_pointer
abi_emit_private_projection:
    lda asm_projected_offset
    beq .done
    sta abi_private_projection_offset
    ldy scratch_offset
    ldx #0
.emit:
    lda abi_private_projection_start,x
    jsr put
    inx
    cpx #abi_private_projection_end-abi_private_projection_start
    bne .emit
    sty scratch_offset
.done:
    rts

; Check the stack before reservation. A failure returns through the
; routine's caller after discarding its locals and current temporary words.
!zone abi_storage_guard
abi_storage_guard:
    jsr abi_known_depth
    lda emit_local_count
    asl
    clc
    adc abi_depth
    bne .cleanup
    jmp abi_value_stack_guard
.cleanup:
    sta abi_storage_guard_discard
    ldx #0
    ldy #0
    lda #rel_stack_guard
    jsr abi_emit_jsr
    ldx #0
    ldy scratch_offset
.emit:
    lda abi_storage_guard_template,x
    jsr put
    inx
    cpx #abi_storage_guard_end-abi_storage_guard_template
    bne .emit
    sty scratch_offset
    rts
abi_value_source_key: !byte 0    ; zero for forwarded formals
abi_value_owner: !byte 0

!if * > asm_value_row_kind { !error "stored Record lowering crosses the row selector by ", *-asm_value_row_kind }
