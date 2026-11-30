; The snapshot uses the high byte of the otherwise zero destination capacity.
; $010a,X is its position before read_word_arg would push a return address.
    tsx
    lda $010a,x
    cmp #record_snapshot_tag
    bne .range
    jsr string_range_error       ; retain a previous index or pointer error
    jmp record_snapshot_return
.range:
    jmp string_range_error
