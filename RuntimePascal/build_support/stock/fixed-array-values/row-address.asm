; X is the combined body or extern ordinal used by the string rows.
; Return the address of the four exact array lanes in A/Y. Preserve X.
!zone fixed_array_signature_row
fixed_array_signature_row:
    txa
    cmp #max_bodies
    bcc .body
    sbc #max_bodies
    ldy #>fixed_array_alias_rows
    bne .offset
.body:
    ldy #>fixed_array_body_rows
    adc #((fixed_array_body_rows & $ff)/16)
.offset:
    asl
    asl
    asl
    asl
    rts
