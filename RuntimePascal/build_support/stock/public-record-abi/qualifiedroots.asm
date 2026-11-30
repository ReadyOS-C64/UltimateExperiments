!zone lookup_qualified_signature_root
lookup_qualified_signature_root:
    sta qualified_schema_zp
    ldy qualified_root_count
.next:
    dey
    bmi .bad
    cmp qualified_roots_lo,y
    bne .next
    pha
    txa
    cmp qualified_roots_hi,y
    beq .found
    pla
    jmp .next
.found:
    pla
    txa
    clc
    adc #>qualified_object
    sta qualified_schema_zp+1
    clc
    rts
.bad:
    sec
    rts

read_qualified_schema_packet:
    ldy #1
    lda (qualified_schema_zp),y
    tax
    dey
    lda (qualified_schema_zp),y
    pha
    lda qualified_schema_zp
    clc
    adc #2
    sta qualified_schema_zp
    bcc +
    inc qualified_schema_zp+1
+   pla
    clc
    rts

