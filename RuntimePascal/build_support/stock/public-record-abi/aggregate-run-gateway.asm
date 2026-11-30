; Some aggregate operations finish in the existing wide or frame
; worker. Use the native Array gate's saved port byte and replace that
; gate's return address so the stack arguments stay at their offsets.
!zone dispatch_banked_record_bound
dispatch_banked_record_bound:
    cpx #record_field_array_copy
    bcs .bank
    txa
    and #$f8
    cmp #$c8
    bne .ordinary
.bank:
    stx .high+1
    php
    sei
    pla
    sta .status+1
    tsx
    lda #<(.restore-1)
    sta $0101,x
    lda #>(.restore-1)
    sta $0102,x
    lda $01
    and #$fc                     ; expose RAM beneath I/O and the ROMs
    sta $01
.high:
    ldx #0
    jmp record_bound_vector
.restore:
    tay
    pla                          ; the original port saved by array_wide_enter
    sta $01
.status:
    lda #0
    pha
    plp
    tya
    rts
.ordinary:
    jmp classify_wide_bound
end_banked_record_index:
