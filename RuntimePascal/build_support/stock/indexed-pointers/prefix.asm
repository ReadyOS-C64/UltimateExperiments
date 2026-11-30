; Check the catalog prologue in a marked, canonical object. A/X is
; the code length before the existing trailer and initializer data.
; Return the JMP destination in A, or zero and carry set on failure.
; The source pointer retains its original value on either result.
!zone check_pointer_catalog_prefix
check_pointer_catalog_prefix:
    cpx #2
    bcs .bad
    sta pointer_target
    stx pointer_target+1
    cpx #0
    bne .extent
    cmp #pointer_catalog_records_offset+pointer_catalog_row_bytes+3
    bcc .bad
.extent:
    clc
    adc pointer_catalog_source
    txa
    adc pointer_catalog_source+1
    bcs .bad
    ldy #0
    lda (pointer_catalog_source),y
    cmp #$4c
    bne .bad
    ldy #2
    lda (pointer_catalog_source),y
    bne .bad
    iny
    lda (pointer_catalog_source),y
    beq .bad
    cmp #pointer_catalog_max_bytes+1
    bcs .bad
    tax
    clc
    adc #pointer_catalog_records_offset
    ldy #1
    cmp (pointer_catalog_source),y
    bne .bad
    clc
    adc #3                       ; leave space for the final RTS and scratch
    tay
    lda pointer_target+1
    bne .read
    cpy pointer_target           ; JMP destination plus RTS and scratch
    bcc .read
    bne .bad
.read:
    lda pointer_catalog_source
    pha
    clc
    adc #pointer_catalog_records_offset
    sta pointer_catalog_source
    lda pointer_catalog_source+1
    pha
    adc #0
    sta pointer_catalog_source+1
    txa
    jsr validate_pointer_catalog
    pla
    sta pointer_catalog_source+1
    pla
    sta pointer_catalog_source
    bcs .bad
    lda pointer_catalog_size
    adc #pointer_catalog_records_offset
    rts
.bad:
    lda #0
    sec
    rts
