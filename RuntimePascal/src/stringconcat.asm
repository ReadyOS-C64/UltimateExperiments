; The destination remains untouched until the final append fits.
; A and X hold the checked operand length and the operation mode.
!zone concat_strings
concat_strings:
    ldy last_error
    beq +
    rts
+
    tay
    cpx #array_string_concat_next
    bcs .resume
    inc string_concat_page
.resume:
    lda string_concat_page
    cmp #>string_concat_buffer
    bcc .range
    cmp #>string_character_buffer
    bcs .range
    sta .length+2
    sta .header+2
    lda #0
    cpx #array_string_concat_next
    bcc +
.length:
    lda string_concat_buffer
+   sta .pending_length+1
    tya
    clc
.pending_length:
    adc #0
    bcs .range
    cmp string_left_capacity
    beq .fits
    bcs .range
.fits:
    pha
    tya
    beq .appended
    lda string_left_address
    pha
    lda string_left_address+1
    pha
    inc string_right_address
    bne +
    lda string_right_upper_page
    sta string_right_address+1
+   lda .pending_length+1
    clc
    adc #1
    sta string_left_address
    lda string_concat_page
    sta string_left_address+1
    jsr copy_string_bytes
    pla
    sta string_left_address+1
    pla
    sta string_left_address
.appended:
    pla
.header:
    sta string_concat_buffer
    ldx string_pair_operation
    cpx #array_string_concat_last
    bcc .done
    tay
    iny                         ; includes the length byte, even at 255
    lda #<string_concat_buffer
    sta string_right_address
    lda string_concat_page
    sta string_right_address+1
    dec string_concat_page
    ldx string_left_upper_page
    jmp copy_string_bytes
.done:
    rts
.range:
    jmp string_range_error

string_concat_page: !byte 0
