; Reserve the mode and the encoded row shape before parsing child terms.
; The suffix determines the actual byte or word gate and field offset.
!zone record_array_access
record_array_access:
    pha
    lda expression_type
    pha
    lda subscript_promotion
    pha
    stx array_reference_id
    txa
    pha
    jsr enter_expression
    lda term_count
    pha
    jsr record_zero_argument
    ldx array_reference_id
    jsr record_array_layout_index
    lda declaration_shapes+2,y
    sta value+1
    lda array_span_by_var,x
    sta value
    jsr array_literal_argument
    jsr parse_array_subscript

    pla
    sta .mode_term
    pla
    tax
    jsr parse_record_array_field
    sta .field_type
    ; Only the index and the right-hand side may recurse. Resolve
    ; the mode and select the gate before starting the right-hand side.
    pla
    sta subscript_promotion
    pla
    sta expression_type
    pla
    sta .operation

    ldy .mode_term
    lda array_base_by_var,x
    clc
    adc record_offset
    sta term_low,y
    lda array_base_hi,x
    and #1
    adc #array_strided_index
    ora .operation
    ldx .field_type
    cpx #type_word
    bne +
    ora #$40
+   sta term_high,y
    sta .operation
    cmp #$80
    bcs .arguments
    and #array_element_address
    beq .read
    lda .field_type
    jsr match_pointer_type
    ; The gate returns a word handle for either pointee width. The mode
    ; in the argument still carries the field width used for bounds.
    lda .operation
    ora #$40
    sta .operation
    lda #type_word
    sta .field_type
    bne .arguments
.read:
    lda .field_type
    jsr require_operand_type
.arguments:
    lda expression_type
    pha
    lda subscript_promotion
    pha
    lda .field_type
    ora #4*4
    pha
    lda .operation
    ; Word and write bits select the four adjacent wide gates.
    lsr
    lsr
    lsr
    and #$18
    ora #16*8
    tay
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    lda #0
    sta subscript_promotion
    bit .operation
    bmi .assign
    jsr record_zero_argument
    jmp .finish
.assign:
    lda .field_type
    jsr parse_array_value
.finish:
    pla
    sta value
    pla
    sta value+1
    pla
    sta actual_signature
    lda #4
    ldx current_term
    jsr set_term_arity
    pla
    sta subscript_promotion
    pla
    sta expression_type
    dec expression_depth
    jsr seal_reserved_call
    lda #term_strided_record
    rts
.mode_term: !byte 0
.field_type: !byte 0
.operation: !byte 0

record_array_layout_index:
    lda array_span_hi,x
    asl
    asl
    tay
    rts

; The comparison parser rewinds after asking for a width. Scan the index
; without emitting terms and ignore brackets in comments and literals.
!zone record_array_condition_width
record_array_condition_width:
    stx array_reference_id
    +punctuation '['
    ldx #0
.next:
    jsr peek
    beq .missing
    cmp #literal_quote
    beq .string
    cmp #'['
    bne +
    inx
    bmi .missing
+   cmp #']'
    bne .advance
    jsr bump
    dex
    bpl .next
    ldx array_reference_id
    jmp parse_record_array_field
.advance:
    jsr bump
    jmp .next
.string:
    txa
    pha
    jsr skip_string_literal
    pla
    tax
    jmp .next
.missing:
    jmp syntax
