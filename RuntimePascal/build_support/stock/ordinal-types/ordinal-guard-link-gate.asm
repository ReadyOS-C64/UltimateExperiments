; The banked worker sees the current relocation index and reserve entry.
!zone ordinal_link_gate
ordinal_link_gate:
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    jsr validate_ordinal_guard
    pla
    sta $01
    bcs .bad
    plp
    clc
    rts
.bad:
    plp
    sec
    rts
end_ordinal_link_gate:
