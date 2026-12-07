; The provider cache fingerprint was checked before the Record lookup.
; A/X is the end before initialization. Carry is set by the caller's
; version check. A/X and carry return the older Record boundary and
; whether its prefix exists.
!zone peel_qualified_ordinal_record
peel_qualified_ordinal_record:
    sbc #3
    sta record_schema_source
    txa
    sbc #0
    tax
    adc #(>qualified_object)-1
    sta record_schema_source+1
    ldy #0
    lda (record_schema_source),y
    lsr
    bcc .return
    iny
    lda record_schema_source
    sbc (record_schema_source),y
    pha
    iny
    txa
    sbc (record_schema_source),y
    tax
    pla
.return:
    rts
