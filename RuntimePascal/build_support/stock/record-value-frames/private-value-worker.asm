; VICE integration trial for private Pascal Record value arguments.
; The editor/compiler/Run ABI still uses the installed scalar instructions.
typed_argument_record_value = typed_argument_record_pointer+1
record_argument_target = $20
!ifdef record_arena_compiler_ram {
    !if record_formal_owner_tag <> (local_stack_tag|record_argument_target) {
        !error "Record value argument tag differs from the indexed field selector"
    }
    !if parameter_kind_slots > $20 { !error "Record value argument index crosses its tag" }
}
!ifndef record_value_worker_ram { record_value_worker_ram = $6000 }
!ifndef record_value_pass { record_value_pass = 0 }
!ifndef parameter_kind_slots { parameter_kind_slots = 2*max_args }
!ifndef record_packed_arguments { record_packed_arguments = 0 }
!ifndef record_argument_ordinal { record_argument_ordinal = 8 }
record_actual_side = record_packed_arguments

!ifdef parameter_kind_scratch {
    record_value_group_words = parameter_kind_scratch
    record_value_field_kind = parameter_kind_scratch+1
}

* = record_value_worker_ram

!if record_value_pass <> 2 {
declare_record_value_parameter:
    bit header_by_value
    bmi .value
!if hosted {
    jmp declaration_parameter_kind
} else {
    jmp declare_reference_type
}
.value:
!ifdef native_string_header_stock {
    jsr read_bounded_routine_parameters
} else ifdef bounded_routine_type_reader {
    jsr read_routine_value_type
} else {
    jsr pointer_named_kind
}
    cmp #var_record_pointer
    bne +
    jmp record_value_canonical
+   cmp #var_record|type_byte
    beq +
!if hosted {
    jmp by_value_parameter_kind
} else {
    jmp original_by_value_parameter_kind
}
+   jsr record_value_canonical
    jsr describe_frame_record
    sta record_value_group_words
    lda #typed_argument_record_value
    rts

!zone note_record_value_parameter
note_record_value_parameter:
!ifndef parameter_kind_scratch {
    cpx #parameter_kind_slots
    bcs .limit
}
    cmp #typed_argument_record_value
    beq .record
    jmp note_record_parameter
.record:
    lda #typed_argument_record_pointer
    jsr note_record_parameter     ; store the nominal root in its call-order row
    inc parameter_kinds,x
    inc declared_array            ; the common path tests only for a nonzero marker
    txa
    clc
    adc record_value_group_words
    sbc #0                       ; carry is clear. The common path adds the first word.
    sta declaration_arity
    lda #typed_argument_record_value
    rts
!ifndef parameter_kind_scratch {
.limit:
    jmp limit
}

!ifndef parameter_kind_scratch { record_value_group_words: !byte 0 }

!zone record_value_public_signature
!ifdef native_pascal_record_results {
record_value_export_signature = save_record_parameters
!if hosted {
record_value_alias_signature = save_record_alias
} else {
record_value_alias_signature = save_standalone_record_alias
}
} else {
record_value_export_signature:
!ifndef public_record_value_abi {
    jsr reject_public_record_value
}
    jmp save_record_parameters
record_value_alias_signature:
!ifndef public_record_value_abi {
    jsr reject_public_record_value
}
!if hosted {
    jmp save_record_alias
} else {
    jmp save_standalone_record_alias
}

!ifndef public_record_value_abi {
reject_public_record_value:
    lda header_descriptor
    pha
    and #15
    cmp #typed_argument_record_value
    beq .invalid
    pla
    and #$f0
    cmp #typed_argument_record_value*16
    beq .invalid
    lda header_descriptor+1
    and #15
    cmp #typed_argument_record_value
    beq .invalid
    rts
.invalid:
    jmp syntax_at_name
}
}

!ifdef public_record_value_abi {
clear_record_call_term:
    sta term_kind,y
    sta term_attributes,y
    rts

; A typed call owns its provisional kind until the term is saved.
save_record_call_kind:
    cmp #term_external
    bne .store
    lda term_kind,x
    bmi .store
    lda #term_external
.store:
    sta term_kind,x
    rts

set_record_call_arity:
    and #record_argument_ordinal-1
    ldx current_term
    cmp #term_arity_mask+1
    bcc .arity
    ora #$80
    sta term_kind,x
.arity:
    jmp set_term_arity
}

is_record_value_parameter:
    lda parameter_kinds,x
    and #15
    cmp #typed_argument_record_value
    rts

; Recover the nominal root and its flattened frame width mask.
record_value_root:
    stx array_reference_id
    jsr mark_record_parameter
    jsr record_parameter_shape
    jsr describe_frame_record
    txa
    rts

!ifdef parameter_kind_scratch {
    !if hosted & (record_packed_arguments = 0) { !source "record-frame-guard.asm" }
}

; Convert a packed leaf offset to the corresponding ordinary argument slot.
!zone record_value_field
record_value_field:
!ifdef record_arena_compiler_ram {
    stx array_reference_id
    clc
    lda #bounded_parse_record_formal_field
    jmp bounded_actual_veneer
} else {
    jsr record_value_root
    pha
    jsr select_record_path
    cmp #var_record|type_byte
    beq .aggregate
    sta record_value_field_kind
    pla
    ldy record_offset
    jsr frame_record_ordinal
    txa
    clc
    adc array_reference_id
    tax
    lda record_value_field_kind
    clc
    rts
.aggregate:
    jmp syntax_at_name
}

!ifndef parameter_kind_scratch { record_value_field_kind: !byte 0 }

record_value_operand:
    jsr is_record_value_parameter
    beq +
    jmp record_parameter_operand
+   jsr record_value_field
read_record_value_word:
!ifdef record_arena_compiler_ram {
    ldy record_selected_aggregate
    bne .indexed
}
    jsr require_operand_type
    stx value
    lda #0
    sta value+1
    lda #term_parameter
    rts
!ifdef record_arena_compiler_ram {
.indexed:
    pha
    txa
    ora #local_stack_tag|record_argument_target
    tax
    pla
    jmp read_scoped_record_value
}

record_value_width:
    jsr is_record_value_parameter
    beq record_value_field
    jmp record_parameter_width

!zone read_selected_record_value
read_selected_record_value:
    pha
    txa
    and #record_argument_target
!ifdef record_arena_compiler_ram {
    beq .selected
    ldy record_selected_aggregate
    beq .parameter
.selected:
} else {
    bne .parameter
}
    pla
!ifdef record_frame_compiler_ram {
read_scoped_record_value:
    stx array_reference_id
    sta literal_type
    lda #bounded_parse_frame_record_read
    jmp bounded_actual_veneer
} else {
    cpx #local_stack_tag
    bcc .unit
    jsr require_operand_type
    jmp stack_local_term
.unit:
    jmp record_read_operand
}
.parameter:
    txa
    and #$1f
    tax
    pla
    jmp read_record_value_word

!zone record_value_marked_select
record_value_marked_select:
    jsr lookup_parameter
    bcs .other
    jsr is_record_value_parameter
    bne .other
    jsr record_value_field
    pha
    txa
    ora #local_stack_tag|record_argument_target
    tax
    pla
    clc
    rts
.other:
    jsr lookup_frame_record
    bcc .unit
    jmp resolve_stack_record_field
.unit:
!ifdef native_record_result_fields {
    jmp select_result_or_unit_record
} else {
    jmp select_record_field
}
}

!if record_value_pass <> 1 {
!ifdef native_pascal_record_results {
    !if hosted { !source "record-local-assignment-emit.asm" }
} else {
    !source "record-local-assignment-emit.asm"
}

!if (hosted = 0) | (record_packed_arguments = 0) { !source "record-call-arity.asm" }

!ifdef parameter_kind_scratch {
!if hosted = 0 {
    !source "record-argument-dispatch.asm"
emit_record_argument_span:
    !source "record-argument-span.asm"
    !if record_packed_arguments { !source "record-packed-argument-emit.asm" }
}
!zone emit_record_argument_span_bytes
emit_record_argument_span_bytes:
    jsr put
    txa
    pha
    ldx #0
.next:
    lda .template,x
    jsr put
    inx
    cpx #.end-.template
    bne .next
    pla
    tax
    lda term_high,x
    inx
    sec
    rts
.template:
    ; Start at the high byte. Push the low byte first. Keep X within
    ; page one even when the hardware stack index wraps.
    !byte $e8,$bd,$00,$01,$48    ; INX / LDA $0100,X / PHA
    !byte $ca,$bd,$00,$01,$48    ; DEX / LDA $0100,X / PHA
    !byte $ca,$ca,$88,$d0,$f1    ; DEX / DEX / DEY / BNE .template
.end:
}
}

!if record_value_pass <> 2 {
!if record_packed_arguments {
; An index expression can itself take a Record value. Retain both
; enclosing copy endpoints across the indexing parser.
!zone lower_record_copy_address
lower_record_copy_address:
    ldx #record_copy_scratch_last-copy_side
.save:
    lda copy_side,x
    pha
    dex
    bpl .save
    jsr record_copy_address
    ldx #0
.restore:
    pla
    sta copy_side,x
    inx
    cpx #record_copy_scratch_last-copy_side+1
    bne .restore
    rts

parse_record_copy_subscript:
    lda record_copy_row_offset
    pha
    jsr parse_record_subscript
    pla
    sta record_copy_row_offset
    rts
}

!zone select_record_value_argument
select_record_value_argument:
    cmp #typed_argument_record_pointer
    bne +
    jmp compile_record_argument
+   cmp #typed_argument_record_value
    beq .value
!if hosted {
    sta parser_scratch_end
!ifdef readyos_scalar_reference {
    jmp readyos_scalar_reference
} else {
    jmp compile_reference_argument+3
}
} else {
    jmp compile_reference_argument
}
.value:
    tsx
    lda $0103,x
    lsr
    lsr
    sec
    sbc #typed_body_marker/4
    tay
!ifndef public_record_value_abi {
    cpy m_exports
    bcc .invalid
}
!ifdef public_record_value_abi {
    cpy #max_bodies+max_imports
} else {
    cpy body_count
}
    bcs .invalid
    ldx expression_depth
    lda compile_arg_words-1,x
    and #record_argument_ordinal*3
    cmp #record_argument_ordinal*2
    bcc .low
    lda body_record_high,y
    bcs .root
.low:
    cmp #record_argument_ordinal
    lda body_record_low,y
    bcc .root
    lsr
    lsr
    lsr
    lsr
.root:
    and #15
    asl
    asl
    tay
    lda declaration_shapes,y
!ifdef native_pascal_record_results {
    jmp parse_pascal_record_value
parse_record_storage_value:
}
    pha
    lda #record_actual_side
    sta copy_side
!ifndef native_pascal_record_results {
    jsr name
    jsr lookup_parameter
    bcs .local_actual
    jsr is_record_value_parameter
    beq .argument_actual
.local_actual:
}
    jsr read_copy_path
    bcs .invalid
    lda copy_kind+record_actual_side
!if record_packed_arguments {
    beq .same_type
} else {
    lsr                          ; zero or one identifies a frame or unit
    bne .invalid
    bcc .same_type
}
    jsr describe_frame_record
    sta copy_bound
    stx copy_widths
!if record_packed_arguments {
    lda #record_copy_frame
    sta copy_kind
    sta copy_owner
}
!ifdef native_pascal_record_results {
    beq .same_type
} else {
    jmp .same_type
}
.invalid:
    jmp syntax_at_name
!ifndef native_pascal_record_results {
.argument_actual:
    jsr record_value_root
    pha
    jsr select_record_path
    cmp #var_record|type_byte
    bne .invalid
    lda array_lower
    sta copy_type+record_actual_side
    jsr describe_frame_record
    sta copy_bound+record_actual_side
    pla
    ldy record_offset
    jsr frame_record_ordinal
    txa
    clc
    adc array_reference_id
    sta copy_owner+record_actual_side
    lda #record_copy_frame
    sta copy_kind+record_actual_side
}
.same_type:
    pla
    cmp copy_type+record_actual_side
    bne .invalid

    ldx expression_depth
!ifdef native_pascal_record_results {
    beq .emit_value              ; a top-level result owns no call-argument frame
}
!ifdef public_record_value_abi {
    lda copy_bound+record_actual_side
    !if record_packed_arguments {
        ldy copy_kind+record_actual_side
        beq +
        lda copy_bound
+
    }
    clc
    adc #record_argument_ordinal-1
    adc compile_arg_words-1,x
} else {
    lda compile_arg_words-1,x
    clc
    adc #record_argument_ordinal
}
    sta compile_arg_words-1,x
.emit_value:
!ifdef parameter_kind_scratch {
    lda copy_kind+record_actual_side
!if record_packed_arguments {
    bne .packed
} else {
    bne .leaf
}
    ldx copy_owner+record_actual_side
    lda copy_bound+record_actual_side
    jsr reference_parameter_argument
    lda #term_record_argument_span
    sta term_kind,x
!ifdef native_pascal_record_results {
    lda aux                      ; describe_frame_record leaves the byte/word mask
    sta term_products,x          ; span lowering owns this lane
}
    rts
!if record_packed_arguments {
.packed:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    lda copy_bound
    pha
    lda cursor
    pha
    lda source_read+2
    pha
    jsr record_copy_term
    pla
    sta source_read+2
    pla
    sta cursor
    pla
    ora #$80
    sta value+1
    lda #term_record_argument_span
    ldx #0
    jmp save_term
} else {
.leaf:
    jsr append_unit_record_leaf
    dec copy_bound
    bne .leaf
    rts
}
} else {
.leaf:
    lda copy_kind
    beq .frame_leaf
    jsr append_unit_record_leaf
    jmp .next
.frame_leaf:
    ldx copy_owner
    lda #0
    jsr reference_parameter_argument
    inc copy_owner
.next:
    dec copy_bound
    bne .leaf
    rts
}
!if record_packed_arguments = 0 {
; Evaluate each packed leaf with the existing checked unit Record read.
!zone append_unit_record_leaf
append_unit_record_leaf:
    lda term_count
    pha
    jsr .term
    pla
    tax
    jmp end_argument_at_x
.term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    lda copy_owner
    sta array_reference_id
    lda copy_offset
    sta record_offset
    lsr copy_widths
    lda #type_byte
    bcc +
    lda #type_word
+   sta expression_type
    pha
    jsr record_read_operand
    tay
    pla
    clc
    adc copy_offset
    sta copy_offset
    lda expression_type
    ldx #argument_byte
    cmp #type_byte
    beq +
    ldx #0
+   tya
    jmp save_term
}
}

!ifdef parameter_kind_scratch {
    ; Standalone replaces the Parse worker's prefix before Emit.
    !if (hosted = 0) & (record_value_pass = 2) { !source "record-frame-guard.asm" }
}

!ifdef native_pascal_record_results {
    !if record_value_pass = 1 { !source "record-copy-frame.asm" }
    !if hosted & (record_value_pass = 1) {
parse_pascal_record_result:
        lda expression_type
        cmp #typed_record_value_result
        beq +
!ifdef native_string_signature_rows {
        jmp bounded_actual_veneer
} else {
        jmp parse_saved_pointer_result
}
+       ldx active_body
        jsr record_result_identity
        jmp parse_pascal_record_value
    }
    !if hosted = 0 {
        !if record_value_pass = 2 { !source "emit-record-result.asm" }
    }
}

!if * > record_value_worker_ram+$300 {
    !error "Record value probe crosses the three low execution pages"
}
