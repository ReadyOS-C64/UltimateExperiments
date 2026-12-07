!zone parse_record_selector_dispatch
parse_record_selector_dispatch:
!ifndef record_selector_reference_only {
    pha
!if record_selector_report_checkout {
    ldy expression_type
    dey
    cpy #2
    bcs .ordinary
} else {
    lda expression_type
    cmp #type_byte
    beq .check
    cmp #type_word
    bne .ordinary
}
.check:
    pla
    pha
    jsr compile_return_type
    cmp #typed_record_value_result
    beq .selector
.ordinary:
    pla
    tay
    pha
    lda lookup_index
    jmp parse_after_record_selector
.selector:
    pla
    ldx lookup_index
    jmp parse_temporary_record_selector

!source "parse-record-result-selector.asm"
}

!if record_selector_report_checkout {
    !fill record_selector_low_cleanup-*,0
    ; The report restoration overwrites this worker before returning.
    ; Its last RTS must go directly to the untouched compiler epilogue.
    php
    pha
    lda #>(record_selector_restore_result-1)
    pha
    lda #<(record_selector_restore_result-1)
    pha
    ldy #12
    jmp record_selector_report_gate
}
