; Carry means the full span was emitted. Otherwise Z selects word or byte.
!zone emit_record_argument_kind
emit_record_argument_kind:
    lda term_kind,x
    cmp #term_record_argument_span
    beq .span
!ifdef native_string_signature_rows {
!ifdef native_record_string_expressions {
    cmp #term_record_string_actual
} else {
!ifdef native_fixed_array_results {
    cmp #term_fixed_array_result_call
} else {
!ifdef native_fixed_array_actuals {
    ; The bounded kinds are contiguous. Copy and piece terms are
    ; reached only inside their own bounded Emit worker.
    cmp #term_fixed_array_actual
} else {
    cmp #term_bounded_string_result
}
}
}
    bcs .bounded
}
    lda term_flags,x
    and #argument_byte
    rts
!ifdef native_string_signature_rows {
.bounded:
    jsr bounded_emit_veneer
    ; The producer's own argument emitter may have set this flag again.
    lsr emit_argument_literal_live
    sec
    rts
}
.span:
    lsr emit_argument_literal_live
!if record_packed_arguments {
    ; ReadyOS places the snapshot worker immediately after the dispatcher.
    !if hosted = 0 { jmp emit_record_snapshot }
} else {
    jmp emit_record_argument_span
}
