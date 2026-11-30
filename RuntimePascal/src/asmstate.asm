; Scalar declarations and their synthetic accessors share Pascal's
; lowering. Aggregate and pointer operations have separate providers.
!zone abi_initialize_state
abi_initialize_state:
    inc asm_layout_loaded
    jmp asm_bind_abi_hooks

!zone abi_emit_state_body
abi_emit_state_body:
    pha
    and #$7f
    tax
    dex
    jsr abi_mark_live_variable
    lda abi_arg_count
    sta emit_arity
    lda result_type
    sta emit_type
    lda #0
    sta argument_stack
    ldy scratch_offset
    pla
    jsr emit_state_export
    jsr emit_routine_return
    sty scratch_offset
    lda asm_end
    sta asm_cursor
    lda asm_end+1
    sta asm_cursor+1
    inc abi_returned
    rts

!zone abi_load_state
abi_load_state:
    jsr abi_find_state
    ldy scratch_offset
    bcs .external
    txa
    jsr load_variable_id
    jmp .done
.external:
    lda #0
    jsr emit_external_state_key
.done:
    sty scratch_offset
    rts

!zone abi_store_state
abi_store_state:
    jsr abi_find_state
    bcs .external
    stx abi_store_id
    lda var_kinds,x
    and #var_boolean
    beq +
    jsr abi_normalize_boolean
+   ldx abi_store_id
    inx
    txa
    ldy scratch_offset
    jsr store_variable
    jmp .done
.external:
    lda external_state_key+16
    bpl +
    jsr abi_normalize_boolean
+   lda emit_type
    cmp #type_word
    beq .word
    jsr abi_push_register_byte
    jmp .setter
.word:
    jsr abi_push_register_word
.setter:
    ldy scratch_offset
    lda #4
    jsr emit_external_state_key
    lda #1
    sta emitted_args
    lda #type_procedure
    sta emit_type
    jsr emit_call_cleanup
.done:
    sty scratch_offset
    rts

; X names an owned variable with C clear. C set selects the external
; getter key. Either path exposes the ordinary byte/word width in Emit.
!zone abi_find_state
abi_find_state:
    jsr asm_space
    lda asm_cursor
    sta pending_import_source
    lda asm_cursor+1
    eor #>source
    sta pending_import_source+1
    jsr abi_read_name
    jsr asm_space
    cmp #'.'
    beq .qualified
    jsr abi_find_variable
    bcs .missing
    lda var_kinds,x
    and #var_external
    bne .alias
    lda var_kinds,x
    and #var_array|var_pointer|var_string
    beq +
    jmp asm_pending
+   lda var_kinds,x
    and #signature_type_mask
    sta emit_type
    clc
    rts
.alias:
    txa
    jsr variable_key_offset
    ldy #0
-   lda asm_state_keys,x
    sta external_state_key,y
    inx
    iny
    cpy #17
    bne -
    lda external_state_key+16
    jmp .width
.qualified:
    jsr abi_qualified_name
    jsr qualified_variable_type
    bcs .missing
    sta external_state_key+16
    ldx #15
-   lda import_name,x
    sta external_state_key,x
    dex
    bpl -
    lda external_state_key+8
    ora #$80
    sta external_state_key+8
    lda external_state_key+16
.width:
    and #signature_type_mask
    sta emit_type
    sec
    rts
.missing:
    jmp abi_name_error
