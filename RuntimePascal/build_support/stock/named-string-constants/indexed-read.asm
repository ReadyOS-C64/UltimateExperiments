; The scalar name dispatcher has already checked parameters and variables.
; Keep the saved-result and ordinal routes for every other declaration kind.
!zone named_scalar_or_index
named_scalar_or_index:
    jsr lookup_named_declaration
    bcs .fallback
    lda declaration_types,x
    cmp #$04                    ; inferred immutable string
    beq parse_named_string_index
    asl                         ; the only ordinal tags are $00 and $80
    bne .fallback
    ror
    jmp expression_constant
.fallback:
    jmp saved_result_or_constant+5

!zone parse_named_string_index
named_string_array_id = $fe     ; outside the formal, frame, and public IDs
parse_named_string_index:
    txa
    pha
    jsr peek
    cmp #'['
    bne .syntax
    lda #type_byte
    jsr require_operand_type
    pla
    asl
    asl
    tax
    lda declaration_shapes,x
    sta string_operand_shape+2
    lda declaration_shapes+2,x
    bpl .materialize
    and #1
    sta string_operand_shape+1
    lda declaration_shapes+1,x
    sta string_operand_shape
.read:
    ldx #named_string_array_id
    lda #type_byte|2*4
    jmp array_call
.syntax:
    jmp syntax_at_name

.materialize:
    lda array_next+1
    cmp #2
    bcs .limit
    sta string_operand_shape+1
    sta array_initializer_cursor+1
    ora #$80
    sta declaration_shapes+2,x
    lda array_next
    sta declaration_shapes+1,x
    sta string_operand_shape
    sta array_initializer_cursor
    ldy array_next+1
    bne .upper
    lda #0
.upper:
    eor #$ff
    sta array_span
    txa
    lsr
    ora #$80                    ; doubled $40 tag expected by the literal reader
    jsr read_named_string_literal
    lda array_initializer_cursor
    sta array_next
    lda array_initializer_cursor+1
    sta array_next+1
    jmp .read
.limit:
    jmp limit

; The common array call owns result width, recursive expression state,
; the provider signature and the fourth (unused write value) word.
!zone named_string_index_arguments
named_string_index_arguments:
    cpx #named_string_array_id
    beq .string
other_array_parameters:
!ifdef native_named_index {
    jmp select_frame_argument_subscript
} else {
    jmp $ffff
}
.string:
    lda #array_string_mode
    jsr append_string_operand
    ldx current_term
    lda term_flags,x
    ora #term_string_index
    sta term_flags,x
    jmp parse_array_subscript  ; borrowed descriptor IDs have origin zero
