; An ordinal assignment has the ordinary destination ID and term
; interval. Its midpoint records the full RHS evaluation width.
!zone emit_checked_ordinal_assignment
emit_checked_ordinal_assignment:
    ldx emit_stmt
    lda statement_target,x
    tax
!ifdef ordinal_guard_shared_emit {
    jsr emit_ordinal_open_data
    lda ordinal_var_refs,x
    jsr emit_ordinal_close_data
    bne +
    jmp emit_increment
+   pha
    ldx emit_stmt
    lda statement_mid,x
    sta emit_type
    pha
    jsr emit_statement_expression
    pla
    sta emit_type
    pla
    jsr emit_ordinal_callable_guard
} else {
!ifdef ordinal_guard_banked_descriptors {
    ; Only descriptor reads need hidden RAM. Native expression lowering
    ; must keep the REU visible for paged terms.
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    lda ordinal_var_refs,x
    tax
    pla
    sta $01
    plp
    txa
} else {
    lda ordinal_var_refs,x
}
    bne +
    jmp emit_increment
+   sta .bounds+1
    ldx emit_stmt
    lda statement_mid,x
    sta emit_type
    pha
    jsr emit_statement_expression
    pla
    cmp #type_word
    beq .guard
    lda #$a2                     ; LDX #0 extends a byte before checking
    jsr put
    lda #0
    jsr put
.guard:
    lda #object_ordinal_guard
    jsr require_control_version
    lda #$20                     ; JSR ordinal_guard
    jsr put
    lda #rel_ordinal_guard
    jsr record_operand
    lda #0
    jsr put_word
.bounds:
    ldx #0
!ifdef ordinal_guard_banked_descriptors {
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    !for .offset, 1, 4 {
        lda ordinal_buffer+.offset,x
        sta .saved_bounds+.offset-1
    }
    pla
    sta $01
    plp
    !for .offset, 0, 3 {
        lda .saved_bounds+.offset
        jsr put
    }
} else {
    !for .offset, 1, 4 {
        lda ordinal_buffer+.offset,x
        jsr put
    }
}
}

    ; Ordinal unit variables are near scalar slots in this stage.
    ; The branch skips the entire store, including both bytes of a word.
    lda #$b0                     ; BCS past the store
    jsr put
    ldx emit_stmt
    lda statement_target,x
    tax
    lda var_kinds,x
    sta emit_type
    cmp #type_word
    bne .byte
    lda #6
    bne .store
.byte:
    lda #3
.store:
    jsr put
    txa
    clc
    adc #1
    jsr store_variable
    clc                          ; the normal path has no more work
    rts
!ifndef ordinal_guard_shared_emit {
!ifdef ordinal_guard_banked_descriptors {
.saved_bounds: !fill 4
}
}
end_ordinal_guard_emit:
