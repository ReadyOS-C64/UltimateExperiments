; Calls share Pascal's typed keys, relocations and caller cleanup.
!zone abi_call
abi_call:
    jsr abi_require_no_prepared
    jsr abi_call_lookup
    lda abi_call_arity
    sta .remaining
    beq .emit
.argument:
    jsr asm_space
    cmp #','
    bne .bad
    jsr asm_step
    lda .remaining
    cmp abi_call_reference_words
    beq .reference
    jsr abi_read_scalar_operand
    dec .remaining
    bne .argument
    beq .emit
.reference:
    jsr abi_read_reference
    jsr abi_match_reference
    bne .bad
    jsr abi_push_reference
.emit:
    jmp abi_emit_call
.bad:
    jmp abi_call_error
.remaining: !byte 0

; Marshal a literal, local, or scalar parameter as one ABI word.
!zone abi_read_scalar_operand
abi_read_scalar_operand:
    jsr asm_space
    cmp #'#'
    bne .named
    jsr asm_step
    jsr asm_expression
    lda asm_fixup
    ora asm_has_label
    bne .bad
    lda asm_number_low
    ldy asm_number_high
    jmp abi_push_literal_word
.named:
    jsr abi_read_name
    jsr abi_find_local
    bcs .parameter
    jsr abi_scalar_local_id
    bne .load
.parameter:
    jsr abi_find_arg
    bcs .bad
    jsr abi_require_scalar_slot
    txa
.load:
    jsr abi_load_word
    jsr abi_push_register_word
    jmp abi_add_word_depth
.bad:
    jmp abi_call_error

abi_push_literal_zero:
    lda #0
    tay
abi_push_literal_word:
    sty .high+1
    jsr abi_immediate
    lda #$48
    jsr asm_put
.high:
    lda #0
    jsr abi_immediate
    lda #$48
    jsr asm_put
    jmp abi_add_word_depth

abi_prepare_word:
    jsr abi_require_before_reference
    jsr abi_push_register_word
    jmp abi_prepared_add
abi_prepare_byte:
    jsr abi_require_before_reference
    jsr abi_push_register_byte
abi_prepared_add:
    lda abi_prepared
    cmp #max_args
    bcs abi_call_error
    inc abi_prepared

abi_add_word_depth:
    jsr abi_known_depth
    cmp #63
    bcs abi_call_error
    clc
    adc #2
    sta abi_depth
    rts

abi_push_register_byte:
    lda #$48
    jsr asm_put
    lda #0
    jsr abi_immediate
    lda #$48
    jmp asm_put

abi_push_register_word:
    lda #$48
    jsr asm_put
    lda #$8a
    jsr asm_put
    lda #$48
    jmp asm_put

abi_call_prepared:
    jsr abi_call_lookup
    lda abi_call_arity
    cmp abi_prepared
    bne abi_call_error
    lda abi_prepared_reference
    jsr abi_match_reference
    bne abi_call_error
    lda #0
    sta abi_prepared
    sta abi_prepared_reference
    jmp abi_emit_call

abi_require_no_prepared:
    lda abi_prepared
    bne abi_call_error
    rts

abi_call_error:
    jmp asm_syntax

!zone abi_emit_call
abi_emit_call:
    ldx abi_target_lo
    ldy abi_target_hi
    lda abi_call_fixup
    jsr abi_emit_jsr
    lda abi_call_arity
    ldx abi_call_type
abi_cleanup_words:
    sta emitted_args
    asl
    sta .bytes+1
    jsr abi_known_depth
    sec
.bytes:
    sbc #0
    sta abi_depth
    txa
    and #signature_type_mask
    sta emit_type
    ldy scratch_offset
    jsr emit_call_cleanup
    sty scratch_offset
    rts

abi_emit_jsr:
    sta asm_fixup
    stx asm_number_low
    sty asm_number_high
    lda #$20
    jsr asm_put
    jsr asm_write_low
    jmp asm_write_high

!zone abi_call_lookup
abi_call_lookup:
    jsr asm_space
    lda asm_cursor
    sta pending_import_source
    lda asm_cursor+1
    eor #>source
    sta pending_import_source+1
    jsr abi_read_name
    jsr asm_space
    cmp #'.'
    bne +
    jmp .qualified
+
    jsr abi_find_routine
    bcs .alias
.local:
    lda abi_entry_lo,x
    sta abi_target_lo
    lda abi_entry_hi,x
    sta abi_target_hi
    lda #rel_local_call
    sta abi_call_fixup
    lda asm_pass
    beq +
    lda slot_bits,x
    ldy body_index
    ora body_calls,y
    sta body_calls,y
+   lda body_types,x
    beq .missing
    jmp .signature
.alias:
    lda #<externs
    ldy #>externs
    ldx extern_count
    jsr abi_match_name
    bcs .used
    stx .alias_index
    txa
    asl
    asl
    asl
    asl
    adc .alias_index
    tay
    ldx #0
.alias_key:
    lda extern_keys,y
    sta import_name,x
    iny
    inx
    cpx #17
    bne .alias_key
    jmp .external
.qualified:
    jsr abi_qualified_name
    jsr qualified_signature
    jmp .resolved
.used:
    jsr abi_call_match_name
    jsr abi_search_used
.resolved:
    bcs .missing
    sta import_name+16
.external:
    lda #0
    sta abi_target_lo
    sta abi_target_hi
    sta abi_call_fixup
    lda asm_pass
    beq .external_type
    jsr abi_intern_current_key
    sta abi_call_fixup
.external_type:
    lda import_name+16
.signature:
    sta abi_call_type
    and #signature_array_mask
    cmp #signature_string        ; a provider-only four-word signature
    beq .unsupported
    sta abi_call_reference
    jsr abi_reference_words
    sty abi_call_reference_words
    lda abi_call_type
    and #signature_arity_mask
    lsr
    lsr
    sta abi_call_arity
    rts
.missing:
    jmp abi_name_error
.unsupported:
    jmp abi_call_error
.alias_index: !byte 0

abi_intern_current_key:
    lda #<import_name
    sta import_read+1
    lda #>import_name
    sta import_read+2
    jmp intern_key

abi_qualified_name:
    ldx #7
-   lda asm_name,x
    sta import_name,x
    dex
    bpl -
    jsr asm_step
    jsr abi_read_name
    ; Fall through.

; Parser lookup compares the symbol directly in the normalized key.
abi_call_match_name:
    ldx #7
-   lda asm_name,x
    sta ident,x
    dex
    bpl -
    rts

!zone abi_search_used
abi_search_used:
    +search_used_routines 1

asm_ambiguous_call:
    lda pending_import_source
    sta error_at
    sta source_error_offset
    lda pending_import_source+1
    sta error_at+1
    sta source_error_offset+1
    lda #1
    sta source_diagnostic
    lda #err_ambiguous_use
    jmp abort_emit

!zone abi_find_routine
abi_find_routine:
    ; Public names are in ten-byte export records, private names in
    ; eight-byte rows indexed by body ordinal.
    lda #10
    sta abi_name_stride
    lda #<exports
    ldy #>exports
    ldx m_exports
    jsr abi_match_name
    lda #8
    sta abi_name_stride
    bcc .found
    lda m_exports
    asl
    asl
    asl
    adc #<private_names
    ldy #>private_names
    pha
    lda body_count
    sec
    sbc m_exports
    tax
    pla
    jsr abi_match_name
    bcs .done
    txa
    adc m_exports                ; the successful name match cleared carry
    tax
.found:
    clc
.done:
    rts

!zone abi_routine_value
abi_routine_value:
    jsr asm_step
    jsr abi_read_routine
    lda #1
    sta asm_needs_symbols
    lda asm_pass
    bne .value
    sta asm_number_low
    sta asm_number_high
    lda abi_address_seen
    bne .done
    inc abi_address_seen
    inc asm_replay_needed
.done:
    rts
.value:
    lda abi_entry_lo,x
    sta asm_number_low
    lda abi_entry_hi,x
    sta asm_number_high
    rts

abi_read_routine:
    jsr abi_read_name
    jsr abi_find_routine
    bcc +
    jmp asm_symbol_syntax
+   rts

; Private bodies were checked before layout. All-public modules use
; the call masks gathered during final emission.
!zone abi_check_calls
abi_check_calls:
    lda body_count
    cmp m_exports
    bne +
    jsr mark_public_roots
+   jmp asm_prune_initializers

; Native Assembly retains extern names across graph and layout passes.
; Reuse the idle Pascal statement ranges for native routine offsets.
abi_entry_lo = body_stmts
abi_entry_hi = body_stmt_end
