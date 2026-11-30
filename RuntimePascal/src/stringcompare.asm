; Read both strings in logical arena order. Return 0, 1, or 2 for the
; left operand less than, equal to, or greater than the right operand.
!zone compare_checked_strings
compare_checked_strings:
    sta .right_length
    ldx #1
-   lda string_right_address,x
    sta .right+1,x
    lda string_left_address,x
    sta .left+1,x
    sta .length+1,x
    dex
    bpl -
.length:
    lda $ffff
    cmp string_left_capacity
    beq +
    bcc +
    jmp string_range_error
+   cmp .right_length
    php                          ; lengths settle a matching prefix
    bcc .count
    lda .right_length
.count:
    tay
    beq .prefix
    ldx string_left_upper_page
.advance:
    inc .left+1
    bne +
    stx .left+2
+   inc .right+1
    bne +
    lda string_right_upper_page
    sta .right+2
+
.left:
    lda $ffff
.right:
    cmp $ffff
    bne .different
    dey
    bne .advance
.prefix:
    plp
    beq .equal
    bcc .less
    bcs .greater
.different:
    pla                          ; discard the length flags
    bcc .less
.greater:
    lda #2
    bne .done
.equal:
    lda #1
    bne .done
.less:
    lda #0
.done:
    ldx #0
    rts
.right_length: !byte 0
