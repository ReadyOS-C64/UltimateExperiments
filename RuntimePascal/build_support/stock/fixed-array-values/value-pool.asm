; Array values share the string checkpoint and the same downward floor.
; A/X is the inclusive byte extent ($0000 to $01ff). A raw array may
; cross CPU pages. String values continue to use their one-page entry.
!zone array_value_reserve
array_value_reserve:
    cpx #2
    bcs array_value_range
    ldy last_error
    bne array_value_range
    sta .last_low+1
    stx .last_high+1
    lda string_value_floor
    clc                          ; subtract the last offset plus one
.last_low:
    sbc #0
    tay
    lda string_value_floor_high
.last_high:
    sbc #0
    bcc .full
    cmp #>string_concat_buffer
    bcc .full
    cmp string_concat_page
    bcc .full
    beq .full
    tax
    tya
    jmp string_value_store_floor
.full:
    lda #err_stack
    bne array_value_error

array_value_range:
    lda #err_array_range
array_value_error:
    sec
    jmp runtime_value_error

; A function's hidden result begins zeroed. Reserve an actual through
; array_value_snapshot to avoid clearing bytes that will all be copied.
!zone array_value_reserve_result
array_value_reserve_result:
    sta .last+1
    stx .pages+1
    jsr array_value_reserve
    bcs .done
    sta ptr
    stx ptr+1
    lda #0
    tay
.pages:
    ldx #0
    beq .tail
-   sta (ptr),y
    iny
    bne -
    inc ptr+1
.tail:
    sta (ptr),y
.last:
    cpy #0
    beq .base
    iny
    bne .tail
.base:
    lda string_value_floor
    ldx string_value_floor_high
    clc
.done:
    rts
