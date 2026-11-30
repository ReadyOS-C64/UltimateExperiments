!zone allocate_aggregate
allocate_aggregate:
    ldx variable_first
.allocate:
    lda declared_type
    ora #var_array
    sta var_kinds,x
    lda array_lower
    sta array_origin_lo,x
    lda array_lower+1
    sta array_origin_hi,x
    lda array_next
    sta array_base_by_var,x
    lda array_span
    sta array_span_by_var,x
    lda array_span+1
    sta array_span_hi,x
    lda array_next+1
    sta array_base_hi,x
    lda array_span
    ldy declared_type
    cpy #(var_record_array-var_array|type_byte)
    beq .record_size
    cpy #type_word
    beq .word_size
    ldy array_span+1
    bpl .size                    ; the span high byte is at most one
.word_size:
    ldy array_span+1
    bne .range
    asl
    bcc +
    iny
+   
    ora #1
    bne .size
.record_size:
    jsr record_array_last_byte
.size:
    sec                          ; size is last byte offset plus one
    adc array_next
    sta array_next
    tya
    adc array_next+1
    sta array_next+1
    cmp #2
    bcc .check_wide
    bne .range
    ldy array_next
    bne .range                   ; exactly 512 bytes fit
.check_wide:
    ldy declared_type
    cpy #(var_string|type_byte)
    beq .wide
    cpy #(var_record_array-var_array|type_byte)
    beq .wide
    cmp #1
    bcc .save
    bne .wide
    lda array_next
    beq .save
.wide:
    lda array_base_hi,x
    ora #$80
    sta array_base_hi,x
.save:
    inx
    cpx var_count
    beq +
    jmp .allocate
+
    jsr peek
    cmp #'='
    bne .separator
    lda declared_type
    cmp #(var_string|type_byte)
    bne +
    jsr parse_string_initializer
    jmp .separator
+
    jsr parse_array_initializer
.separator:
    +punctuation ';'
    rts
.range:
    jmp limit


; An array alias keeps the normalized lower bound and the last index.
!zone aggregate_type_shapes
read_type_declaration:
    jsr read_inline_aggregate
    bcc .kind
    jsr pointer_named_kind
.kind:
    pha
    and #var_array
    beq .saved
    lda declaration_count
    asl
    asl
    tay
    ldx #0
-   lda array_lower,x
    sta declaration_shapes,y
    iny
    inx
    cpx #4
    bne -
.saved:
    pla
    rts

; On a miss, leave the next token available for the named type parser.
!zone read_inline_aggregate
read_inline_aggregate:
    +try_kw key_array
    bcs .string
    jsr read_fixed_array_type
    bne .found
.string:
    +try_kw key_string
    bcs .record
    jsr read_bounded_string_type
    bne .found
.record:
    +try_kw key_record
    bcs .done
    jsr read_record_type
.found:
    clc
.done:
    rts

; A is the kind, X the alias slot. A retains the kind on return.
read_alias_shape:
    pha
    and #var_array
    beq .read
    txa
    asl
    asl
    tay
    ldx #0
-   lda declaration_shapes,y
    sta array_lower,x
    iny
    inx
    cpx #4
    bne -
.read:
    pla
    rts

!zone begin_type_declaration
begin_type_declaration:
    jsr try_builtin_scalar
    bcc .reserved
    +try_kw key_array
    bcc .reserved
    +try_kw key_string
    bcc .reserved
    +try_kw key_reu
    bcc .reserved
    +try_kw key_record
    bcc .reserved
    jmp begin_named_declaration
.reserved:
    jsr rewind_keyword
    jmp syntax

