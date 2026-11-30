; A describes the width of the most recently scanned field group.
; Keep bit 7 on each word offset while advancing across the group.
layout_record_fields:
    sta record_group_width
    lsr
    lda array_span
    bcs +
    ora #$80
+   tay
    ldx record_group_start
.field:
    txa
    clc
    adc #record_field_size
    tax
    tya
    sta record_names-1,x
    clc
    adc record_group_width
    tay
    cpx record_field_count
    bne .field
    and #$7f
    sta array_span
    rts
