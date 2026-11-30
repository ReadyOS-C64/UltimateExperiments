; Only the two counted-loop lowering calls borrow the RAM beneath I/O.
; A selects one of the fixed jumps at the start of the worker. Catch
; parser unwinds here so both success and abort restore the CPU mapping.
.with_ordinal:
    sta .ordinal_jump+1
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
    lda parse_sp
    pha
    jsr .ordinal_call
    tay
    pla
    sta parse_sp
    pla
    sta $01
    bcs .ordinal_abort
    plp
    rts
.ordinal_abort:
    plp
    tya
    ldx parse_sp
    txs
    jmp fail
.ordinal_call:
    tsx
    stx parse_sp
.ordinal_jump:
    jmp ordinal_loop_ram
