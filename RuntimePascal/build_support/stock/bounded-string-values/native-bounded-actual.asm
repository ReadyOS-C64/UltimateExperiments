!zone scoped_bounded_compiler
scoped_bounded_compiler:
    lda active_overlay
    cmp #phase_emit
    bne .parse
    jmp bounded_scoped_emit
.parse:
    lda parse_sp
    pha
    jsr select_bounded_actual
    tay
    pla
    sta parse_sp
    bcc .ready
    tax
.ready:
    tya
    rts

; The veneer and the scoped dispatch hold seven bytes. Below those,
; the typed argument loop saved its return and declaration marker.
!zone select_bounded_actual
select_bounded_actual:
    tsx
    stx parse_sp
    lda bounded_parse_mode
    cmp #bounded_parse_assignment
    bne +
    jmp parse_bounded_assignment_arguments
+
    cmp #bounded_parse_result_index
    bne +
    jmp parse_bounded_index
+
    cmp #bounded_parse_result_length
    bne +
    jmp parse_bounded_length
+
    cmp #bounded_parse_result_compare
    bne +
    jmp parse_bounded_compare_operand
+
    cmp #bounded_parse_compare_suffix
    bne +
    jmp scan_bounded_comparison_suffix
+
!ifdef record_string_expression_ram {
    cmp #bounded_parse_record_string_probe
    bne +
    jmp probe_record_string_operand
+
}
!ifdef native_fixed_array_results {
    cmp #bounded_parse_array_assignment
    bne +
    jmp fixed_array_parse_assignment_entry
+
}
    cmp #typed_bounded_string_result
    bne +
    jmp parse_bounded_result_write
+
    cmp #signature_array
    bcc .ordinary_result
    cmp #type_boolean
    beq .ordinary_result
    lda $010a,x
    cmp #typed_body_marker
    bcc .ordinary
    lsr
    lsr
    sec
    sbc #typed_body_marker/4
    tax
    ldy expression_depth
    lda compile_arg_low-1,y
    tay
    jsr read_string_actual_capacity
!ifdef native_fixed_array_actuals {
    bne +
    jmp fixed_array_actual_entry
+
} else {
    beq .ordinary
}
    jmp parse_bounded_actual
.ordinary:
    jsr unpooled_array_actual
    clc
    rts
.ordinary_result:
    jsr parse_saved_pointer_result
    clc
    rts

!zone parse_bounded_actual
parse_bounded_actual:
    jsr parse_bounded_value_term
mark_managed_actual:
    ldx current_term
    lda term_flags,x
    ora #term_has_bounded_actual
    sta term_flags,x
!if hosted {
    sta bounded_runtime_requested
}
    clc
    rts

bounded_parse_mode: !byte 0

!if hosted {
needs_bounded_schema:
    lda implicit_frontier
    eor #max_imports
    ora bounded_runtime_requested
    ora bounded_signature_pending
    rts
bounded_runtime_requested: !byte 0
}

copy_bounded_actual_veneer:
    ldx #bounded_actual_veneer_bytes-1
-   lda bounded_actual_veneer_stock,x
    sta bounded_actual_veneer,x
    dex
    bpl -
!if hosted = 0 {
    inx
    stx bounded_signature_pending
    txa
    ldx #bounded_signature_ram-bounded_signature_rows-1
-   sta bounded_signature_rows,x
    dex
    bpl -
} else {
    lda #signature_array         ; the ReadyOS entry resumes an array-shaped actual
}
    rts

; Parse borrows Emit scratch. Emit borrows private Pascal names after
; reachability is recorded. The compiler never writes over live call keys.
!macro bounded_port_veneer .address,.parse {
!pseudopc .address {
!if .parse {
    sta bounded_parse_mode
}
    php
    sei
    lda $01
    pha
    and #$fd
    ora #1                       ; expose KERNAL RAM while keeping REU I/O
    sta $01
    jsr scoped_bounded_compiler
    sta .result+1
    pla
    sta $01
    bcs .error
    plp
.result:
    lda #0
    rts
.error:
    plp
    txs
    lda .result+1
    jmp fail
}
}

bounded_actual_veneer_stock:
!zone bounded_parse_port
    +bounded_port_veneer bounded_actual_veneer,1
bounded_actual_veneer_bytes = *-bounded_actual_veneer_stock
!if bounded_actual_veneer+bounded_actual_veneer_bytes > export_source_lo {
    !error "Bounded Parse veneer crosses source metadata"
}
