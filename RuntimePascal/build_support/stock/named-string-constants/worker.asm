constant_string = $04
string_constant_slot = $40
!if max_named_declarations > 16 { !error "named string operands require nibble-sized declaration IDs" }

; Keep the opening quote's source position and its decoded length.
!zone parse_inferred_constant
parse_inferred_constant:
    jsr peek
    cmp #literal_quote
    bne .scalar
    lda cursor
    pha
    lda source_read+2
    pha
    jsr count_string_literal
    cmp #1
    beq .character
    tay
    lda declaration_count
    asl
    asl
    tax
    tya
    sta declaration_shapes,x
    pla
    sta value+1
    pla
    sta value
    ldy #constant_string
    rts
.character:
    pla
    sta source_read+2
    pla
    sta cursor
.scalar:
    jsr try_boolean_constant
    bcs +
    jmp save_boolean_constant
+   lda #type_word
    sta literal_type
    jmp parse_numeric_constant

!zone lookup_string_operand
lookup_string_operand:
    jsr lookup_named_declaration
    bcs .ordinary
    lda declaration_types,x
    cmp #constant_string
    bne .ordinary
    txa
    ora #string_constant_slot
    pha
    jsr lookup_parameter
    bcc .shadowed
    jsr lookup_routine_local
    bcc .shadowed
    pla
    tax
    clc
    rts
.shadowed:
    pla
.ordinary:
    jmp lookup_string_target

!zone finish_string_operand
finish_string_operand:
    txa
    asl
    bcs .mutable
    bpl .mutable
    jmp materialize_named_operand
.mutable:
    clc
    jmp save_string_operand_shape

; A is twice the tagged declaration index. Keep the source cursor
; on the initializer's use even if the literal lives on another page.
read_named_string_literal:
    tax
    lda cursor
    pha
    lda source_read+2
    pha
    lda constant_values-2*string_constant_slot,x
    sta cursor
    lda constant_values+1-2*string_constant_slot,x
    sta source_read+2
    jsr read_quoted_string_literal
    tay
    pla
    sta source_read+2
    pla
    sta cursor
    tya
    rts

!zone resolve_length_name
resolve_length_name:
    txa
    asl
    bcs .mutable
    bpl .mutable
    asl
    tax
    lda declaration_shapes,x
    sta value
    lda #0
    sta value+1
    rts
.mutable:
    jsr record_term_source
    jmp mutable_length_name

read_named_type_kind:
    lda declaration_types,x
    cmp #constant_string
    beq .unknown
    asl
    beq .unknown
    ror                          ; the zero shifted into bit 0 clears carry
    rts
.unknown:
    sec
    rts

!if * <> named_strings_available { !error "Named string availability byte moved" }
    !byte $80
