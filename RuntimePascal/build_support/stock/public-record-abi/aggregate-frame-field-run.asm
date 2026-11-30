; A Record local occupies descending stack addresses. Arrays use a
; zero-based normalized index; a string has its length at item zero.
!zone classify_frame_record_bound
classify_frame_record_bound:
    txa
    and #$f8
    cmp #frame_record_index_bound
    beq .record
    jmp classify_wide_bound
.record:
    lda wide_array_mode
    cmp #frame_reference_tag
    bne .invalid_shape
    txa
    and #7
    sta wide_array_bound_hi
    tay
    lda .modes,y
    cmp #$ff
    beq .invalid_shape
    sta wide_array_mode
    bpl .span
    ldx last_error
    bne .invalid_shape
.span:
    lsr
    lda wide_array_bound
    bcc +
    asl
    bcs .invalid_shape
    ora #1                      ; include the high byte of the last word
+   cmp #record_schema_max_width
    bcs .invalid_shape
    tay
    lda wide_array_bound_hi
    and #frame_record_index_string
    beq +
    cpy #0                      ; a string must have room beyond its header
    beq .invalid_shape
+   tya
    clc
    adc word_arg_sp
    bcs .invalid_shape
    sta wide_array_slot
    lda wide_array_base
    cmp run_stack
    bcc +
    bne .invalid_shape
+   sec
    sbc wide_array_slot
    bcc .invalid_shape
    cmp #17
    bcs .index
    cmp #16
    bne .invalid_shape
    lda wide_array_mode
    lsr                          ; only a word's high byte may occupy +16
    bcs .index
.invalid_shape:
    jmp wide_array_range_error
.index:
    ldy #10
    jsr read_word_arg
    cpx #0
    bne .range
    cmp wide_array_bound
    beq +
    bcs .range
+   tax
    lda wide_array_bound_hi
    and #frame_record_index_string
    beq .offset
    cpx #0
    beq .range
    ldy wide_array_base
    lda $0100,y
    cmp wide_array_bound
    beq +
    bcs .range
+   txa
    cmp $0100,y
    beq .offset
    bcs .range
.offset:
    lda wide_array_mode
    lsr
    txa
    bcc +
    asl
+   sta wide_array_slot
    lda wide_array_base
    sec
    sbc wide_array_slot
    tay
    lda wide_array_mode
    bpl .access
    lsr
    bcs .access
    sty wide_array_slot
    ldy #8
    jsr read_word_arg
    ldy wide_array_slot
    cpx #0
    bne .range
.access:
    tya
    jmp access_frame_reference
.range:
    jmp wide_array_range_error
.modes: !byte 0,1,$80,$81,0,$ff,$80,$ff
end_classify_frame_record_bound:
