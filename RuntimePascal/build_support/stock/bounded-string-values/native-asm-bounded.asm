; The low bank gate restores the CPU port and IRQ state. Keep an inner
; compiler stack boundary so a syntax or size error returns to it first.
* = asm_bounded_worker_ram
!zone asm_bounded_bank_dispatch
asm_bounded_bank_dispatch:
    cpy #asm_bounded_direct_command
    beq .scoped
    cpy #asm_bounded_prepared_command
    beq .scoped
    cpy #typed_bounded_string_result
    beq .scoped
    jmp asm_stage_bounded_call
.scoped:
    lda emit_sp
    pha
    jsr .operation
    tax
    pla
    sta emit_sp
    txa
    rts

.operation:
    tsx
    stx emit_sp
    cpy #asm_bounded_direct_command
    bne +
    jmp asm_emit_bounded_direct
+   cpy #asm_bounded_prepared_command
    bne .return_value
    jmp asm_emit_bounded_prepared
.return_value:
    jsr abi_require_balanced
    jsr abi_read_reference
    cmp #signature_array|signature_string
    bne .bad
    lda #object_string_value
    jsr require_control_version
    lda #bounded_result_destination & $7f
    jsr abi_load_word
    ldy scratch_offset
    lda #array_string_reference_copy
    jsr emit_reference_mask
    sty scratch_offset
    jsr asm_bounded_push_word
    lda #(bounded_result_destination & $7f)+1
    jsr abi_load_word
    jsr asm_bounded_push_word
    jsr abi_push_reference
    jsr asm_bounded_copy
    lda #type_procedure
    sta result_type
    jsr abi_return
    lda #0
    rts
.bad:
    jmp abi_call_error

asm_bounded_push_word:
    jsr abi_push_register_word
    jmp abi_add_word_depth

asm_bounded_copy:
    ldy #18*8                    ; Array.WriteXB
    jsr make_array_key
    lda #4*4+type_byte
    sta import_name+16
    jsr abi_intern_current_key
    ldx #0
    ldy #0
    jsr abi_emit_jsr
    lda #4
    ldx #type_procedure
    jmp abi_cleanup_words

; The body and explicit alias rows contain zero for ordinary positions.
; A discovered gate may have stale bytes in these positions. Read its
; saved bounds only where the checked descriptor identifies a string.
!zone asm_stage_bounded_call
asm_stage_bounded_call:
    sty .marker
    tya
    jsr asm_signed_argument_descriptor
    sta .wire
    stx .wire+1
    lda .marker
    cmp #asm_discarded_marker
    beq .discarded
    cmp #typed_body_marker
    bcc .gate
    cmp #typed_body_marker+4*max_bodies
    bcc .local_row
    sec
    sbc #typed_body_marker+4*max_bodies
    asl
    tay
    cpy asm_implicit_floor
    bcc .local_marker
    lda externs+1,y
    cmp .marker
    bne .local_marker
    lda externs,y
    bne .gate
.local_marker:
    lda .marker
.local_row:
    tax
    ldy #0
.copy_row:
    lda bounded_signature_rows-typed_body_marker,x
    sta asm_bounded_capacities,y
    inx
    iny
    cpy #max_args+1
    bne .copy_row
    beq .finish
.discarded:
    lda asm_staged_gate
.gate:
    sta .gate_offset+1
    lsr
    lsr
    tax
    dex
    bmi .ordinary
    lda asm_signed_valid,x
    beq .ordinary
    ldy #0
.lane:
    lda .wire
    and #15
    cmp #typed_bounded_string_argument
    bne .clear_lane
    tya
!if hosted = 0 {
    eor #1
}
.gate_offset:
    ora #0
    tax
    lda asm_bounded_gate_rows-4,x
    beq .bad
    bne .store
.clear_lane:
    lda #0
.store:
    sta asm_bounded_capacities,y
    ldx #4
-   lsr .wire+1
    ror .wire
    dex
    bne -
    iny
    cpy #max_args+1
    bne .lane
    lda .marker
    cmp #typed_body_marker+4*max_bodies
    bcc .finish
    cmp #asm_discarded_marker
    beq .finish
    tax
    ldy #0
.save_alias:
    lda asm_bounded_capacities,y
    sta bounded_signature_rows-typed_body_marker,x
    inx
    iny
    cpy #max_args+1
    bne .save_alias
.finish:
    lda asm_bounded_capacities
    ora asm_bounded_capacities+1
    ora asm_bounded_capacities+2
    ora asm_bounded_capacities+max_args
    sta asm_bounded_call_mode
    lda #0
    rts
.ordinary:
    lda #0
    sta asm_bounded_call_mode
    ; An unresolved raw string signature cannot bypass marshalling.
    ldx #max_args+1
.check_wire:
    lda .wire
    and #15
    cmp #typed_bounded_string_argument
    beq .bad
    ldy #4
-   lsr .wire+1
    ror .wire
    dey
    bne -
    dex
    bne .check_wire
    lda #0
    rts
.bad:
    lda #err_syntax
    rts
.marker: !byte 0
.wire: !word 0
asm_bounded_capacities: !fill max_args+1,0

!zone asm_emit_bounded_direct
asm_emit_bounded_direct:
    lda #0
    sta asm_bounded_in_prepared
    sta asm_bounded_old_words
    lda asm_bounded_call_mode
    bne asm_emit_bounded_call
    lda abi_call_type
    cmp #typed_record_value_result
    bne +
    jsr asm_result_destination_ram
+   jsr abi_call_typed_direct
    lda #0
    rts
asm_emit_bounded_call:
    lda #object_string_value
    jsr require_control_version
    lda #emit_string_checkpoint
    jsr asm_emit_string_operation
    jsr abi_add_word_depth
    lda asm_bounded_capacities+max_args
    beq .record_result
    jsr .destination
    ldx asm_bounded_capacities+max_args
    lda #emit_string_reservation
    jsr asm_emit_string_operation
    ldx asm_bounded_capacities+max_args
    lda #emit_string_result_arguments
    jsr asm_emit_string_operation
    jsr abi_add_word_depth       ; saved result address
    jsr abi_add_word_depth       ; hidden destination shape and bound
    jsr abi_add_word_depth
    jmp .start_arguments
.record_result:
    lda abi_call_type
    cmp #typed_record_value_result
    bne .start_arguments
    jsr asm_result_destination_ram
.start_arguments:
    jsr abi_known_depth
    sta .entry_depth
    lda #0
    sta .ordinal
.next:
    jsr abi_next_argument_kind
    beq .invoke
    ldx .ordinal
    inc .ordinal
    ldy asm_bounded_in_prepared
    beq .direct
    jsr asm_emit_prepared_argument
    jmp .next
.direct:
    pha
    jsr asm_space
    cmp #','
    bne .bad
    jsr asm_step
    pla
    ldx .ordinal
    dex
    ldy asm_bounded_capacities,x
    bne .bounded
    cmp #typed_argument_byte_pointer
    bcs .reference
    sta abi_expected_scalar
    jsr abi_read_expected_operand
    jmp .next
.reference:
    jsr asm_value_call_argument
    jmp .next
.bounded:
    jsr .actual
    jmp .next
.bad:
    jmp abi_call_error
.invoke:
    lda asm_bounded_in_prepared
    beq +
    lda .ordinal
    cmp abi_prepared_count
    bne .bad
    jsr asm_clear_prepared
+
    lda abi_depth
    sec
    sbc .entry_depth
    lsr
    ldx asm_bounded_capacities+max_args
    beq .scalar_or_record
    clc
    adc #2
    sta abi_call_arity
    lda #type_procedure
    sta abi_call_type
    jsr .guard
    jsr abi_emit_call
    ; Pull the saved result address and push its source descriptor above
    ; the destination words that were captured before the actuals.
    lda #$68                    ; PLA / TAX / PLA
    jsr asm_put
    lda #$aa
    jsr asm_put
    lda #$68
    jsr asm_put
    dec abi_depth
    dec abi_depth
    ldx asm_bounded_capacities+max_args
    lda #emit_string_reference
    jsr asm_emit_string_operation
    jsr abi_add_word_depth
    jsr abi_add_word_depth
    jsr .guard
    jsr asm_bounded_copy
    jmp .release
.scalar_or_record:
    sta abi_call_arity
    jsr .guard
    jsr asm_result_emit_call
.release:
    lda #emit_string_release_word
    jsr asm_emit_string_operation
    dec abi_depth
    dec abi_depth
    lda asm_bounded_old_words
    beq +
    ldx abi_call_type
    jsr abi_cleanup_words
+
    lda #0
    rts
.destination:
    jsr asm_space
    cmp #'='
    bne .bad_destination
    jsr asm_step
    cmp #'>'
    bne .bad_destination
    jsr asm_step
    jsr .read_string
    jsr abi_load_reference_word
    ldy scratch_offset
    lda #array_string_reference_copy
    jsr emit_reference_mask
    sty scratch_offset
    jmp abi_push_loaded_reference
.bad_destination:
    jmp abi_call_error
.actual:
    sty .actual_capacity
    jsr .read_string
    ldy .actual_capacity
asm_emit_bounded_snapshot = *
    sty .actual_capacity
    tya
    tax
    lda #emit_string_reservation
    jsr asm_emit_string_operation
    ldx .actual_capacity
    lda #emit_string_reference
    jsr asm_emit_string_operation
    jsr abi_add_word_depth
    jsr abi_add_word_depth
    ldx #frame_string_bound
    lda #emit_string_copy_destination
    jsr asm_emit_string_operation
    jsr abi_add_word_depth
    jsr abi_add_word_depth
    lda asm_bounded_in_prepared
    beq .direct_source
    ldx .ordinal
    dex
    jsr asm_replay_prepared_words
    jmp .write_snapshot
.direct_source:
    jsr abi_push_reference
.write_snapshot:
    jsr .guard
    jmp asm_bounded_copy
.read_string:
    jsr abi_read_reference
    cmp #signature_array|signature_string
    beq +
    jmp abi_call_error
+   rts
.guard:
    lda #emit_string_skip_faulted_call
    jmp asm_emit_string_operation
.entry_depth: !byte 0
.ordinal: !byte 0
.actual_capacity: !byte 0

asm_emit_string_operation:
    ldy scratch_offset
    jsr emit_string_value_operation
    sty scratch_offset
    rts

!source "string-value-emit.asm"
!source "native-asm-bounded-prepared.asm"

!ifdef native_fixed_array_compiler {
    ; The packer verifies this in-place overlap with the decoder's byte order.
    !if * > asm_bounded_stock_end { !error "Assembly bounded worker crosses its high RAM loan" }
} else {
    !if * > asm_bounded_stock_stage { !error "Assembly bounded worker crosses its packed staging" }
}
