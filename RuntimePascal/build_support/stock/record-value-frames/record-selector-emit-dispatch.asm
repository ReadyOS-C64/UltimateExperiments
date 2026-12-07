!zone emit_record_selector_dispatch
emit_record_selector_dispatch:
!ifdef record_selector_reference_only {
    !byte 0
} else {
    lda term_kind,x
    cmp #term_temporary_record_selector
    beq emit_temporary_record_selector
    lda term_kind,x
    jmp emit_after_record_selector

!source "emit-record-result-selector.asm"
}

!if record_selector_report_checkout & (hosted = 0) {
    !fill record_selector_native_start-*,0
    lda #phase_parse
    jmp compile_candidate
}
