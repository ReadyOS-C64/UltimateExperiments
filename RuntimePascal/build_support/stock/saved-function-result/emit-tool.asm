* = saved_result_emit_ram
!ifdef standalone_saved_results {
    jmp prepare_result_frame_impl
    jmp emit_saved_result_load_impl
    jmp emit_saved_result_store_impl
    jmp declared_local_bytes_impl
    jmp emit_result_initializer_impl
    jmp parameter_stack_offset_impl
}
emit_result_slot_impl: !byte 0

!ifdef readyos_saved_results {
emit_statement_expression_impl:
    ldx emit_stmt
    lda statement_end,x
    sta expr_end
    lda statement_first,x
    jmp emit_expression
}

!ifdef readyos_saved_results {
    !source "borrowed-value-tool.asm"
}

; Include the optional top-of-stack word in every frame offset.
prepare_result_frame_impl:
    lda body_local_counts,x
    sta emit_result_slot
    cmp #saved_result_frame
!ifdef native_record_result_fields {
    and #$0f
} else {
    and #$7f
}
    adc #0
    sta emit_local_count
    rts

emit_saved_result_load_impl:
    bit emit_result_slot
    bpl +
    lda #1
    sta parameter_offset
    jmp load_stack_word
+   rts

emit_saved_result_store_impl:
    lda result_type
    sta emit_type
    jsr emit_statement_expression
    lda #2
    sta argument_stack
    lda #local_result_id
    jmp emit_frame_store

declared_local_bytes_impl:
    bit emit_result_slot
    bpl +
    dec argument_stack
    dec argument_stack
+   lda argument_stack
    rts

emit_result_initializer_impl:
    bit emit_result_slot
    bpl +
    lda #$a9
    jsr put
    lda #0
    jsr put
    lda #$48
    jsr put
    jmp put
+   rts

!ifdef standalone_saved_results {
!zone parameter_stack_offset_impl
parameter_stack_offset_impl:
    bmi .frame
    eor #$ff
    sec
    adc emit_arity
!ifdef native_string_signature_rows {
    sec
    rol
    clc                          ; the hidden ordinal wraps at 128 words
} else {
    asl
    adc #1
}
    adc argument_stack
    sta parameter_offset
    rts
.frame:
!ifdef native_record_result_fields {
    cmp #record_result_leaf_tag
    bcc regular_local_offset
    jmp emit_nonlocal_frame_slot
    nop
!if * <> regular_local_offset { !error "saved result regular frame offset moved" }
} else {
    cmp #local_result_id
    bne +
    lda #1
    bne .offset
+
}
    and #max_routine_locals-1
    eor #$ff
    sec
    adc emit_local_count
    asl
    sec
    sbc #1
!ifdef native_record_result_fields {
!if * <> frame_offset_add_temps { !error "saved result temporary frame offset moved" }
}
.offset:
    clc
    adc argument_stack
    sta parameter_offset
    rts

} else {
!zone emit_local_assignment_impl
emit_local_assignment_impl:
!ifdef native_record_values {
    !source "record-argument-span.asm"
    !fill saved_result_borrowed_operand-*,0
} else {
    ldx #type_byte
    and #local_word_tag
    beq .width
    inx
.width:
    stx emit_type
    jsr emit_statement_expression
    ldx emit_stmt
    lda #2
    sta argument_stack
    lda statement_target,x
    jmp emit_frame_store
!if type_word <> type_byte+1 { !error "frame assignment width codes changed" }
}
}

; A hidden result is a frame word. Exported functions project its
; owner-bearing representation through the existing borrowed template.
classify_saved_projection:
    lda term_low,x
    cmp #local_result_id
    beq +
    and #$f8
    cmp #pointer_record_parameter_tag
+   rts

!ifdef readyos_saved_results {
    !if emit_result_slot_impl <> emit_result_slot | emit_statement_expression_impl <> emit_statement_expression {
        !error "saved result Emit state moved"
    }
    !if prepare_result_frame_impl <> prepare_result_frame | emit_saved_result_load_impl <> emit_saved_result_load {
        !error "saved result frame entries moved"
    }
    !if emit_saved_result_store_impl <> emit_saved_result_store | declared_local_bytes_impl <> declared_local_bytes {
        !error "saved result store entries moved"
    }
    !if emit_result_initializer_impl <> emit_result_initializer | emit_local_assignment_impl <> emit_local_assignment {
        !error "saved result initialization entries moved"
    }
    !if parse_saved_borrowed_value_impl <> saved_result_emit_ram+16 { !error "saved borrowed value entry moved" }
}
!if classify_saved_projection <> saved_result_borrowed_operand { !error "saved-result projection entry moved" }
!if * > saved_result_emit_limit { !error "saved-result Emit crosses its compiler loan" }
