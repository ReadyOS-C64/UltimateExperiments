* = saved_result_record_ram

; Resolve the first scalar operand's width without creating a term.
saved_result_width_impl:
    cmp #pointer_result_record
!ifdef standalone_saved_results {
    beq saved_nominal_condition_width
} else {
    bne +
    jmp saved_nominal_condition_width
+
}
    jmp private_pointer_pointee

read_saved_record_field:
    ldx active_body
    jmp read_record_result_selector

; A carries read, store or reference mode. The field lookup uses the
; current routine's declaration, independent of the saved handle's owner.
parse_saved_record_field_impl:
    pha
    jsr prepare_saved_pointer
    stx array_reference_id
    jsr read_saved_record_field
    jmp parse_resolved_record_access

parse_saved_record_lvalue_impl:
    lda pointer_operation
    jsr parse_saved_record_field_impl
    jmp saved_pointer_lvalue_finish

!if saved_result_width_impl <> saved_result_width | parse_saved_record_field_impl <> parse_saved_record_field | parse_saved_record_lvalue_impl <> parse_saved_record_lvalue {
    !error "saved record field entries moved"
}

!ifdef standalone_saved_results {
    !source "probe-tool.asm"
    !source "match-tool.asm"

; Boolean lookahead runs before pointer comparison. Leave the relation
; untouched when the nominal result has no field selector.
saved_nominal_condition_width:
    jsr peek
    cmp #'^'
    beq read_saved_record_field
    lda #type_word
    rts

!if probe_saved_pointer_equation_impl <> probe_saved_pointer_equation | match_saved_pointer_value_impl <> match_saved_pointer_value {
    !error "saved pointer value entries moved"
}
}
!if * > saved_result_record_limit { !error "saved record field worker exceeds the indexed Parse loan" }
