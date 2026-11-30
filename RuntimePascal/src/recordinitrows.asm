!zone parse_array_init_entry
parse_array_initializer:
    jsr bump
    +punctuation '('
    jsr peek
    cmp #')'
    bne .prepare
    jmp bump
.prepare:
    jsr prepare_array_initializer
    ldx variable_first
    jsr array_initializer_dest
    lda declared_type
    cmp #(var_record_array-var_array|type_byte)
    bne +
    jmp record_initializer_rows
+   jsr parse_initializer_list
    jmp array_initializer_finish

; The outer record-array initializer supplies one positional list per row.
!zone record_initializer_rows
record_initializer_rows:
    lda array_span+1
    asl
    asl
    tay
    lda declaration_shapes,y
    sta array_lower
    lda declaration_shapes+1,y
    sta array_lower+1
    lda declaration_shapes+2,y
    sta array_span+1              ; stride minus one
    lda #(var_pointer|type_byte)
    sta declared_type
.row:
    +punctuation '('
    lda array_initializer_cursor
    sec
    adc array_span+1
    pha
    lda array_initializer_cursor+1
    adc #0
    pha
    jsr parse_initializer_list
    pla
    sta array_initializer_cursor+1
    pla
    sta array_initializer_cursor
    jsr peek
    cmp #','
    bne .close_rows
    lda array_span
    beq .too_many_rows
    dec array_span
    jsr bump
    jmp .row
.close_rows:
    +punctuation ')'
    jmp array_initializer_finish
.too_many_rows:
    jmp limit

array_literal_argument:
    jsr array_literal
single_term_argument:
    ldx term_count
    dex
    lda term_count
    sta argument_end,x
    rts

!zone pointer_or_scalar_type
pointer_or_scalar_type:
    jsr pointer_named_kind
    bpl +                       ; only the Boolean type carries bit seven
    lda #(var_boolean|type_byte)
    rts
+   tax
    and #(var_array|var_pointer)
    cmp #var_pointer
    bne +
    lda public_variable
    ora variable_storage
    bne .invalid
+   txa
    rts
.invalid:
    jmp pointer_syntax

pointer_named_kind:
    jsr peek
    cmp #'^'
    bne .named
    jsr bump
    jsr scalar_type
    ora #var_pointer
    rts
.named:
    jmp named_kind

!zone parse_string_initializer
parse_string_initializer:
    jsr bump
    ldx variable_first
    jsr array_initializer_dest
    jsr read_string_literal
    jmp array_initializer_finish

record_array_pointer_operand:
    stx array_reference_id
    jsr record_term_source
    ldx array_reference_id
    lda #array_element_address
    jsr record_array_access
    lda #term_strided_pointer
    rts

parse_record_array_field:
    stx array_reference_id
    +punctuation '.'
    jsr name
    ldx array_reference_id
    jsr record_array_layout_index
    lda declaration_shapes+1,y
    sta array_lower+1
    ldx declaration_shapes,y
    jmp resolve_record_field

