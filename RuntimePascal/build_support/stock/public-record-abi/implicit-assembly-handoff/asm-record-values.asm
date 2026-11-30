; Assembly value arguments carry the declaration ordinal in the low
; nibble. Pointer kinds and ordered value slots remain distinct.
* = asm_value_worker_ram
    jmp abi_value_frame_end
    jmp abi_value_call_argument
    jmp abi_value_prepare

!zone abi_value_frame_end
abi_value_frame_end:
    cmp #abi_value_record
    bcc .ordinary
    cmp #abi_nominal_record
    bcc .value
.ordinary:
    inx
    cmp #typed_argument_byte_array
    bcc .done
    cmp #typed_argument_var_word
    bcs .done
    inx
.done:
    rts
.value:
    jsr abi_enable_value_guard
    tya
    pha
    lda abi_typed_kinds,y
    jsr abi_value_leaf_count
    tax
    pla
    tay
    txa
    clc
    adc abi_typed_slots,y
    tax
    rts

; Canonical type materialization and publication still use this Parse
; helper operand after the surrounding pages are checked out. Emit the
; stack-copy template from the space before the operand.
!ifdef native_assembly_record_results {
!zone asm_record_copy_emit_loop
asm_record_copy_emit_loop:
-   lda asm_record_copy_code,x
    jsr asm_put
    inx
    cpx #asm_record_copy_clear
    bne .next
asm_record_copy_skip:
    ldx #0
.next:
    cpx #asm_record_copy_size
    bne -
    jmp asm_record_copy_branch
    !if hosted = 0 {
        !source "asm-record-raw-return.asm"
    }
}
!fill record_import_field_floor-*,0
!byte 0

!zone abi_value_call_argument
abi_value_call_argument:
    cmp #abi_value_record
    bcc .reference
    cmp #abi_nominal_record
    bcs .reference
    sta abi_call_reference
    jsr abi_read_value
    jsr abi_value_match_argument
    bne abi_value_error
    jmp abi_push_forwarded_value
.reference:
    jsr abi_reference_wire_kind
    sta abi_call_reference
    jsr abi_read_reference
    jsr abi_match_reference
    bne abi_value_error
    jmp abi_push_reference

abi_value_prepare:
    jsr asm_space
    ora #$20
    sec
    sbc #'a'
    cmp #'z'-'a'+1
    bcc .argument
    jmp abi_prepare_word
.argument:
    jsr abi_read_value
    jsr abi_remember_prepared_kind
    jsr abi_push_forwarded_value
    lda abi_prepared
    clc
    adc abi_value_words
    sta abi_prepared
    rts

!zone abi_read_value
abi_read_value:
    lda #0
    sta abi_value_source_key
    jsr abi_read_name
    jsr abi_find_arg
    bcc .argument
    jmp abi_read_stored_value
.argument:
    bit abi_typed_frame
    bpl abi_value_error
    lda abi_typed_slots,x
    sta abi_value_slot
    lda abi_typed_kinds,x
    pha
    and #$f0
    cmp #abi_value_record
    beq .forwarded
    cmp #abi_nominal_record
    bne abi_value_error
    pla
    jmp abi_read_borrowed_value
.forwarded:
    pla
    pha
    jsr abi_value_leaf_count
    sta abi_value_words
    pla
    rts

abi_value_error:
    jmp abi_call_error

!zone abi_push_forwarded_value
abi_push_forwarded_value:
    lda abi_value_source_key
    beq .frame
    jmp abi_push_stored_value
.frame:
    jsr abi_setup_frame
    lda abi_value_words
    asl
    clc
    adc abi_depth
    cmp #65
    bcs abi_value_error
    sta abi_depth
    lda abi_value_slot
    jsr parameter_stack_offset
!ifdef native_assembly_record_results {
    inc parameter_offset          ; begin on the low byte and walk down the frame
}
    ldy scratch_offset
    jsr emit_stack_index
    lda #$a0                     ; LDY #leaf count
    jsr put
    lda abi_value_words
    jsr put
    ldx #0
.byte:
    lda .loop,x
    jsr put
    inx
    cpx #.end-.loop
    bne .byte
    sty scratch_offset
    rts
.loop:
!ifndef native_assembly_record_results {
    !byte $e8                     ; INX to the low byte
}
    !byte $bd,0,1,$48            ; LDA $0100,X / PHA
    !byte $ca,$bd,0,1,$48        ; DEX / LDA $0100,X / PHA
!ifndef native_assembly_record_results {
    !byte $ca                     ; move to the next low byte before its high byte
}
    !byte $ca,$88,$d0,.loop-.end ; DEX / DEY / BNE loop
.end:

; The field lists are packed in declaration order. Walk each child
; separately, including repeated occurrences of the same declaration.
!zone abi_value_leaf_count
abi_value_leaf_count:
    and #15
    asl
    asl
    tax
    lda #0
    sta abi_value_count
    sta abi_value_mask
    ldy declaration_shapes,x
    lda declaration_shapes+1,x
    tax
    tya
    jsr .fields
    lda abi_value_count
    rts
.fields:
    sta .first+1
.field:
    txa
    sec
    sbc #record_field_size
    tax
    ldy record_names+record_field_child,x
    bne .child
    inc abi_value_count
    lda abi_value_count
    cmp #9
    bcc +
    jmp abi_value_error
+
    lda record_names+record_field_offset,x
    asl
    rol abi_value_mask
.first:
    cpx #0
    bne .field
    rts
.child:
    txa
    pha
    lda .first+1
    pha
    ldx declaration_shapes,y
    lda declaration_shapes-1,y
    jsr .fields
    pla
    sta .first+1
    pla
    tax
    jmp .first

!zone abi_value_guard
abi_enable_value_guard:
    ; The packed ABI has already been checked and decoded. Keep its
    ; original three-byte local-count instruction in the stock image.
    lda abi_value_guard_route
    cmp #$20
    beq abi_value_guard_installed
    lda #<abi_value_guard
    sta abi_value_guard_route+1
    lda #>abi_value_guard
    sta abi_value_guard_route+2
    lda #$20
    sta abi_value_guard_route
abi_value_guard_installed:
    rts

abi_value_guard:
    ; Return the local count to the ordinary entry path. Only a wide
    ; frame without locals needs a guard emitted from this worker.
    lda emit_local_count
    bne .done
    lda abi_arg_count
    cmp #2*max_args+1
    bcc .empty
    jsr abi_value_stack_guard
.empty:
    lda #0
.done:
    rts

!zone abi_value_stack_guard
abi_value_stack_guard:
    lda #$20                     ; JSR stack guard / BCS +1 / RTS
    jsr asm_put
    lda #rel_stack_guard
    sta asm_fixup
    jsr asm_record_fixup
    lda #0
    sta asm_fixup
    ldx #0
.byte:
    lda .tail,x
    jsr asm_put
    inx
    cpx #.end-.tail
    bne .byte
    rts
.tail: !byte 0,0,$b0,1,$60
.end:

abi_value_slot: !byte 0
abi_value_words: !byte 0
abi_value_count: !byte 0
abi_value_mask: !byte 0

!zone abi_normalize_borrowed_value
abi_normalize_borrowed_value:
    ldy scratch_offset
    ldx #0
.emit:
    lda .shape,x
    jsr put
    inx
    cpx #.end-.shape
    bne .emit
    sty scratch_offset
    rts
.shape:
    ; Convert captured pointer page bits into captured array page bits.
    ; Keep the high bit so frame and state handles fail the arena check.
    !byte $48,$8a,$49,1,$29,$bf,$aa,$68
.end:

abi_storage_guard_template:
    !byte $b0,8,$ba,$8a,$18,$69 ; BCS above cleanup / TSX / TXA / CLC / ADC
abi_storage_guard_discard:
    !byte 0,$aa,$9a,$60          ; bytes / TAX / TXS / RTS
abi_storage_guard_end:

!if * > asm_signed_worker_ram { !error "Assembly value worker overlaps signed lookup" }
