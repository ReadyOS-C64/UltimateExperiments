; Keyword, value and quoted literal parsing stay in ordinary RAM.
!zone parse_aggregate_record_initializer
parse_aggregate_record_initializer:
    tya
    ldy #<aggregate_initializer_shape
    jsr bank_record_layout
    bcs .limit
    lda record_group_width
    cmp #aggregate_string_field
    bne .array
    jsr read_string_literal
    jmp .finish
.array:
    +punctuation '('
    jsr parse_initializer_list
.finish:
    ldy #<aggregate_initializer_finish
    jmp bank_record_layout
.limit:
    jmp limit

prepare_quoted_string_initializer:
    bit array_initializer_cursor+1
    bmi +
    jmp prepare_array_initializer
+   rts
