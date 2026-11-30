!zone declare_array_parameter
declare_array_parameter:
    lda declaration_arity
    cmp #2
    bcs .bad
    jsr name
    jsr lookup_parameter
    bcc .bad
    ldx #0
-   lda ident,x
    sta parameter_names,y
    iny
    inx
    cpx #8
    bne -
    lda #0
-   sta parameter_names,y
    iny
    dex
    bne -
    inc declaration_arity
    inc declaration_arity
    +punctuation ':'
    jmp declare_reference_type
.bad:
    jmp syntax

; Only the first of the final two stack words has a Pascal name.
!zone array_parameter_type
array_parameter_type:
    lda declared_array
    and #signature_array
    beq .absent
    txa
    clc
    adc #2
    cmp declaration_arity
    bne .absent
    lda declared_array
    and #signature_array_word
    beq .byte
    lda #type_word
    bne .matched
.byte:
    lda #type_byte
.matched:
    clc
    rts
.absent:
    sec
    rts

; The shape contains base, width and owner. Only stores add the write bit.
array_parameter_shape:
    txa
    and #$7f
    tax
    lda actual_signature
    and #4
    beq +
    lda #$80
+
array_parameter_words:
    jsr reference_parameter_argument
    ldx array_reference_id
    txa
    and #$7f
    tax
    inx
    lda #0
    jmp reference_parameter_argument

reference_parameter_argument:
    stx value
    sta value+1
    jsr reference_parameter_term
    jmp single_term_argument
reference_parameter_term:
    lda current_term
    pha
    jsr reserve_term
    lda #term_parameter
    ldx #0
    jmp save_term

array_literal:
    lda current_term
    pha
    jsr reserve_term
    ldx #0
    lda #term_literal
    jmp save_term

; Y is the byte offset of an eight-byte Array provider name.
reserve_array_key:
    jsr make_array_key
    jmp reserve_call_key
make_array_key:
    ldx #0
-   lda provider_names+32,x
    sta import_name,x
    lda provider_functions,y
    sta ident,x
    iny
    inx
    cpx #8
    bne -
    rts

; A qualified or local call receives its declared signature in A.
!zone call_arguments
call_arguments:
    tax
    and #signature_array
    beq .possibly_pointer
    txa
    jmp array_call_arguments
.possibly_pointer:
    txa
    and #signature_pointer
    beq +
    txa
    jmp pointer_call_arguments
+   jsr enter_expression
    lda expression_type
    pha
    lda #type_word
    sta expression_type
    lda #0
    sta call_arity
    jsr peek
    cmp #'('
    beq .open
    pla
    jmp .signature
.open:
    jsr bump
    jsr peek
    cmp #')'
    beq .done
.next:
    lda call_arity
    cmp #max_args
    bcs .limit
    pha
    jsr argument_expression
    pla
    clc
    adc #1
    sta call_arity
    jsr peek
    cmp #','
    bne .done
    jsr bump
    jmp .next
.done:
    +punctuation ')'
    pla
.signature:
    sta expression_type
    dec expression_depth
    ldx current_term
    lda call_arity
    jsr set_term_arity
    asl
    asl
    ora expression_type
    sta actual_signature
    rts
.limit:
    jmp limit

argument_expression:
    lda term_count
    pha
    jsr parse_expression
    pla
    tay
    lda term_count
    sta argument_end,y
    rts

!zone array_call_arguments
array_call_arguments:
    tax
    jsr enter_expression
    lda expression_type
    pha
    txa
    pha
    lda #type_word
    sta expression_type
    +punctuation '('
    pla
    pha
    and #signature_arity_mask
    cmp #3*4
    bne .reference
    jsr argument_expression
    +punctuation ','
.reference:
    pla
    pha
    and #signature_array_mask
    sta .expected
    jsr name
    jsr lookup_parameter
    bcs .variable
    jsr array_parameter_type
    bcs .bad
    lda declared_array
    cmp .expected
    bne .bad
    stx .forwarded_slot
    lda #0
    jsr reference_parameter_argument
    ldx .forwarded_slot
    inx
    lda #0
    jsr reference_parameter_argument
    jmp .finish
.variable:
    jsr lookup_variable
    bcs .bad
    jsr owned_reference_kind
    cmp .expected
    bne .bad
    stx array_reference_id
    lda term_count
    pha
    jsr capture_array_term
    pla
    tay
    lda term_count
    sta argument_end,y
    ldx array_reference_id
    lda array_span_by_var,x
    sta value
    lda array_span_hi,x
    ldy .expected
    cpy #(signature_array|signature_string)
    bne +
    lda #string_reference_bound
+
    sta value+1
    jsr array_literal_argument
.finish:
finish_typed_arguments:
    +punctuation ')'
    pla
    and #signature_array_mask|signature_arity_mask
    sta actual_signature
    and #signature_arity_mask
    lsr
    lsr
    ldx current_term
    jsr set_term_arity
    pla
    sta expression_type
    ora actual_signature
    sta actual_signature
    dec expression_depth
    rts
.bad:
    jmp syntax_at_name
.expected: !byte 0
.forwarded_slot: !byte 0

; Translate an owned declaration to its reference signature.
!zone owned_reference_kind
owned_reference_kind:
    lda var_kinds,x
    and #(var_array|var_string|var_pointer|signature_type_mask)
    cmp #(var_array|var_string|type_byte)
    beq .string
    cmp #(var_array|type_word)
    beq .word
    cmp #(var_array|type_byte)
    bne .done
    lda #signature_array
.done:
    rts
.word:
    lda #signature_array|signature_array_word
    rts
.string:
    lda #signature_array|signature_string
    rts

; The capture returns one word: a shape bound to this DLL's arena.
; The second word passed to the callee is the inclusive zero-based bound.
capture_array_term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    ldy #17*8                    ; Array.ReadXW
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    ldx array_reference_id
    lda array_base_by_var,x
    sta value
    lda array_base_hi,x
    and #1
    ora #array_capture
    sta value+1
    lda var_kinds,x
    and #type_word
    beq +
    lda value+1
    ora #$40
    sta value+1
+   jsr array_literal_argument
    lda #3
    pha
-   lda #0
    sta value
    sta value+1
    jsr array_literal_argument
    pla
    sec
    sbc #1
    beq +
    pha
    bne -
+   ldx current_term
    lda #4
    jsr set_term_arity
    lda #4*4+type_word
    sta actual_signature
    pla
    sta value
    pla
    sta value+1
    jsr seal_reserved_call
    ldx #0
    jmp save_term
