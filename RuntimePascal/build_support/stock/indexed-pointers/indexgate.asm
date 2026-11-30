; Indexed operations use named Array imports with four word arguments:
; mode, handle, unsigned displacement, value. Y selects the caller slot.
; The high mode byte uses the existing width, capture, borrow and write bits.
; The low mode byte is reserved. Preserve the wide gate's stack layout.
array_indexed_enter:
    lda $01
    pha
    and #$fe
    sta $01
    jsr indexed_pointer_operation
    tay
    pla
    sta $01
    tya
    rts

!zone indexed_pointer_operation
indexed_pointer_operation:
    cpy #max_modules
    bcs .bad
    sty wide_array_slot
    ldy last_error
    bne .bad
    ldy #14
    jsr read_word_arg
    bne .bad
    txa
    and #$36
    cmp #array_pointer_read
    bne .bad
    txa
    and #$80|array_pointer_check_flag
    cmp #$80|array_pointer_check_flag
    beq .bad
    stx wide_array_mode
    sta .operation+1
    ldy #10
    jsr read_word_arg
    sta pointer_subscript
    stx pointer_subscript+1
    bne .array                   ; read_word_arg returns Z for the low byte
    cpx #0
    bne .array

    ; Zero displacement follows the existing pointer access or capture.
    ldy #12
    jsr read_word_arg
.operation:
    ldy #0
    cpy #array_pointer_check_flag
    bne .dereference
    cpx #frame_reference_tag
    beq .bad
    jsr dereference_pointer
    ldy last_error
    bne .bad
    ldy #12
    jsr read_word_arg
    cpx #3
    bcc .capture
    rts                          ; borrowed handle checked by dereference
.dereference:
    jmp dereference_pointer
.bad:
    jmp invalid_pointer

.array:
    ldy #12
    jsr read_word_arg
    bit wide_array_mode
    bvc .owned
    tay
    txa
    and #$b0
    cmp #array_reference
    bne .bad
    txa
    and #$0e
    lsr
    sta wide_array_slot
    txa
    and #$41
    cmp #$40
    bcc .borrowed_page
    sbc #$3e
.borrowed_page:
    tax
    tya
.owned:
    cpx #1
    bcc .bad
    cpx #3
    bcs .bad
    dex                          ; normalize array handle pages to 0 and 1
    pha
    lda wide_array_mode
    and #1
    asl
    asl
    asl
    tay
    pla
    jsr index_pointer_for_owner
    bcs .bad
    inx                          ; restore the private arena handle encoding
    tay
    lda wide_array_mode
    and #array_pointer_check_flag
    beq .access
    tya
.capture:
    jmp capture_resolved_pointer
.access:
    tya
    jmp pointer_in_owner
