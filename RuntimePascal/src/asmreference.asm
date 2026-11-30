; The final borrowed argument has a packed kind. A pointer consumes
; one stack word, and an open array or string has shape and bound words.
abi_reference_words:
    ldy #0
    cmp #0
    beq .done
    iny
    and #signature_array
    beq .done
    iny
.done:
    rts

!zone abi_current_reference
abi_parameter_reference_kind:
    ldy body_index
    lda body_types,y
    and #signature_array_mask
    rts

abi_first_reference_slot:
    jsr abi_reference_words
    tya
    eor #$ff
    sec
    adc abi_arg_count
    rts

abi_require_scalar_slot:
    jsr abi_parameter_reference_kind
    jsr abi_first_reference_slot
    sta .first_reference+1
    txa
.first_reference:
    cmp #0
    bcc .done
    jmp abi_call_error
.done:
    rts

!zone abi_read_reference
abi_read_reference:
    jsr asm_space
    cmp #'@'
    beq .address
    jsr abi_read_name
    jsr abi_find_arg
    bcs .owned
    stx abi_reference_slot
    jsr abi_parameter_reference_kind
    sta abi_source_reference
    jsr abi_first_reference_slot
    sty abi_source_reference_words
    cmp abi_reference_slot
    bne .bad
    lda abi_source_reference
    beq .bad
    rts
.bad:
    jmp abi_call_error
.owned:
    jsr load_asm_owned
    jmp abi_named_owned
.address:
    jsr asm_step
    jsr abi_read_name
    jsr load_asm_owned
    jmp abi_address_owned

abi_load_reference_word:
    lda abi_reference_slot
    bpl +
    jmp abi_capture_owned
+   jmp abi_load_word

abi_push_reference:
    jsr abi_load_reference_word
    jsr abi_push_register_word
    jsr abi_add_word_depth
    lda abi_source_reference_words
    cmp #2
    bne +
    jmp abi_push_reference_bound
+   rts

abi_push_reference_bound:
    lda abi_reference_slot
    bpl +
    jmp abi_push_owned_bound
+   clc
    adc #1
    jsr abi_load_word
    jsr abi_push_register_word
    jmp abi_add_word_depth

abi_call_capture:
    jsr abi_push_literal_zero
    ldy #17*8
    jsr make_array_key
    lda #4*4+type_word
    sta import_name+16
    jsr abi_intern_current_key
    ldx #0
    ldy #0
    jsr abi_emit_jsr
    lda #4
    ldx #type_word
    jmp abi_cleanup_words

abi_set_pointer:
    jsr load_asm_pointer
    jmp abi_assign_pointer

abi_require_before_reference:
    lda abi_prepared_reference
    beq +
    jmp abi_call_error
+   rts

abi_prepare_reference:
    jsr abi_require_before_reference
    jsr abi_read_reference
    sta abi_prepared_reference
    lda abi_prepared
    clc
    adc abi_source_reference_words
    cmp #max_args+1
    bcc +
    jmp abi_call_error
+   sta abi_prepared
    jmp abi_push_reference

abi_call_reference: !byte 0
abi_call_reference_words: !byte 0
abi_prepared_reference: !byte 0
abi_source_reference: !byte 0
abi_source_reference_words: !byte 0
abi_reference_slot: !byte 0


; Nil can fill a pointer slot of either width. Keep it distinct from
; a scalar zero and from the two-word aggregate descriptors.
abi_nil_kind = $80
!zone abi_match_reference
abi_match_reference:
    cmp #abi_nil_kind
    bne .typed
    lda abi_call_reference
    and #signature_array|signature_pointer
    cmp #signature_pointer
    rts
.typed:
    cmp abi_call_reference
    rts
