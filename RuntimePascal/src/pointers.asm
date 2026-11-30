!zone access_near_pointer
access_near_pointer:
    ldy last_error
    bne .invalid
    ldy #10
    jsr read_word_arg
    bit wide_array_mode
    bvc pointer_in_owner
    jmp access_borrowed_pointer
pointer_in_owner:
    cpx #0
    bne .element
    lsr                          ; reject nil and require an odd scalar handle
    bcc .invalid
    cmp #state_width/2
    bcs .invalid
    asl
    ldy wide_array_slot
    ora variable_offsets,y
    tay
    lda wide_array_mode
    bmi .write
    lsr
    bcc .byte
    ldx near_vars+1,y
.byte:
    lda near_vars,y
    rts
.write:
    jmp store_near_pointer
.element:
    dex                          ; array handles use high bytes 1 and 2
    tay
    lda wide_array_mode
    lsr                          ; retain the pointer width in carry
    lda wide_array_mode
    and #$80                     ; keep the write bit, move width to bit 6
    bcc +
    ora #$40
+   sta wide_array_mode
    tya
    ldy #err_pointer_range
    jmp checked_arena_offset
.invalid:
invalid_pointer:
    lda #err_pointer_range
    jmp runtime_value_error

; Convert the caller's private handle to the invocation-only encoding.
capture_pointer_owner:
    ldy #10
    jsr read_word_arg
    cpx #3
    bcs invalid_pointer
    cpx #0
    bne +
    cmp #0
    beq .nil
+   sta wide_array_base
    txa
    cpx #2
    bne +
    lda #$40
+   sta wide_array_mode
    lda #array_capture
    jmp array_reference_mode
.nil:
    rts
