; The native bounded reader admitted the packed Emit suffix. Copy only
; these bytes into the unused counted-loop worker tail.
!zone ordinal_park_emit
ordinal_park_emit:
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    ldx #ordinal_emit_suffix_bytes-1
.byte:
    lda bounded_compiler_stage,x
    sta ordinal_emit_suffix_ram,x
    dex
    bpl .byte
    pla
    sta $01
    plp
    clc
    rts
