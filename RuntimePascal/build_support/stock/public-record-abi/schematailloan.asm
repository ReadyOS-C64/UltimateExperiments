; The resident controller has already exchanged the first eleven
; pages. The qualifier uses only those pages. These entries exchange
; the signed schema tool's upper pages for the duration of its call.
!zone schema_extended_loan
schema_validate_entry:
    ldy #0
    beq .invoke
schema_encode_entry:
    ldy #1
    bne .invoke
schema_append_entry:
    ldy #2
    bne .invoke
schema_match_entry:
    ldy #3
.invoke:
    pha
    lda .entry_low,y
    sta .entry+1
    lda .entry_high,y
    sta .entry+2
    jsr .exchange
    pla
.entry:
    jsr $ffff
    php
    pha
    jsr .exchange
    pla
    plp
    rts
.exchange:
    lda #>schema_tail_reu
    jsr source_reu_setup
    lda #>(schema_tool_ram+schema_loan_pages*$100)
    sta dma_c64+1
    lda #schema_tail_pages
    sta dma_len+1
    lda #$92
    jmp dma
.entry_low:
    !byte <validate_schema_payload,<encode_schema_payload,<append_schema_payload,<compare_published_record
.entry_high:
    !byte >validate_schema_payload,>encode_schema_payload,>append_schema_payload,>compare_published_record
