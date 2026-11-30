* = saved_result_parse_ram
!ifdef standalone_saved_results {
result_statement_start_impl: !byte 0
}

; Bare result identifiers obey normal scopes. Calls with an explicit
; suffix stay on the normal call or qualified-name paths.
lookup_public_saved_pointer_type_impl:
    ldx active_body
    cpx m_exports
    bcs saved_result_name_missing
lookup_bare_saved_pointer_type_impl:
    jsr peek
    cmp #'('
    beq saved_result_name_missing
    cmp #'.'
    beq saved_result_name_missing
    jsr pointer_routine_unshadowed
    bcc saved_result_name_missing

; Explicit calls and ordinary variables are resolved by the caller.
!zone implicit_result_type_impl
implicit_result_type_impl:
    jsr lookup_routine
    bcs .alias
    lda lookup_index
    cmp active_body
    beq .hit
.miss:
saved_result_name_missing:
    sec
    rts
.alias:
    ldx #6
-   lda ident,x
    cmp .name,x
    bne .miss
    dex
    bpl -
.hit:
    lda body_type
    cmp #type_procedure
    beq .miss
    clc
    rts
.name: !text "result",0

mark_saved_result_impl:
    ldx active_body
    lda body_local_counts,x
    ora #saved_result_frame
    sta body_local_counts,x
    rts

!zone parse_result_tail_impl
parse_result_tail_impl:
    ldx #key_end-keywords
    jsr match_word
    bcc .tail
    lda #';'
    jsr expect_char
    ldx #key_end-keywords
    jsr match_word
    bcc .tail
    jsr mark_saved_result_impl
    jmp parse_result_next
.tail:
    ldx active_body
    lda body_local_counts,x
    bmi .closed
!ifdef standalone_saved_results {
    ldx result_statement_start
} else {
    lda body_stmts,x
    tax
}
.next:
    lda statement_kind,x
    cmp #stmt_saved_result
    bne +
    lda #stmt_result
    sta statement_kind,x
+   inx
    cpx statement_count
    bne .next
.closed:
    rts

!zone saved_result_or_constant_impl
saved_result_or_constant_impl:
!ifdef native_named_index {
    jmp named_index_scalar
    !fill 2,0
} else {
    jsr lookup_constant
    bcc .constant
}
    jsr implicit_result_type_impl
    bcs .call
    cmp #pointer_result_record
    bne +
    lda #0
    jmp parse_saved_record_field
+
    cmp #pointer_result_byte
    beq .pointer
    cmp #pointer_result_word
    beq .pointer
    jsr require_operand_type
saved_result_operand:
    jsr mark_saved_result_impl
    ldx #local_result_id-local_stack_tag
    jmp stack_local_term
.constant:
    jmp expression_constant
.call:
    jmp named_call_fallback
.pointer:
    jsr prepare_saved_pointer_operand
    jsr require_operand_type
    jmp pointer_operand

prepare_saved_pointer_operand:
    jsr mark_saved_result_impl
    cpx m_exports
    ldx #local_result_id
    bcc +
    ldx #pointer_frame_tag|(local_result_id-local_stack_tag)
+   lda #0
    sta record_offset
    lda body_type
    lsr
    lsr
    sbc #1
    clc
    rts

!zone unshadowed_exit_impl
unshadowed_exit_impl:
    ldx #4
-   lda ident,x
    cmp .name,x
    bne .ordinary
    dex
    bpl -
    jsr lookup_routine
    bcc .ordinary
    jsr lookup_external
    bcc .ordinary
    jsr lookup_used_routine
    bcc .ordinary
    clc
    rts
.ordinary:
    sec
    rts
.name: !text "exit",0

; A result already contains the representation for this routine's
; return type, including the owner tag of an exported pointer.
!zone parse_saved_pointer_result_impl
parse_saved_pointer_result_impl:
    lda expression_type
    and #signature_arity_mask
    beq .ordinary
    jsr peek
    ora #$20
    jsr is_letter
    bcc .ordinary
    jsr name
    jsr lookup_bare_saved_pointer_type_impl
    bcs .rewind
    jsr saved_result_operand
    jmp append_generated_term
.rewind:
    jsr rewind_name
.ordinary:
!ifdef readyos_saved_results {
    jmp parse_result_with_record
} else {
    jmp parse_result_expression
}

!ifdef readyos_saved_results {
!zone saved_result_handle_argument_impl
saved_result_handle_argument_impl:
    cmp #local_result_id
    bne .formal
    jsr append_pointer_handle
    jmp single_term_argument
.formal:
    and #$7f
    tax
    lda #0
    jmp reference_parameter_argument
    !source "match-tool.asm"

}
!ifdef standalone_saved_results {
    !source "lvalue-tool.asm"
    !source "compare-tool.asm"
    !source "arguments-tool.asm"
    !source "record-argument-tool.asm"
}

    !if implicit_result_type_impl <> implicit_result_type { !error "saved result Parse entry moved" }
    !if mark_saved_result_impl <> mark_saved_result { !error "saved result Parse entry moved" }
    !if parse_result_tail_impl <> parse_result_tail { !error "saved result Parse entry moved" }
    !if saved_result_or_constant_impl <> saved_result_or_constant { !error "saved result Parse entry moved" }
    !if unshadowed_exit_impl <> unshadowed_exit { !error "saved result Parse entry moved" }
    !if parse_saved_pointer_result_impl <> parse_saved_pointer_result { !error "saved result Parse entry moved" }
    !if prepare_saved_pointer_operand <> prepare_saved_pointer { !error "saved result Parse entry moved" }
    !if saved_result_operand <> load_saved_result_operand { !error "saved result Parse entry moved" }
    !if lookup_public_saved_pointer_type_impl <> lookup_public_saved_pointer_type { !error "saved result Parse entry moved" }
    !if lookup_bare_saved_pointer_type_impl <> lookup_bare_saved_pointer_type { !error "saved result Parse entry moved" }
!ifdef readyos_saved_results {
    !if saved_result_handle_argument_impl <> saved_result_handle_argument { !error "saved result pointer entry moved" }
    !if match_saved_pointer_value_impl <> match_saved_pointer_value { !error "saved result pointer entry moved" }
} else {
    !if result_statement_start_impl <> result_statement_start { !error "standalone saved result Parse entry moved" }
    !if find_saved_scalar_pointer_impl <> find_saved_scalar_pointer { !error "standalone saved result Parse entry moved" }
    !if dispatch_saved_pointer_lvalue_impl <> dispatch_saved_pointer_lvalue { !error "standalone saved result Parse entry moved" }
    !if find_saved_pointer_type_impl <> find_saved_pointer_type { !error "standalone saved result Parse entry moved" }
    !if parse_saved_pointer_equation_impl <> parse_saved_pointer_equation { !error "standalone saved result Parse entry moved" }
    !if parse_retained_scalar_argument_impl <> parse_retained_scalar_argument { !error "standalone saved result Parse entry moved" }
    !if parse_retained_record_argument_impl <> parse_retained_record_argument { !error "standalone saved result Parse entry moved" }
}

!if * > saved_result_parse_limit { !error "saved-result Parse crosses its compiler loan" }
