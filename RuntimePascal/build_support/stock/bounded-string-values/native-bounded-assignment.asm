; Ordinary assignment still uses the established byte and string paths.
; When the source is a bounded value, its two words can only be emitted
; inside a pool checkpoint that survives through the Array.WriteXB call.
!zone parse_bounded_assignment_arguments
parse_bounded_assignment_arguments:
    lda #$ff
    ldx destination
    bmi .capacity
    lda array_span_by_var,x
.capacity:
    sta array_span
.operand:
    jsr peek
    cmp #'('
    bne .read
    jsr enter_expression
    jsr bump
    jmp .operand
.read:
    jsr parse_string_assignment_source
    bcc .ordinary
    jsr try_copy_bounded_source
    bcs .ordinary
    jsr select_string_assignment_mode
    jmp finish_bounded_copy_arguments
.ordinary:
    jsr ordinary_string_assignment_arguments
    clc
    rts

; Nested calls have their own source and assignment context. Keep the
; current destination while building the source's term span.
!zone try_copy_bounded_source
try_copy_bounded_source:
    lda destination
    pha
    lda string_assignment_mode
    pha
    jsr try_append_bounded_source
    pla
    sta string_assignment_mode
    pla
    sta destination
    rts

!zone finish_bounded_copy_arguments
finish_bounded_copy_arguments:
    ; The source was parsed first to find the concatenation delimiter.
    ; Record the split so Emit can still push the destination first.
    lda term_count
    sec
    sbc #1
    ldx current_term
    sta argument_end,x
    ldx destination
    cpx #bounded_result_destination
    beq .hidden
    lda #$80
    sta string_operand_shape+1
    jsr append_assignment_shape
    jmp .key
.hidden:
    jsr append_bounded_result_destination
.key:
    jsr seal_bounded_copy_key
    lda #0
    sta string_character_source
    lda #term_bounded_string_copy
!if hosted {
    sta bounded_runtime_requested
}
    clc
    rts

seal_bounded_copy_key:
    ldy #18*8                   ; Array.WriteXB
    jsr reserve_array_key
    sta value
    sty value+1
    lda #4*4+type_byte
    sta actual_signature
    jmp seal_reserved_call

append_bounded_result_destination:
    ldx #bounded_result_destination & $7f
    lda #array_string_reference_copy
    jsr reference_parameter_argument
    ldx #(bounded_result_destination & $7f)+1
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcs +
    lda #0
+   and #$7f
    jmp reference_parameter_argument

; A bare Result or function name reads the current hidden destination.
; An explicit call continues through the normal typed call parser.
!zone try_append_bounded_source
try_append_bounded_source:
    jsr peek
    ora #$20
    jsr is_letter
    bcc .missing
    jsr name
    jsr peek
!ifdef record_string_expression_ram {
    jsr try_record_string_operand
    bcc .return
}
    cmp #'('
    beq .call
    jsr lookup_parameter
    bcc .rewind
    jsr lookup_routine_local
    bcc .rewind
    jsr lookup_variable
    bcc .rewind
    jsr lookup_constant
    bcc .rewind
    jsr implicit_result_type
    bcs .call
    cmp #typed_bounded_string_result
    bne .rewind
    ldx #bounded_result_destination & $7f
    lda #0
    jsr reference_parameter_argument
    ldx #(bounded_result_destination & $7f)+1
    lda #0
    jsr reference_parameter_argument
    clc
    rts
.call:
    jsr lookup_bounded_callable
    bcs .rewind
    jsr compile_return_type
    cmp #typed_bounded_string_result
    bne .rewind
    jsr peek
    jsr bounded_call_has_index
    bcs .rewind
    jsr rewind_name
    jsr parse_bounded_result_operand
    clc
.return:
    rts
.rewind:
    jsr rewind_name
.missing:
    sec
    rts

!zone lookup_bounded_callable
lookup_bounded_callable:
    jsr peek
    cmp #'.'
    bne .unqualified
    jsr qualified_tail
    jmp qualified_signature
.unqualified:
    jsr lookup_routine
    bcc .done
    jmp lookup_imported_routine
.done:
    rts

!zone emit_bounded_copy
emit_bounded_copy:
    lda argument_end,x
    cmp #bounded_copy_sequence
    bne .piece
    jmp emit_bounded_copy_sequence
.piece:
    inx
    lda term_kind,x
    dex
!ifdef native_record_string_expressions {
    cmp #term_record_string_source
    bcs .scope
} else {
    cmp #term_bounded_string_result
    beq .scope
}
    jmp .arguments
.scope:
    lda #object_string_value
    jsr require_control_version
    txa
    pha
    lda #emit_string_checkpoint
    jsr emit_string_value_operation
    inc expression_stack
    inc expression_stack
    pla
    tax
    jsr .arguments
    txa
    pha
    dec expression_stack
    dec expression_stack
    lda #emit_string_release
    jsr emit_string_value_operation
    pla
    tax
    clc
    rts
.arguments:
    txa
    pha
    lda argument_end,x
    tax
    stx emit_term_index
    lda #2
    jsr emit_argument_span
    pla
    tax
    txa
    pha
    stx emit_term_index
    lda expression_stack
    pha
    clc
    adc #4                      ; the destination is already on the stack
    sta expression_stack
    lda #2
    jsr emit_argument_span
    lda #4
    sta emitted_args
    lda #type_procedure
    sta emit_type
    lda #term_external
    sta term_kind,x
    jsr emit_call_target
    stx .next+1
    pla
    sta expression_stack
    pla
    tax
    lda #term_bounded_string_copy
    sta term_kind,x
.next:
    ldx #0
    clc
    rts

!zone emit_bounded_copy_sequence
emit_bounded_copy_sequence:
    lda term_next,x
    pha
    inx
.next:
    jsr emit_bounded_copy
    txa
    pha
    tsx
    lda $0102,x
    sta .end+1
    pla
    tax
.end:
    cpx #0
    bne .next
    pla
    clc
    rts
