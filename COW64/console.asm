cow_device_init:
    rts

; Print an unsigned cell as three decimal places at most, then return.
cow_print:
    stx cow_io_index
    lda cow_tape,x
    ldy #'0'
-   cmp #100
    bcc +
    sbc #100
    iny
    bne -
+   sty cow_digits
    ldy #'0'
-   cmp #10
    bcc +
    sbc #10
    iny
    bne -
+   ora #'0'
    sta cow_digits+2
    sty cow_digits+1
    lda cow_digits
    cmp #'0'
    beq cow_print_tens
    jsr $ffd2
    jmp cow_print_full_tens
cow_print_tens:
    lda cow_digits+1
    cmp #'0'
    beq cow_print_ones
cow_print_full_tens:
    lda cow_digits+1
    jsr $ffd2
cow_print_ones:
    lda cow_digits+2
    jsr $ffd2
    lda #13
    jsr $ffd2
    ldx cow_io_index
    rts

; Read an unsigned decimal line through CHRIN, wrapping at 256.
cow_read:
    stx cow_io_index
    lda #0
    sta cow_value
cow_read_next:
    jsr $ffcf
    cmp #13
    beq cow_read_done
    sec
    sbc #'0'
    cmp #10
    bcs cow_read_next
    sta cow_digit
    lda cow_value
    asl
    sta cow_double
    asl
    asl
    clc
    adc cow_double
    clc
    adc cow_digit
    sta cow_value
    jmp cow_read_next
cow_read_done:
    ldx cow_io_index
    lda cow_value
    sta cow_tape,x
    rts

cow_digits: !fill 3, 0
cow_value: !byte 0
cow_double: !byte 0
cow_digit: !byte 0
