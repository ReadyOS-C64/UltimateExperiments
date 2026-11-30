; The maximum product is 255 * 128, so adding a 9-bit base cannot wrap.
; Reject a word whose high byte would fall outside the arena.
!zone checked_strided_offset
checked_strided_offset:
    jsr add_wide_base
    ldy #err_array_range
checked_arena_offset:
    cpx #1
    bcc .access
    bne array_access_error
    cmp #$ff
    bne .access
    bit wide_array_mode
    bvs array_access_error
.access:
    jmp finish_wide_address
