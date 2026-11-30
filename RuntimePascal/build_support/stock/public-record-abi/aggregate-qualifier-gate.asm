; Cache lookup and DMA run with I/O visible. Only the schema planner and
; commit worker use the RAM beneath I/O, and they perform no DMA or ROM calls.
!zone materialize_record_schema
materialize_record_schema:
    tay
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
    tya
    jsr materialize_banked_record_schema
    tay
    pla
    sta $01
    bcs .failed
    plp
    tya
    clc
    rts
.failed:
    plp
    tya
    sec
    rts
