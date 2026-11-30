; The banked worker sees four intervening bytes before the DLL's
; return address: this call, the saved CPU port and the saved status.
!zone ordinal_runtime_gate
ordinal_runtime_gate:
    php
    sei
    sta aux
    lda $01
    pha
    and #$fc
    sta $01
    jsr ordinal_guard
    pla
    sta $01
    bcs .failed
    plp
    lda aux
    clc
    rts
.failed:
    plp
    sec
    rts
end_ordinal_runtime_gate:
