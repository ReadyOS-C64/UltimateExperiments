; One four-lane shape row per native body. Argument lanes are physical
; word positions in this scalar stage. The final lane is the result.
ordinal_callable_rows = ordinal_callable_work
ordinal_callable_seen = ordinal_callable_rows+4*max_bodies
ordinal_header_refs = ordinal_callable_seen+max_bodies
ordinal_header_body = ordinal_header_refs+4
ordinal_pending_call = ordinal_header_body+1
ordinal_call_depths = ordinal_pending_call+1
ordinal_nominal_call = ordinal_call_depths+max_expression_depth+1
ordinal_callable_lane = ordinal_nominal_call+1
ordinal_source_width = ordinal_callable_lane+1
ordinal_callable_end = ordinal_source_width+1
!if max_args <> 3 { !error "Ordinal callable lane count changed" }

reset_ordinal_callable_parse:
    jsr ordinal_parse_start
    lda #0
    ldx #ordinal_callable_end-ordinal_callable_work
-   dex
    sta ordinal_callable_work,x
    bne -
    ldx #max_terms
-   dex
    sta ordinal_actual_refs,x
    bne -
    rts

read_ordinal_callable_name:
    lda #0
    ldx #3
-   sta ordinal_header_refs,x
    dex
    bpl -
    jmp name

!zone read_ordinal_formal_type
read_ordinal_formal_type:
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .ordinary
!ifdef ordinal_public_names {
    ldy ordinal_decl_root
} else {
    ldy ordinal_decl_refs,x
}
    lda declaration_arity
    sec
    sbc #1
    tax
    lda parameter_grouped
    sta ordinal_callable_lane
    tya
.group:
    sta ordinal_header_refs,x
    dex
    dec ordinal_callable_lane
    bpl .group
    lda #type_word              ; physical slot is one ordinary word
    clc
    rts
.ordinary:
    jmp parameter_declaration_type

!zone read_ordinal_result_type
read_ordinal_result_type:
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .ordinary
!ifdef ordinal_public_names {
    ldy ordinal_decl_root
} else {
    ldy ordinal_decl_refs,x
}
    sty ordinal_header_refs+3
    and #signature_type_mask
    rts
.ordinary:
    jmp scalar_kind

read_public_scalar_header:
    jsr declaration
    jmp require_plain_callable_header

read_external_scalar_header:
    jsr require_plain_callable_header
    jmp declare_external

!zone require_plain_callable_header
require_plain_callable_header:
    jsr ordinal_header_used
    bne .bad
    rts
.bad:
    jmp syntax_at_name

ordinal_header_used:
    lda ordinal_header_refs
    ora ordinal_header_refs+1
    ora ordinal_header_refs+2
    ora ordinal_header_refs+3
    rts

; An implementation of a forward declaration must preserve all lanes.
!zone record_ordinal_callable_header
record_ordinal_callable_header:
    stx ordinal_header_body
    lda declared_type
    sta body_types,x
    jsr ordinal_header_used
    beq .index
    lda declared_array
    ora assembly_source
    bne .bad
.index:
    txa
    asl
    asl
    tay
    lda ordinal_callable_seen,x
    bne .matches
    inc ordinal_callable_seen,x
    ldx #0
.save:
    lda ordinal_header_refs,x
    sta ordinal_callable_rows,y
    iny
    inx
    cpx #4
    bne .save
    beq .done
.matches:
    ldx #0
.lane:
    lda ordinal_header_refs,x
    cmp ordinal_callable_rows,y
    beq .same
    jsr compare_ordinal_header_lane
    bcs .bad
.same:
    iny
    inx
    cpx #4
    bne .lane
.done:
    ldx ordinal_header_body
    rts
.bad:
    jmp syntax_at_name

; Separate declaration rows can have the same canonical bounds
; and base. Reuse the checked-row comparison for forward headers.
!zone compare_ordinal_header_lane
compare_ordinal_header_lane:
    cmp #0
    beq .mismatch
    sta ordinal_source
    lda ordinal_callable_rows,y
    beq .mismatch
    sta ordinal_target
    sty ordinal_callable_lane
    lda #>ordinal_buffer
    sta ordinal_source+1
    sta ordinal_target+1
    ldy ordinal_target
    lda ordinal_buffer-2,y
    ldy ordinal_source
    cmp ordinal_buffer-2,y
    bne .mismatch
    jsr compare_validated_ordinal_descriptors
    ldy ordinal_callable_lane
    rts
.mismatch:
    sec
    rts

; X identifies a formal in active_body. Return its descriptor reference.
select_ordinal_formal:
    stx ordinal_callable_lane
    lda active_body
    asl
    asl
    ora ordinal_callable_lane
    tay
    lda ordinal_callable_rows,y
    rts

!zone read_nominal_ordinal_formal
read_nominal_ordinal_formal:
    jsr select_ordinal_formal
    beq .missing
    tay
    lda ordinal_buffer-1,y
    beq .missing
    pha
    stx value
    lda #0
    sta value+1
    ldy #term_parameter
    pla
    clc
    rts
.missing:
    sec
    rts

!zone read_ordinal_formal_operand
read_ordinal_formal_operand:
    jsr select_ordinal_formal
    beq .ordinary
    tay
    lda ordinal_buffer-1,y
    bne .bad
    jsr ordinal_scalar_width
    jsr require_operand_type
    stx value
    lda #0
    sta value+1
    lda #term_parameter
    rts
.ordinary:
    jmp parameter_operand
.bad:
    jmp syntax_at_name

!zone read_ordinal_formal_condition_type
read_ordinal_formal_condition_type:
    jsr select_ordinal_formal
    bne .ordinal
    jmp reference_parameter_type
.ordinal:
    tay
    jsr ordinal_scalar_width
    clc
    rts

!zone ordinal_scalar_width
ordinal_scalar_width:
    lda ordinal_buffer,y
    cmp #ordinal_word_range
    beq .word
    lda #type_byte
    rts
.word:
    lda #type_word
    rts

; Each native scalar call owns its descriptor row at the expression
; depth allocated by the existing call parser. Nested or ordinary calls
; write their own row before reading any argument.
!zone parse_ordinal_local_arguments
parse_ordinal_local_arguments:
    pha
    lda lookup_index
    asl
    asl
    tay
    lda ordinal_callable_rows+3,y
    beq .plain_result
    tax
    lda ordinal_buffer-1,x
    beq .plain_result
    lda lookup_index
    clc
    adc #1
    cmp ordinal_nominal_call
    bne .bad
.plain_result:
    lda #0
    sta ordinal_nominal_call
    lda ordinal_callable_rows,y
    ora ordinal_callable_rows+1,y
    ora ordinal_callable_rows+2,y
    beq .parse
    iny
    sty ordinal_pending_call
.parse:
    pla
    jsr call_arguments
    pha
    ldx expression_depth
    lda #0
    sta ordinal_call_depths+1,x
    pla
    rts
.bad:
    jmp syntax_at_name

enter_ordinal_scalar_call:
    jsr enter_expression
    ldx expression_depth
    lda ordinal_pending_call
    sta ordinal_call_depths,x
    lda #0
    sta ordinal_pending_call
    rts

!zone parse_ordinal_actual_expression
parse_ordinal_actual_expression:
    ldx expression_depth
    lda ordinal_call_depths,x
    beq .ordinary
    sec
    sbc #1
    clc
    adc call_arity
    tay
    lda ordinal_callable_rows,y
    beq .ordinary
    ldx term_count
    sta ordinal_actual_refs,x
    jsr parse_ordinal_typed_expression
    cmp #type_byte
    bne .done
    lda #argument_byte             ; mark the existing one-word byte argument
    ldx ordinal_callable_lane
    ora term_flags,x
    sta term_flags,x
.done:
    rts
.ordinary:
    jmp parse_expression

; Use the active body's declared result. The statement midpoint
; records the checked expression width for the result guard.
!zone parse_ordinal_result_value
parse_ordinal_result_value:
    lda active_body
    asl
    asl
    tay
    lda ordinal_callable_rows+3,y
    beq .ordinary
    jsr parse_ordinal_typed_expression
    ldx statement_count
    dex
    sta statement_mid,x
    rts
.ordinary:
    jmp parse_expression

; A is a known target descriptor. Temporary type state belongs to
; this expression and is restored before the native caller continues.
; A returns its evaluation width and ordinal_callable_lane its start.
!zone parse_ordinal_typed_expression
parse_ordinal_typed_expression:
    tay
    lda term_count
    pha
    lda expression_type
    pha
    lda subscript_promotion
    pha
    lda ordinal_buffer-1,y
    beq .numeric
    sta ordinal_assignment_owner
    lda #type_byte
    sta expression_type
    pha
    jsr parse_ordinal_flow_value
    jmp .restore
.numeric:
    lda #1
    sta subscript_promotion
    lda #type_word
    sta expression_type
    pha
    jsr parse_expression
.restore:
    pla
    sta ordinal_source_width
    pla
    sta subscript_promotion
    pla
    sta expression_type
    pla
    sta ordinal_callable_lane
    lda ordinal_source_width
    rts

; An ordinal-result call is an explicit single operand. The one-use
; permission is consumed before the callee parses its nested actuals.
!zone parse_ordinal_flow_value
parse_ordinal_flow_value:
    jsr probe_ordinal_result_call
    bcc .call
    jmp parse_nominal_ordinal_value
.call:
    lda #0
    jmp term

!zone probe_ordinal_result_call
probe_ordinal_result_call:
    jsr peek
    ora #$20
    jsr is_letter
    bcc .absent
    lda cursor
    pha
    lda source_read+2
    pha
    jsr name
    jsr peek
    cmp #'('
    bne .rewind
    jsr lookup_routine
    bcs .rewind
    lda lookup_index
    asl
    asl
    tay
    lda ordinal_callable_rows+3,y
    beq .rewind
    tay
    lda ordinal_buffer-1,y
    cmp ordinal_assignment_owner
    bne .bad
    ldx lookup_index
    inx
    stx ordinal_nominal_call
    clc
    bcc .restore
.rewind:
    sec
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
    rts
.bad:
    jmp syntax_at_name
.absent:
    sec
    rts
