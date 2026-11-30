; Emit the two Record-specific stack recipes through the normal code cursor.
; The dispatcher supplies A=0 for source arguments and A=1 for an actual.
!zone record_string_expression_emit
!if * <> record_string_expression_emit { !error "Record string Emit entry moved" }
    bne .address
    stx .destination_bound+1
    stx .source_bound+1
    tax
    beq .next
.address:
    ldx #.actual_address-.code
.next:
    lda .code,x
    beq .done
    jsr put
    inx
    bne .next
.done:
    rts

.code:
    ; Save the allocation address below the three hidden words. The
    ; explicit Record endpoint follows them in the Array.WriteXB call.
    tay
    pha
    txa
    pha
.destination_bound:
    lda #0
    pha
    lda #$80
    pha
.source_bound:
    lda #0
    pha
    lda #$d1
    pha
    tya
    pha
    txa
    pha
    !byte 0
.actual_address:
    ; Drop the pooled actual's capacity word and decode its physical page.
    pla
    pla
    pla
    cmp #string_pool_page_four_shape
    bne .pool_page
    lda #array_reference|array_element_address
.pool_page:
    eor #(array_reference xor (>string_concat_buffer))
    pha                         ; the offset word's low byte is still stacked
    !byte 0
end_record_string_expression_emit:
