!zone declare_reference_type
declare_reference_type:
    +try_kw key_string
    bcs .array
    lda #signature_array|signature_string
    bne .store
.array:
    +kw key_array
    +kw key_of
    jsr scalar_type
    lsr
    lda #signature_array
    bcs .store
    ora #signature_array_word
.store:
    sta declared_array
    rts

; The caller supplies an initializer cursor and the maximum length.
read_string_literal:
    +punctuation literal_quote
    jsr prepare_array_initializer
    lda array_initializer_cursor
    pha
    lda array_initializer_cursor+1
    pha
    lda #0
    sta string_length
    jsr array_initializer_put
.next:
    jsr read_initializer_character
    bcs .close
    ldx string_length
    cpx array_span
    bcs .limit
    inc string_length
    jsr array_initializer_put
    jmp .next
.close:
    pla
    tay
    lda array_work_pages,y
    sta .write_length+2
    pla
    tax
    lda string_length
.write_length:
    sta array_initial_work,x
    rts
.limit:
    jmp limit

; Length uses the ordinary wide byte read for the header at offset zero.
; That provider also returns X=0, making the result a word in expressions.
!zone parse_string_length
parse_string_length:
    lda #type_word
    jsr require_operand_type
    +punctuation '('
    jsr name
    jsr lookup_string_target
    bcs .syntax
    stx array_reference_id
    +punctuation ')'
    ldy #16*8                      ; Array.ReadXB
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    lda #0
    ldx array_reference_id
    bmi .reference
    jsr append_string_shape
    jmp .index
.reference:
    jsr string_parameter_header
.index:
    lda #0
    sta value
    sta value+1
    jsr array_literal_argument
    jsr array_literal_argument
finish_string_arguments:
    lda #4
    ldx current_term
    jsr set_term_arity
    lda #4*4+type_byte
    sta actual_signature
    jmp finish_reserved_call
.syntax:
    jmp syntax_at_name

string_parameter_header:
    txa
    and #$7f
    tax
    lda #$40
    jmp array_parameter_words

!zone lookup_string_target
lookup_string_target:
    jsr lookup_parameter
    bcs .owned
lookup_string_parameter:
    jsr array_parameter_type
    bcs .miss
    lda declared_array
    and #signature_string
    beq .miss
    txa
    ora #$80
    tax
    rts
.owned:
    jsr lookup_variable
    bcs .miss
    lda var_kinds,x
    and #var_string|var_pointer
    eor #var_string
    beq .done
.miss:
    sec
.done:
    rts

; Append a private string's base with the mode in A, then its capacity.
append_string_shape:
    stx array_reference_id
    sta value+1
    lda array_base_hi,x
    and #1
    ora value+1
    sta value+1
    lda array_base_by_var,x
    sta value
    jsr array_literal_argument
    ldx array_reference_id
    lda array_span_by_var,x
    sta value
    lda #0
    sta value+1
    jmp array_literal_argument

mark_string_shape:
    ldy array_reference_id
    lda var_kinds,y
    and #var_string
    beq +
    lda value+1
    ora #array_string_mode
    sta value+1
    lda current_term
    tax
    lda term_flags,x
    ora #term_string_index
    sta term_flags,x
+   rts

!zone parse_string_assignment_term
parse_string_assignment_term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr .arguments
    bit string_character_source
    bpl +
    lda #term_string_character
+
    ldx #0
    jmp save_term
.arguments:
    ldx destination
    lda #$ff
    cpx #$80
    bcs .capacity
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
    lda #0
    ror
    sta string_character_source
    ldy #18*8                    ; Array.WriteXB
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    bit string_character_source
    bpl +
    jmp parse_character_arguments
+   jsr select_string_assignment_mode
    jsr append_assignment_shape
    lda #0
    jsr append_string_operand
    lda destination
    ora string_operand_shape+1
    bpl +
    lda string_assignment_mode
    cmp #array_string_concat_first
    lda #term_string_reference_copy
    bcc finish_string_operation
    lda #term_string_reference_concat
    bne finish_string_operation
+
    lda string_assignment_mode
    cmp #array_string_concat_first
    lda #term_string_copy
    bcc finish_string_operation
    lda #term_string_concat
finish_string_operation:
    pha
    lda current_term
    tax
    pla
    ora term_flags,x
    sta term_flags,x
    jmp finish_string_arguments

string_character_source: !byte 0

!zone parse_string_operand
parse_comparison_string_operand:
    lda #$ff
    sta array_span
    jsr peek
parse_string_operand_at_token:
    cmp #literal_quote
    bne +
    jmp parse_string_operand_literal
+
    jsr name
    jsr lookup_string_target
    bcs .syntax
save_string_operand_shape:
    txa
    bmi .parameter
    lda array_base_by_var,x
    sta string_operand_shape
    lda array_base_hi,x
    and #1
    sta string_operand_shape+1
    lda array_span_by_var,x
    sta string_operand_shape+2
    rts
.parameter:
    sta string_operand_shape+1
    rts
.syntax:
    jmp syntax

