; Raw absolute addressing resolves a byte in private scalar state.
; The existing managed near relocation keeps the published slot movable.
!zone abi_near_operand
abi_near_operand:
    jsr asm_step
    jsr abi_read_name
    jsr abi_find_variable
    bcs .bad
    lda var_kinds,x
    cmp #type_word+1
    bcs .bad
    txa
    asl
    sta asm_number_low
    jsr asm_space
    cmp #'+'
    bne .record
    lda var_kinds,x
    cmp #type_word
    bne .bad
    jsr asm_step
    jsr asm_space
    cmp #'1'
    bne .bad
    jsr asm_step
    inc asm_number_low
.record:
    lda #0
    sta asm_number_high
    lda #rel_near_var
    sta asm_fixup
    lda #object_raw_near
    jsr require_control_version
    ldx #6
    jmp asm_address_mode
.bad:
    jmp asm_symbol_syntax

; All runtime code emitted here uses the same ABI as Pascal. The tool is
; optional and never runs at DLL invocation time.
asm_label_depth = asm_label_hi+asm_max_labels
!if asm_label_depth+asm_max_labels > asm_pending_relocations { !error "label depths overlap pending fixups" }

!zone asm_install_abi_hooks
asm_install_abi_hooks:
    jsr asm_bind_abi_hooks
    jmp abi_enter_body
asm_bind_abi_hooks:
    lda #<asm_pending_relocations
    sta record_operand_low+1
    lda #<(asm_pending_relocations+1)
    sta record_operand_kind+1
    lda #>asm_pending_relocations
    sta record_operand_low+2
    sta record_operand_kind+2
    ldx #0
    ldy #1
.bind:
    lda .hooks_lo,x
    sta asm_enter_body,y
    iny
    lda .hooks_hi,x
    sta asm_enter_body,y
    iny
    iny
    inx
    cpx #8
    bne .bind
    rts
.hooks_lo: !byte <abi_enter_body,<abi_before_code,<abi_track_opcode,<abi_end_body
    !byte <abi_capture_depth,<abi_check_branch,<abi_raw_branch,<abi_check_calls
.hooks_hi: !byte >abi_enter_body,>abi_before_code,>abi_track_opcode,>abi_end_body
    !byte >abi_capture_depth,>abi_check_branch,>abi_raw_branch,>abi_check_calls

abi_enter_body:
    ldx body_index
    lda asm_pass
    bne +
    lda code_page
    sta abi_entry_hi,x
    lda scratch_offset
    sta abi_entry_lo,x
+   ldx body_index
    lda slot_bits,x
    and abi_bodies
    sta abi_tracking
    lda body_types,x
    and #signature_arity_mask
    lsr
    lsr
    sta abi_arg_count
    lda body_types,x
    and #signature_type_mask
    sta result_type
    lda #0
    sta emit_local_count
    sta abi_depth
    sta abi_frame_open
    sta abi_returned
    sta abi_prepared
    sta abi_prepared_reference
    ldx body_index
    lda state_bodies,x
    beq +
    jmp abi_emit_state_body
+   rts

!zone asm_abi_directive
asm_abi_directive:
    lda #<.names
    ldy #>.names
    ldx #17
    jsr abi_match_name
    bcc +
    jmp asm_symbol_syntax
+
    cpx #16
    beq .keep
    stx .action
    ldx body_index
    lda slot_bits,x
    bit abi_bodies
    bne +
    ora abi_bodies
    sta abi_bodies
    lda #1
    sta asm_replay_needed
    sta asm_needs_symbols
+   ldx .action
    lda .entries_lo,x
    sta .dispatch+1
    lda .entries_hi,x
    sta .dispatch+2
    cpx #0                       ; .local declares without emitting
    beq .dispatch
    jsr abi_before_code
.dispatch:
    jmp abi_declare_local
.keep:
    jmp abi_read_routine
.action: !byte 0
.names:
    !text "local",0,0,0,"loadarg",0,"load",0,0,0,0,"store",0,0,0
    !text "return",0,0,"depth",0,0,0
    !text "call",0,0,0,0,"prepare",0,"prepbyte","callprep"
    !text "loadvar",0,"storevar","prepref",0,"loadref",0,"storeref","setptr",0,0,"keep",0,0,0,0
.entries_lo: !byte <abi_declare_local,<abi_load_arg,<abi_load_local,<abi_store_local,<abi_return,<abi_assert_depth
    !byte <abi_call,<abi_prepare_word,<abi_prepare_byte,<abi_call_prepared,<abi_load_state,<abi_store_state,<abi_prepare_reference,<abi_load_reference,<abi_store_reference,<abi_set_pointer
.entries_hi: !byte >abi_declare_local,>abi_load_arg,>abi_load_local,>abi_store_local,>abi_return,>abi_assert_depth
    !byte >abi_call,>abi_prepare_word,>abi_prepare_byte,>abi_call_prepared,>abi_load_state,>abi_store_state,>abi_prepare_reference,>abi_load_reference,>abi_store_reference,>abi_set_pointer

!zone abi_declare_local
abi_declare_local:
    lda abi_frame_open
    bne abi_bad
    ldx emit_local_count
    cpx #max_routine_locals
    bcc +
    jmp emit_limit
+
    jsr abi_read_name
    jsr abi_find_arg
    bcc abi_bad
    jsr abi_find_local
    bcc abi_bad
    lda emit_local_count
    asl
    asl
    asl
    tay
    ldx #0
.copy:
    lda asm_name,x
    sta abi_local_names,y
    iny
    inx
    cpx #8
    bne .copy
    beq .type
abi_bad:
    jmp asm_syntax
.type:
    jsr asm_space
    cmp #':'
    bne abi_bad
    jsr asm_step
    jsr asm_space
    cmp #'^'
    bne +
    jsr load_asm_pointer
    jmp abi_declare_pointer_local
+   jsr abi_read_name
    lda #<abi_scalar_types
    ldy #>abi_scalar_types
    ldx #5
    jsr abi_match_name
    bcs abi_bad
    lda .kinds,x
    ldx emit_local_count
    sta abi_local_types,x
    lda #0
    sta asm_number_low
    sta asm_number_high
    jsr asm_space
    cmp #'='
    bne .initial
    jsr asm_step
    jsr asm_expression
    lda asm_fixup
    ora asm_has_label
    bne abi_bad
.initial:
    ldx emit_local_count
    lda abi_local_types,x
    cmp #type_word
    beq abi_save_local_initial
    lda asm_number_high
    bne abi_bad
    lda abi_local_types,x
    bpl abi_save_local_initial
    lda asm_number_low
    cmp #2
    bcs abi_bad
abi_save_local_initial:
    lda asm_number_low
    sta abi_local_lo,x
    lda asm_number_high
    sta abi_local_hi,x
    inc emit_local_count
    rts
abi_scalar_types: !text "byte",0,0,0,0,"char",0,0,0,0,"word",0,0,0,0,"integer",0,"boolean",0
.kinds: !byte type_byte,type_byte,type_word,type_word,type_boolean

!zone abi_before_code
abi_before_code:
    lda #0
    sta abi_returned
    lda abi_frame_open
    bne .done
    inc abi_frame_open
    lda emit_local_count
    beq .done
    lda #$20                     ; JSR stack guard / BCS +1 / RTS
    jsr asm_put
    lda #rel_stack_guard
    sta asm_fixup
    jsr asm_record_fixup
    lda #0
    sta asm_fixup
    ldx #0
.guard:
    lda .tail,x
    jsr asm_put
    inx
    cpx #5
    bne .guard
    ldx #0
.push_local:
    lda abi_local_lo,x
    jsr abi_immediate
    lda #$48
    jsr asm_put
    lda abi_local_hi,x
    jsr abi_immediate
    lda #$48
    jsr asm_put
    inx
    cpx emit_local_count
    bne .push_local
.done:
    rts
.tail: !byte 0,0,$b0,1,$60

abi_immediate:
    pha
    lda #$a9
    jsr asm_put
    pla
    jmp asm_put

abi_read_name:
    jsr asm_space
    jsr asm_read_name
    lda asm_name_length
    bne +
    jmp abi_bad
+   rts

abi_find_arg:
    ldx body_index
    lda abi_argument_base,x
    ldy #>asm_parameters
    ldx abi_arg_count
    jmp abi_match_name
abi_argument_base:
!for .argument_body, 0, max_bodies-1 {
    !byte <(asm_parameters+.argument_body*max_args*8)
}
!if >asm_parameters <> >(asm_parameters+max_bodies*max_args*8-1) { !error "argument names cross a page" }

abi_find_local:
    lda #<abi_local_names
    ldy #>abi_local_names
    ldx emit_local_count
    ; Fall through.

; A/Y address eight-byte names, X is the number of names. Return the
; ordinal in X on a hit. This shares the token reader's folded names.
!zone abi_match_name
abi_match_name:
    sta .read+1
    sty .read+2
    stx .count
    lda #0
    sta .index
.next:
    lda .index
    cmp .count
    beq .missing
    ldy #0
    ldx #0
.compare:
    lda asm_name,x
.read:
    cmp $ffff,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldx .index
    clc
    rts
.skip:
    lda .read+1
    clc
    adc abi_name_stride
    sta .read+1
    bcc +
    inc .read+2
+   inc .index
    bne .next
.missing:
    sec
    rts
.index: !byte 0
.count: !byte 0
abi_name_stride: !byte 8

!zone abi_load_arg
abi_load_arg:
    jsr abi_read_name
    jsr abi_find_arg
    bcs abi_name_error
    jsr abi_require_scalar_slot
    txa
    bpl abi_load_word

abi_load_local:
    jsr abi_read_name
    jsr abi_find_local
    bcs abi_name_error
    jsr abi_scalar_local_id
abi_load_word:
    pha
    jsr abi_known_depth
    sta argument_stack
    lda abi_arg_count
    clc
    adc emit_local_count
    sta emit_arity
    ldy scratch_offset
    pla
    jsr load_parameter
    sty scratch_offset
    rts

abi_store_local:
    jsr abi_read_name
    jsr abi_find_local
    bcs abi_name_error
    stx abi_store_id
    lda abi_local_types,x
    and #signature_pointer
    bne abi_name_error
    lda abi_local_types,x
    bpl +
    jsr abi_normalize_boolean
    lda #type_byte
+
abi_store_local_value:
    sta emit_type
    jsr abi_known_depth
    clc
    adc #2                       ; preserve A and select the low byte
    sta argument_stack
    ldy scratch_offset
    lda abi_store_id
    ora #local_stack_tag
    jsr emit_frame_store
    sty scratch_offset
    rts
abi_store_id: !byte 0

abi_scalar_local_id:
    lda abi_local_types,x
    and #signature_pointer
    bne abi_name_error
    txa
    ora #local_stack_tag
    rts

abi_name_error:
    jmp asm_symbol_syntax

abi_return:
    jsr abi_require_balanced
    ldx body_index
    lda body_types,x
    bpl +
    jsr abi_normalize_boolean
+   ldy scratch_offset
    jsr emit_routine_return
    sty scratch_offset
    inc abi_returned
    rts

abi_end_body:
    lda abi_returned
    bne .done
    lda abi_tracking
    ora emit_local_count
    beq .raw
    jsr abi_before_code
    jmp abi_return
.raw:
    jmp asm_plain_end
.done:
    rts

abi_normalize_boolean:
    ldx #0                       ; CMP #1 / LDA #0 / ADC #0
-   lda abi_boolean_code,x
    jsr asm_put
    inx
    cpx #6
    bne -
    rts
abi_boolean_code: !byte $c9,1,$a9,0,$69,0

abi_require_balanced:
    jsr abi_require_no_prepared
    lda abi_tracking
    beq +
    jsr abi_known_depth
    cmp #0
    bne abi_stack_error
+   rts

abi_known_depth:
    lda abi_depth
    bmi abi_stack_error
    rts

abi_stack_error:
    jmp asm_syntax

abi_assert_depth:
    jsr abi_require_no_prepared
    jsr asm_byte_expression
    lda asm_fixup
    ora asm_has_label
    bne abi_stack_error
    lda asm_number_low
    cmp #65
    bcs abi_stack_error
    sta abi_depth
    rts

abi_capture_depth:
    jsr abi_require_no_prepared
    lda abi_depth
    sta asm_label_depth,x
    rts

!zone abi_check_branch
abi_check_branch:
    jsr abi_require_no_prepared
    lda abi_tracking
    beq .done
    jsr abi_known_depth
    cmp asm_label_depth,x
    bne abi_stack_error
.done:
    rts

abi_raw_branch:
    jsr abi_require_no_prepared
    lda abi_tracking
    beq +
    lda #$ff
    sta abi_depth
+   rts

!zone abi_track_opcode
abi_track_opcode:
    pha
    lda abi_tracking
    beq .done
    pla
    pha
    cmp #$20                     ; use .callprep for queued arguments
    beq .raw_call
    cmp #$60                     ; a framed body must release its frame
    beq .return
    cmp #$48                     ; PHA, PHP
    beq .push
    cmp #$08
    beq .push
    cmp #$68                     ; PLA, PLP
    beq .pop
    cmp #$28
    beq .pop
    cmp #$9a                     ; TXS
    beq .unknown
    cmp #$40                     ; RTI
    beq .unknown
    cmp #$4c                     ; opaque JMP
    beq .unknown
    cmp #$6c
    bne .done
.unknown:
    jsr abi_raw_branch
    jmp .done
.raw_call:
    jsr abi_require_no_prepared
    jmp .done
.push:
    jsr abi_require_no_prepared
    jsr abi_known_depth
    cmp #64
    bcs .error
    inc abi_depth
    bne .done
.pop:
    jsr abi_require_no_prepared
    jsr abi_known_depth
    cmp #0
    beq .error
    dec abi_depth
    jmp .done
.return:
    lda emit_local_count
    bne .error
    jsr abi_require_balanced
.done:
    pla
    rts
.error:
    jmp abi_stack_error

; The assembler zeros the metadata tail before emitting. Its imports
; and fixups stage elsewhere until finalization reclaims these bytes.
abi_bodies = imports
abi_tracking = abi_bodies+1
abi_arg_count = abi_tracking+1
abi_depth = abi_arg_count+1
abi_frame_open = abi_depth+1
abi_returned = abi_frame_open+1
abi_prepared = abi_returned+1
abi_call_fixup = abi_prepared+1
abi_call_arity = abi_call_fixup+1
abi_call_type = abi_call_arity+1
abi_target_lo = abi_call_type+1
abi_target_hi = abi_target_lo+1
abi_live_variables = abi_target_hi+1
abi_address_seen = abi_live_variables+1
!if abi_address_seen >= initial_near { !error "assembly ABI scratch overlaps canonical initializers" }
; Parse frame values and macro stacks are dead here. The first rows
; still hold the pointer/record scratch and the expanded source map end.
abi_local_names = body_local_initials+$28
abi_local_types = abi_local_names+max_routine_locals*8
abi_local_lo = abi_local_types+max_routine_locals
abi_local_hi = abi_local_lo+max_routine_locals
!if abi_local_names < asm_macro_map_end+2 { !error "assembly locals overlap source diagnostics" }
!if abi_local_hi+max_routine_locals > parse_metadata_ram { !error "assembly locals overlap body metadata" }

!source "src/asmscalarcall.asm"
!source "src/asmreference.asm"
!source "src/asmrefaccess.asm"

!source "src/asmstate.asm"

!zone abi_match_nil
abi_match_nil:
    lda asm_name
    cmp #'n'
    bne .done
    lda asm_name+1
    cmp #'i'
    bne .done
    lda asm_name+2
    cmp #'l'
    bne .done
    lda asm_name+3
.done:
    rts

abi_emit_constant_handle:
    sty .high+1
    jsr abi_immediate
    lda #$a2
    jsr asm_put
.high:
    lda #0
    jmp asm_put



!source "src/asminitials.asm"
