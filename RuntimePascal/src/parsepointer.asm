!zone pointer_operand
pointer_store_term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr lookup_parameter
    bcs .variable
    jsr pointer_parameter_type
    bcs .invalid
    jsr mark_pointer_parameter
    bne .store
.variable:
    jsr lookup_routine_local
    bcs .unit
    jsr encode_frame_pointer
    bne .store
.unit:
    jsr lookup_unit_variable
    bcs .invalid
    lda var_kinds,x
    and #var_array|var_pointer
    cmp #var_pointer
    bne .invalid
    lda var_kinds,x
    and #signature_type_mask
.store:
    ora #$80
    jsr pointer_operand
    ldx #0
    jmp save_term
.invalid:
    jmp pointer_syntax

pointer_read_operand:
    lda var_kinds,x
    and #signature_type_mask
    bne pointer_operand
pointer_parameter_operand:
    jsr require_operand_type
    jsr mark_pointer_parameter
pointer_operand:
    stx array_reference_id
    pha
    +punctuation '^'
    pla
    pha
    jsr .arguments
    pla
    bmi .store_term_kind
    lda #term_pointer_read
    rts
.store_term_kind:
    lda #term_pointer_write
    rts
.arguments:
    ora #4*4
    sta actual_signature
    bmi .write_gate
    ldy #16*8                    ; Array.ReadXB
    bne .gate_width
.write_gate:
    ldy #18*8                    ; Array.WriteXB
.gate_width:
    and #1
    bne +
    tya
    clc
    adc #8                       ; the word gate follows the byte gate
    tay
+   jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    lda actual_signature
    and #$81                    ; keep the write bit, invert the width bit
    eor #array_pointer_read|1
    bit array_reference_id
    bpl +
    ora #array_pointer_borrowed
+
    sta value+1
    lda #0
    sta value
    jsr array_literal_argument
    jsr record_zero_argument
    lda array_reference_id
    bmi .borrowed_argument
    cmp #pointer_frame_tag
    bcc +
    eor #pointer_frame_tag|local_stack_tag
+
    jsr append_variable_term
    jsr single_term_argument
    jmp .after_handle
.borrowed_argument:
    and #$7f
    tax
    lda #0
    jsr reference_parameter_argument
.after_handle:
    lda actual_signature
    pha
    bpl .empty
    and #signature_type_mask
    jsr parse_array_value
    jmp .finish
.empty:
    jsr record_zero_argument
.finish:
    pla
    and #$7f
    sta actual_signature
    ldx current_term
    jmp finish_pointer_gate

!zone encode_frame_pointer
encode_frame_pointer:
    and #var_pointer|signature_type_mask
    cmp #var_pointer
    bcc .invalid
    and #signature_type_mask
    tay
    txa
    ora #pointer_frame_tag
    tax
    tya
    rts
.invalid:
    jmp pointer_syntax

; The address marker was pushed before looking up the name. Stack locals
; can hold an owned handle, but their storage cannot produce one.
!zone parse_frame_pointer
parse_frame_pointer:
    tay
    pla
    bne .invalid
    tya
    and #var_pointer
    beq .invalid
    tya
    and #signature_type_mask
    jsr match_pointer_type
    jmp stack_local_term
.invalid:
    jmp pointer_syntax

parse_pointer_assignment:
    lda #stmt_assign
    jsr add_statement
    lda destination
    sta statement_target,x
    txa
    pha
    +punctuation ':'
    +punctuation '='
    jsr parse_pointer_term
    pla
    tax
    jsr finish_statement_terms
    lda #stmt_assign
    rts

; Nil has the same representation in both namespaces. A comparison of
; two non-nil operands has to use one representation throughout.
!zone borrowed_comparison_operand
borrowed_comparison_operand:
    bne .invalid                 ; cannot take the address of a parameter
    lda pointer_comparison
    bpl .invalid
    cmp #$81
    beq .invalid
    lda #$82
    sta pointer_comparison
    jsr pointer_parameter_type
    bcs .invalid
    jsr match_pointer_type
    stx value
    lda #0
    sta value+1
    lda #term_parameter
    rts
.invalid:
    jmp pointer_syntax

mark_pointer_parameter:
    tay
    txa
    ora #$80
    tax
    tya
    rts

finish_pointer_gate:
    lda #4
    jsr set_term_arity
    jmp finish_reserved_call

!zone pointer_parameter_type
pointer_parameter_type:
    lda declared_array
    and #signature_array|signature_pointer
    cmp #signature_pointer
    bne .absent
    txa
    clc
    adc #1
    cmp declaration_arity
    bne .absent
    lda declared_array
    clc
signature_pointee:
    and #signature_pointer_word
    beq .byte
    lda #type_word
    rts
.byte:
    lda #type_byte
    rts
.absent:
    sec
    rts

!zone parameter_declaration_type
parameter_declaration_type:
    jsr pointer_named_kind
    cmp #type_word
    beq .word
    cmp #var_pointer|type_byte
    beq .byte_pointer
    cmp #var_pointer|type_word
    bne .invalid
    lda #signature_pointer|signature_pointer_word
    bne .pointer
.byte_pointer:
    lda #signature_pointer
.pointer:
    ldy parameter_grouped
    bne .invalid
    sta declared_array
    sec                          ; pointer occupies the final stack word
    rts
.word:
    clc
    rts
.invalid:
    jmp syntax_at_name

!zone pointer_call_argument
pointer_call_argument:
    +try_kw key_nil
    bcs +
    jmp record_zero_argument
+   jsr peek
    cmp #'@'
    beq .capture
    jsr name
    jsr lookup_parameter
    bcs .owned
    jsr pointer_parameter_type
    bcc +
    jmp pointer_syntax
+   jsr match_pointer_type
    lda #0
    jmp reference_parameter_argument
.owned:
    jsr rewind_name
.capture:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr .gate
    ldx #0
    jmp save_term
.gate:
    ldy #17*8                    ; Array.ReadXW
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    lda #array_pointer_capture
    sta value+1
    lda #0
    sta value
    jsr array_literal_argument
    jsr record_zero_argument
    lda term_count
    pha
    jsr parse_pointer_term
    pla
    tay
    lda term_count
    sta argument_end,y
    jsr record_zero_argument
    lda #4*4+type_word
    sta actual_signature
    ldx current_term
    lda term_count
    sta argument_end,x
    jmp finish_pointer_gate

!zone is_pointer_comparison
is_pointer_comparison:
    jsr peek
    cmp #'@'
    beq .hit
    ora #$20
    jsr is_letter
    bcc .miss
    jsr name
    jsr lookup_parameter
    bcs .variable
    jsr pointer_parameter_type
    bcs .miss
    bcc .suffix
.variable:
    jsr lookup_routine_local
    bcc .kind
    jsr lookup_unit_variable
    bcs .nil
    lda var_kinds,x
.kind:
    and #var_array|var_pointer
    cmp #var_pointer
    bne .miss
.suffix:
    jsr peek
    cmp #'^'
    bne .hit
.miss:
    sec
    rts
.nil:
    jsr rewind_name
    +try_kw key_nil
    bcs .miss
    jsr lookup_constant
    bcc .miss
.hit:
    clc
    rts
