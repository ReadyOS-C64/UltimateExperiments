; A/X is the validated address of the length byte. Pointer offsets are
; relative to this header, which can start anywhere on its pool page.
!zone pool_string_character
    sta ptr
    stx ptr+1
    ldy #10
    jsr read_word_arg
    cpx #0
    bne .range
    bit wide_array_mode
    bvs .length
    tay
    beq .range
    cmp wide_array_bound
    beq +
    bcs .range
+   cmp (ptr,x)                 ; X is zero, addressing the length byte
    beq .character
    bcs .range
.character:
    lda wide_array_bound_hi
    cmp #frame_string_bound|array_element_bound|string_element_address_flag
    beq .address
!if * <> string_pool_byte_io { !error "Pool byte load and store entry moved" }
    bit wide_array_mode
    bmi .write
.read:
    lda (ptr),y
    rts
.length:
    bmi .range
    tay
    beq .character
.range:
    jmp string_range_error
.write:
    jmp string_pool_write_byte
.address:
    bit wide_array_mode
    bmi .range
    tya
    beq .range
    jmp string_pool_capture_scalar
