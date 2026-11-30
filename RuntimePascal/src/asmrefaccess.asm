; The checked wide provider receives mode, bound, handle/index, and value.
; Preserve a store value on page one while forming the provider arguments.
!zone abi_access_reference
abi_load_reference:
    lda #0
    beq abi_access_reference
abi_store_reference:
    lda #$80
abi_access_reference:
    sta .write
    jsr asm_space
    lda asm_cursor
    sta pending_import_source
    lda asm_cursor+1
    eor #>source
    sta pending_import_source+1
    jsr abi_read_reference
    bpl +
    jmp abi_call_error
+   and #signature_array_mask
    ldx #type_byte
    cmp #signature_pointer|signature_pointer_word
    beq .word
    cmp #signature_array|signature_array_word
    bne .width
.word:
    inx
.width:
    stx .width_value
    lda .write
    beq .shape
    cpx #type_word
    beq .save_word
    jsr abi_push_register_byte
    jmp .saved
.save_word:
    jsr abi_push_register_word
.saved:
    jsr abi_add_word_depth
.shape:
    lda abi_source_reference_words
    cmp #2
    beq .indexed
    lda .width_value
    lsr
    eor #array_pointer_read|array_pointer_borrowed
    ora .write
    tay
    lda #0
    jsr abi_push_literal_word
    jsr abi_push_literal_zero
    jsr abi_load_reference_word
    jsr .push_word
    jmp .value
.indexed:
    jsr abi_load_reference_word
    lda .write
    beq +
    ldy scratch_offset
    jsr emit_reference_mask
    sty scratch_offset
+   jsr .push_word
    jsr abi_push_reference_bound
    jsr asm_space
    cmp #','
    beq +
    jmp abi_call_error
+   jsr asm_step
    jsr abi_read_scalar_operand
.value:
    lda .write
    beq .read
    lda #7                        ; high byte below three stack words
    sta parameter_offset
    ldy scratch_offset
    jsr load_stack_word
    sty scratch_offset
    jsr .push_word
    lda #5
    ldx #type_procedure
    ldy #18*8
    bne .call
.read:
    jsr abi_push_literal_zero
    lda #4
    ldx .width_value
    ldy #16*8
.call:
    sta abi_call_arity
    stx abi_call_type
    lda .width_value
    lsr
    bcs .key
    tya
    adc #8
    tay
.key:
    jsr make_array_key
    lda .width_value
    ora #4*4
    sta import_name+16
    jsr abi_intern_current_key
    sta abi_call_fixup
    lda #0
    sta abi_target_lo
    sta abi_target_hi
    jmp abi_emit_call
.push_word:
    jsr abi_push_register_word
    jmp abi_add_word_depth
.write: !byte 0
.width_value: !byte 0
