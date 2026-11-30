; Append the initialized span after the code and its scratch bytes.
!zone append_array_initial

append_array_initial:
    lda array_image_length
    ora array_image_length+1
    beq .done
.next:
    tya
    pha
    ldx array_image_start
    ldy array_image_start+1
    jsr array_work_read
    tax
    pla
    tay
    txa
    jsr put
    inc array_image_start
    bne +
    inc array_image_start+1
+   jsr count_array_image_byte
    bne .next
.done:
    rts
