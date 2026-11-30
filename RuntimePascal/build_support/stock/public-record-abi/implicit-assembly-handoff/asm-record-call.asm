    jmp abi_record_call_direct
    jmp abi_record_call_emit
    jmp abi_record_call_prepared_emit
    !byte 0                      ; full high nominal row from signed dispatch

; .call Target => Destination, Arguments
!zone abi_record_call
abi_record_call_direct:
!ifdef native_string_signature_rows {
    ldy #asm_bounded_direct_command
    jmp asm_run_bounded_gate
} else {
    lda abi_call_type
    cmp #typed_record_value_result
    beq .record
    jmp abi_call_typed_direct
.record:
    jsr abi_read_result_destination
    jmp abi_call_typed_direct
}

abi_record_call_emit:
    lda abi_call_type
    cmp #typed_record_value_result
    beq .result
.scalar:
    jmp abi_emit_call

abi_record_call_prepared_emit:
    lda abi_call_type
    cmp #typed_record_value_result
    bne .scalar
    jsr abi_read_result_destination
    lda abi_call_arity
    beq .result
    ; Move the queued bytes forward into the new stack gap. The callee
    ; writes the result words above the arguments, as in a direct call.
    asl
    sta asm_record_copy_bytes
    lda abi_result_destination_mode
    cmp #abi_result_destination_captured
    bne .static_move
    jsr abi_save_prepared_result_destination
    ldx #3                         ; two temporary bytes hold the handle
    lda #5                         ; skip the original handle as well
    bne .move_arguments
.static_move:
    lda #1
    tax
.move_arguments:
    stx asm_record_copy_dest
    clc
    adc abi_reserved_record_bytes
    sta asm_record_copy_source
    sta asm_record_move_source
    jsr asm_emit_record_move
    lda abi_result_destination_mode
    cmp #abi_result_destination_captured
    bne .result
    jsr abi_restore_prepared_result_destination
.result:
    lda #type_procedure
    sta abi_call_type
    jsr abi_emit_call             ; discard the explicit arguments first
    lda abi_result_destination_mode
    bne .pack
    jsr abi_push_frame_result_copy
    jmp .write_result
.pack:
    bmi .literal
    jsr abi_emit_saved_result_destination
    jmp .pack_source
.literal:
    tay
    lda abi_result_destination
    jsr abi_push_literal_word
.pack_source:
    jsr abi_push_literal_zero
    lda abi_result_words
    asl
    adc #4                        ; packing arguments pushed above the result
    ldx #frame_reference_tag
    jsr abi_emit_stack_record_reference
    lda abi_result_words
    clc
    adc #frame_record_metadata-1
    tay
    lda abi_result_widths
    jsr abi_push_literal_word
.write_result:
    lda #abi_owned_value_key
    sta abi_value_source_key
    jsr abi_emit_value_snapshot
    lda abi_result_destination_mode
    cmp #abi_result_destination_captured
    bne +
    inc abi_result_words           ; discard the captured handle as well
+   lda abi_result_words
    ldx #type_procedure
    jmp abi_cleanup_words

; The move leaves X at the end of the argument bytes. Pop the saved
; handle into the two slots above the complete output span.
!zone abi_restore_prepared_result_destination
abi_restore_prepared_result_destination:
    lda abi_reserved_record_bytes
    clc
    adc #3
    sta .restore_high
    tax
    inx
    stx .restore_low
    ldx #0
.restore:
    lda .restore_code,x
    jsr asm_put
    inx
    cpx #.restore_end-.restore_code
    bne .restore
    rts

.restore_code:
    !byte $68,$9d                 ; PLA / STA $0100+high offset,X
.restore_high: !byte 0,1
    !byte $68,$9d                 ; PLA / STA $0100+low offset,X
.restore_low: !byte 0,1
.restore_end:

; WriteXB takes a pair of raw frame spans. The destination uses the
; high byte of the last leaf, and the result begins below two gate words.
!zone abi_push_frame_result_copy
abi_push_frame_result_copy:
    jsr abi_setup_frame
    lda abi_result_words
    tax
    dex
    txa
    clc
    adc abi_result_destination
    jsr parameter_stack_offset
    lda parameter_offset
    ldx #array_record_copy
    jsr abi_emit_stack_record_reference
    jsr .bound
    lda #5
    ldx #array_reference
    jsr abi_emit_stack_record_reference
.bound:
    lda abi_result_words
    asl
    sec
    sbc #1
    ldy #frame_string_bound
    jmp abi_push_literal_word

!ifdef native_string_signature_rows {
asm_maybe_bounded_return:
    cmp #typed_bounded_string_result
    bne .scalar
    tay                         ; the result nibble cannot be a call marker
asm_run_bounded_gate:
    jsr asm_bounded_call_gate
    beq +
    jmp abort_emit
+   rts
.scalar:
    jmp abi_return
}
