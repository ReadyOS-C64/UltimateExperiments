; The complete checked stream is in ordinary RAM and the unpacker
; touches no I/O. Both block destinations stay valid after restoration.
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
    jsr unpack_two_staged_blocks
    pla
    sta $01
    plp
