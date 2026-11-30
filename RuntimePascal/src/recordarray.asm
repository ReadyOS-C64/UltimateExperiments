; The fourth array shape byte names a record declaration instead of
; holding the high byte of the last row. Save the outer array bounds
; while named_kind reads the element's shape.
!zone read_array_item
read_array_item:
    jsr try_builtin_scalar
    bcs +
    jmp check_numeric_type
+
    ldx #3
-   lda array_lower,x
    pha
    dex
    bpl -
    jsr named_alias_kind
    tay
    ldx #0
-   pla
    sta array_lower,x
    inx
    cpx #4
    bne -
    tya
    cmp #var_record|type_byte
    beq .record
    cmp #type_word+1
    bcs .bad_type
    rts
.record:
    lda array_span+1
    bne .too_many
    lda lookup_index
    sta array_span+1
    lda #var_record_array|type_byte
    rts
.too_many:
    jmp limit
.bad_type:
    jmp syntax_at_name

; A record's stored span is its stride minus one. The shape therefore
; occupies lastRow*stride + span + 1 bytes for each declared variable.
record_array_last_byte:
    txa
    pha
    lda array_span+1
    asl
    asl
    tay
    lda declaration_shapes+2,y
    sta record_offset
    lda array_span
    pha
    lda #0
    pha
    tax
    lda record_offset
    clc
    adc #1
    jsr scalar_multiply
    clc
    adc record_offset
    bcc +
    inx
+   sta value
    stx value+1
    pla
    tax
    ldy value+1
    lda value
    rts

scalar_kind:
    jsr named_kind
    tax
    and #(var_array|var_pointer)
    bne .invalid
    txa
    rts
.invalid:
    jmp syntax_at_name
