; The native typed and optional Record trailer is complete. Append the
; signed ordinal data at Y in the current code page. The corresponding
; array initializer has not been emitted, so keep room for its exact size.
; The visible phase gate has already selected RAM beneath I/O.
!zone emit_public_ordinal_trailer
emit_public_ordinal_trailer:
    sta ordinal_wire_flags
    lda ordinal_target
    pha
    lda ordinal_target+1
    pha
    sty ordinal_target
    lda put_byte+2
    sta ordinal_target+1

    lda #1
    sec
    sbc code_page
    sta .capacity_high+1
    tya
    eor #$ff
    sec
    sbc array_image_length
    pha
.capacity_high:
    lda #0
    sbc array_image_length+1
    tax
    pla
    bcc .restore
    jsr publish_signed_ordinal_trailer
    bcs .restore

    clc
    adc ordinal_target
    tay
    txa
    adc code_page
    sta code_page
    clc
    adc #>object
    sta put_byte+2
    lda #object_ordinal_types
    sta magic+2
    clc
.restore:
    php
    pla
    tax                         ; keep the publisher status out of the pointer pops
    pla
    sta ordinal_target+1
    pla
    sta ordinal_target
    txa
    pha
    plp
    rts
