!ifdef readyos_saved_results {
* = saved_result_compare_ram
    !source "probe-tool.asm"
}

!zone parse_saved_pointer_equation_impl
; Bare owned pointer assignments can use a private result's frame word.
; An exported result needs a comparison that accepts its owner tag.
parse_saved_pointer_equation_impl:
    jsr lookup_bare_saved_pointer_type
    bcs .ordinary
    jsr match_saved_pointer_value
    bcs .ordinary
!ifdef standalone_saved_results {
    ldx active_body
    cpx m_exports
    bcs .owned
    jsr require_owner_comparison
    bne .value
} else {
    txa
!ifdef native_pascal_record_results {
    bmi dispatch_saved_borrowed_value
} else {
    bmi parse_saved_borrowed_value
}
}
.owned:
    jsr check_owned_comparison
.value:
    jmp load_saved_result_operand
.ordinary:
!ifdef standalone_saved_results {
    bit pointer_comparison
    bpl .owned_value
    jsr lookup_public_pointer_result
    bcc .borrowed_call
.owned_value:
    jmp saved_pointer_equation_default
.borrowed_call:
    jsr require_owner_comparison
    cmp #pointer_result_record
    bne .scalar_call
    jmp parse_published_record_result_value
.scalar_call:
    jmp parse_borrowed_pointer_operand
; Keep the callee's result type in A and the formal's ordinal in X.
require_owner_comparison:
    ldy pointer_comparison
    bpl .mixed
    cpy #$81
    beq .mixed
    ldy #$82
    sty pointer_comparison
    rts
    !if require_owner_comparison <> borrowed_record_comparison {
        !error "borrowed record comparison entry moved"
    }
} else {
    jmp saved_pointer_equation_default
}
!ifdef standalone_saved_results {
.mixed:
    jmp pointer_syntax
} else {
saved_nominal_condition_width_impl:
    ldx active_body
    jsr scan_record_result_selector_x
    bcc +
    lda #type_word
+   rts
    !source "record-argument-tool.asm"
    !if parse_saved_pointer_equation_impl <> parse_saved_pointer_equation { !error "saved pointer comparison entry moved" }
    !if saved_nominal_condition_width_impl <> saved_nominal_condition_width { !error "saved pointer comparison entry moved" }
    !if parse_retained_record_argument_impl <> parse_retained_record_argument { !error "saved pointer comparison entry moved" }
    !if probe_saved_pointer_equation_impl <> probe_saved_pointer_equation { !error "saved pointer comparison entry moved" }
!ifdef native_pascal_record_results {
dispatch_saved_borrowed_value:
    jmp parse_saved_borrowed_value
}
    !if * > saved_result_emit_ram { !error "saved-pointer comparisons cross the shell dispatch loan" }
}
