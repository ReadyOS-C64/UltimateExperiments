; X selects the physical slot of a borrowed formal without its $80 tag.
; Resolve its source name lane. Open-array formals keep origin zero.
; Return the two's complement of the declared origin in A (high), Y (low).
!zone fixed_array_formal_origin
fixed_array_borrowed_origin:
    txa
    and #$7f
    tax
    cpx #max_args*2             ; special borrowed IDs retain zero
    bcs .zero
fixed_array_formal_origin:
    txa
    ldy declaration_names_count
    beq .zero
-   dey
    cmp parameter_slots,y
    beq .found
    cpy #0
    bne -
.zero:
    lda #0
    tay
    rts
.found:
    tya
    ldx active_body
    jsr fixed_array_actual_lane
    ldy #1
    jsr fixed_array_expected_byte
    beq .zero
    iny
    jsr fixed_array_expected_byte
    sta .lower_low+1
    iny
    jsr fixed_array_expected_byte
    sta .lower_high+1
    lda #0
    sec
.lower_low:
    sbc #0
    tay
    lda #0
.lower_high:
    sbc #0
    rts
