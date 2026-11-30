; Resolve the field before emitting the mode and bound words. Replay
; the index with the ordinary scalar operand reader once the width is known.
!zone abi_record_index_address
abi_record_index_address:
    stx .owner
    jsr asm_space
    cmp #'['
    bne .bad
    ldx #1
-   lda asm_cursor,x
    sta .bracket,x
    dex
    bpl -
    jsr asm_step
.scan:
    cmp #']'
    beq .field
    cmp #';'
    beq .bad
    cmp #13
    beq .bad
    cmp #10
    beq .bad
    cmp #0
    beq .bad
    cmp #39
    bne .next
    jsr asm_step
    jsr asm_step
    cmp #39
    bne .bad
.next:
    jsr asm_step
    jmp .scan
.bad:
    jmp abi_bad_owned
.field:
    jsr asm_step
    jsr asm_space
    cmp #'.'
    bne .bad
    jsr asm_step
    jsr abi_read_name
    jsr abi_call_match_name
    ldx .owner
    lda array_span_hi,x
    asl
    asl
    tay
    lda declaration_shapes+2,y
    sta .stride
    lda declaration_shapes+1,y
    sta array_lower+1
    ldx declaration_shapes,y
    jsr find_record_field
    bcs .bad
    ldy .owner
    lda record_names,x
    sta .field_shape
    and #$7f
    clc
    adc array_base_by_var,y
    sta .base
    lda array_base_hi,y
    and #1
    adc #array_strided_index|array_element_address
    ldx #signature_pointer
    bit .field_shape
    bpl .base_mode
    ora #$40
    ldx #signature_pointer|signature_pointer_word
.base_mode:
    sta .mode
    ldy #1
-   lda asm_cursor,y
    sta .suffix,y
    lda .bracket,y
    sta asm_cursor,y
    dey
    bpl -
    txa
    pha
    lda .owner
    ora #$70
    tax
    pla
    ldy #1
    jmp abi_record_owned

abi_capture_record_index:
    lda .base
    ldy .mode
    jsr abi_push_literal_word
    ldx .owner
    lda array_span_by_var,x
    ldy .stride
    jsr abi_push_literal_word
    jsr abi_push_address_index
    ldx #1
-   lda .suffix,x
    sta asm_cursor,x
    dex
    bpl -
    rts

; Keep scratch out of the swapped tool so its REU image stays immutable.
.owner = asm_record_scratch
.bracket = .owner+1
.suffix = .bracket+2
.stride = .suffix+2
.field_shape = .stride+1
.base = .field_shape+1
.mode = .base+1
