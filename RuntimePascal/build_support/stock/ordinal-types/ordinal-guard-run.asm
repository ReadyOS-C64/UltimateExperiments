; A/X carries the complete unsigned value. The four bytes after JSR
; hold the inclusive lower and upper words. Skip them on every exit.
!ifndef ordinal_guard_stack_adjust { ordinal_guard_stack_adjust = 0 }
!zone ordinal_guard
ordinal_guard:
    !if ordinal_guard_stack_adjust = 0 { sta aux }
    stx aux+1
    tsx
    lda $0101+ordinal_guard_stack_adjust,x
    sta ptr
    clc
    adc #4
    sta $0101+ordinal_guard_stack_adjust,x
    lda $0102+ordinal_guard_stack_adjust,x
    sta ptr+1
    adc #0
    sta $0102+ordinal_guard_stack_adjust,x

    lda last_error
    bne .failed
    ldy #2
    lda aux+1
    cmp (ptr),y
    bcc .range
    bne .upper
    dey
    lda aux
    cmp (ptr),y
    bcc .range
.upper:
    ldy #4
    lda aux+1
    cmp (ptr),y
    bcc .accepted
    bne .range
    dey
    lda aux
    cmp (ptr),y
    beq .accepted
    bcs .range
.accepted:
    ldx aux+1
    lda aux
    clc
    rts
.range:
    lda #err_ordinal_range
    jsr runtime_value_error
.failed:
    sec
    rts
end_ordinal_guard_worker:
