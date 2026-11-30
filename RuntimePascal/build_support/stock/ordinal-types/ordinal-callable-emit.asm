; A checked actual takes the expression path even when it is a literal.
; The native argument emitter still owns both pushes and their cleanup.
!ifdef ordinal_signed_derived_actuals {
!zone ordinal_argument_kind
ordinal_argument_kind:
    stx .first+1
    ; The native argument loop saved its own call term at entry. It
    ; then pushes the remaining slots and the end of this expression
    ; before calling here. Nested expressions can change the global
    ; current call, leaving these three entries intact.
    tsx
    lda $0104,x                  ; remaining slots, including this actual
    sta .remaining+1
    lda $0105,x                  ; saved parent call term
    tax
    lda term_kind,x
    cmp #term_local
    bne .untyped
    lda term_low,x
    cmp #max_bodies
    bcs .untyped
    asl
    asl
    sta .lanes+1
    lda term_attributes,x
    and #term_arity_mask
    sec
.remaining:
    sbc #0
    cmp #3
    bcs .untyped
.lanes:
    adc #0                      ; CMP leaves Carry clear for lanes 0..2
    tax
    jsr emit_ordinal_open_data
    lda ordinal_callable_rows,x
    jsr emit_ordinal_close_data
    jmp .selected
.untyped:
    lda #0
.selected:
    sta ordinal_emit_actual_descriptor
.first:
    ldx #0
    cmp #0
    bne .checked
    lda term_kind,x
.checked:
    rts
ordinal_emit_actual_descriptor: !byte 0
} else {
!zone ordinal_argument_kind
ordinal_argument_kind:
!ifdef ordinal_signed_generate {
    jsr emit_ordinal_actual_reference
} else {
    lda ordinal_actual_refs,x
}
    bne .checked
    lda term_kind,x
.checked:
    rts
}

!zone emit_ordinal_actual
emit_ordinal_actual:
    tax
!ifdef ordinal_signed_derived_actuals {
    lda ordinal_emit_actual_descriptor
} else { !ifdef ordinal_signed_generate {
    jsr emit_ordinal_actual_reference
} else {
    lda ordinal_actual_refs,x
} }
    beq .ordinary
    pha
    txa
    jsr emit_expression
    pla
    jmp emit_ordinal_callable_guard
.ordinary:
    txa
    jmp emit_expression

; Once all arguments have their normal slots, test the sticky error.
; The full-word guard reuses the checked system relocation. Failure
; skips only the native JSR and falls into its ordinary call cleanup.
!ifndef ordinal_signed_generate {
!zone emit_ordinal_arguments
emit_ordinal_arguments:
    jsr emit_arguments
    lda emitted_args
    beq .done
    sta .left
    txa
    pha
    inx
.scan:
    lda ordinal_actual_refs,x
    bne .checked
    lda argument_end,x
    tax
    dec .left
    bne .scan
    beq .restore
.checked:
    jsr emit_ordinal_gate_code
.restore:
    pla
    tax
.done:
    rts
.left: !byte 0
} else {
; Signed Generate uses a shared call target for scalar, Record and
; pooled values. Classify the private callable before reading any
; ordinal metadata, because managed arguments may span multiple words.
!zone emit_ordinal_call_prefix
emit_ordinal_call_prefix:
    lda term_kind,x
    cmp #term_local
    bne .opcode
    txa
    pha
    lda term_low,x
    cmp #max_bodies
    bcs .restore
    asl
    asl
    tax
    jsr emit_ordinal_open_data
    lda ordinal_callable_rows,x
    ora ordinal_callable_rows+1,x
    ora ordinal_callable_rows+2,x
    jsr emit_ordinal_close_data
    beq .restore
    jsr emit_ordinal_gate_code
.restore:
    pla
    tax
.opcode:
    lda #$20
    jmp put
}

!zone emit_ordinal_gate_code
emit_ordinal_gate_code:
    lda #0
    jsr emit_ordinal_callable_guard
    ldx #0
.skip:
    lda .gate,x
    jsr put
    inx
    cpx #.gate_bytes
    bne .skip
    rts
.gate:
    !byte $90,6                  ; BCC to normal JSR
    !byte $a9,0,$a2,0            ; neutral byte or word result
    !byte $f0,3                  ; BEQ past the JSR to the native cleanup
.gate_bytes = *-.gate

; Ordinal results are checked at each native result statement.
; Exit and the trailing function-name assignment still use their
; existing return path, including local-frame teardown.
!zone emit_ordinal_result
emit_ordinal_result:
    lda body_index
    asl
    asl
    tax
!ifdef ordinal_signed_generate {
    jsr emit_ordinal_open_data
}
    lda ordinal_callable_rows+3,x
!ifdef ordinal_signed_generate {
    jsr emit_ordinal_close_data
}
    beq .ordinary
    pha
    ldx emit_stmt
    lda statement_mid,x
    sta emit_type
    jsr emit_statement_expression
    pla
    jsr emit_ordinal_callable_guard
    ldx #0
.zero:
    lda .failure,x
    jsr put
    inx
    cpx #.failure_bytes
    bne .zero
    rts
.ordinary:
!ifdef ordinal_signed_generate {
    jmp emit_pascal_record_result
} else {
    jmp emit_statement_expression
}
.failure:
    !byte $90,4                  ; BCC over neutral result
    !byte $a9,0,$a2,0
.failure_bytes = *-.failure

; A is a descriptor reference or zero for the full-range error gate.
; Guarded byte expressions have a defined high byte at this boundary.
!zone emit_ordinal_callable_guard
emit_ordinal_callable_guard:
    pha
    cmp #0
    beq .guard
    lda emit_type
    cmp #type_word
    beq .guard
    lda #$a2
    jsr put
    lda #0
    jsr put
.guard:
    lda #object_ordinal_guard
    jsr require_control_version
    lda #$20
    jsr put
    lda #rel_ordinal_guard
    jsr record_operand
    lda #0
    jsr put_word
    pla
    tax
    beq .full_range
!ifdef ordinal_signed_generate {
    jsr emit_ordinal_open_data
    !for .offset, 1, 4 {
        lda ordinal_buffer+.offset,x
        sta .bounds+.offset-1
    }
    jsr emit_ordinal_close_data
    !for .offset, 0, 3 {
        lda .bounds+.offset
        jsr put
    }
} else {
    !for .offset, 1, 4 {
        lda ordinal_buffer+.offset,x
        jsr put
    }
}
    rts
.full_range:
    lda #0
    jsr put_word
    lda #$ff
    jsr put
    jmp put
!ifdef ordinal_signed_generate {
.bounds: !fill 4,0
}

!ifdef ordinal_signed_generate {
!ifndef ordinal_signed_derived_actuals {
emit_ordinal_actual_reference:
    jsr emit_ordinal_open_data
    lda ordinal_actual_refs,x
    jmp emit_ordinal_close_data
}

; Native Generate remains in the original map. The short critical
; sections borrow only ordinal data and never invoke native callbacks.
!zone emit_ordinal_data_view
emit_ordinal_open_data:
    php
    sei
    pla
    sta .irq+1
    lda $01
    sta .map+1
    and #$fc
    sta $01
    rts
emit_ordinal_close_data:
    pha
.map:
    lda #0
    sta $01
.irq:
    lda #0
    pha
    plp
    pla
    rts
}
