; No KERNAL channel entry is used by native Build. KERNAL IRQ state
; between the two loans and the file count in zero page stay live.
!zone record_selector_compile
!ifndef record_selector_report_checkout { record_selector_report_checkout = 0 }
!macro record_selector_copy .transfer_target {
    lda #$90
    ldy #1
    jsr .transfer_target
    lda #$91
    dey
    jsr .transfer_target
}
!if record_selector_report_checkout {
record_selector_report_prepare:
    +record_selector_copy .transfer
record_selector_verify_payload = *
    jsr .verify
    beq +
    jmp record_selector_report_restore
+
!ifdef record_selector_emit_park {
    ; Keep the verified Emit row for the native Parse-to-Emit handoff.
    lda #$90
    ldy #record_selector_emit_park-stock_rprsel_page
    ldx #1
    jsr .transfer_span
}
    lda #0
    sta last_error
    ; Return to the report loader first so it can restore the validator
    ; pages. Its next RTS starts native Build, whose RTS retires the loan.
    pla
    tay
    pla
    tax
    lda #>(record_selector_low_cleanup-1)
    pha
    lda #<(record_selector_low_cleanup-1)
    pha
    lda #>(record_selector_native_start-1)
    pha
    lda #<(record_selector_native_start-1)
    pha
    txa
    pha
    tya
    pha
    rts

record_selector_report_restore:
    lda #$91
    ldy #1
    jmp .transfer
} else {
record_selector_compile:
    +record_selector_copy .transfer
record_selector_verify_payload = *
    jsr .verify
    beq .native
    lda #err_reu
    jsr fail
    bcs .restore
.native:
!if hosted {
    jsr build_with_indexed_gateway
} else {
    lda #phase_parse
    jsr compile_candidate
}
.restore:
    php
    pha
    lda #$91
    ldy #1
    jsr .transfer
    pla
    plp
    rts
}

.verify:
    lda #0
    sta .rolling+1
    tay
.check_parse:
    clc
    adc parse_record_selector_dispatch,y
    jsr .fold
    cpy #record_selector_parse_bytes
    bcc .check_parse
    ldy #0
.check_emit:
    clc
    adc emit_record_selector_dispatch,y
    jsr .fold
    cpy #record_selector_emit_bytes
    bcc .check_emit
    cmp emit_record_selector_dispatch+record_selector_emit_bytes
    bne .checked
    lda .rolling+1
    cmp emit_record_selector_dispatch+record_selector_emit_bytes+1
.checked:
    rts
.fold:
    tax
    clc
.rolling:
    adc #0
    sta .rolling+1
    txa
    iny
    rts

.transfer:
!ifdef record_selector_emit_park {
    ldx #0
.transfer_span:
    stx .first+1
}
    sta .command+1
    tya
    clc
    adc #stock_rprsel_page
    jsr source_reu_setup
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    lda #>parse_record_selector_dispatch
    sta dma_c64+1
.first:
    ldx #0
.next:
    txa
    lsr
    ror
    sta dma_reu
    lda .low_addresses,x
    sta dma_c64
    lda .lengths,x
    sta dma_len
.command:
    lda #0
    jsr dma
    inx
    cpx #2
    bcc .next
    rts
.low_addresses: !byte <parse_record_selector_dispatch,<emit_record_selector_dispatch
.lengths: !byte record_selector_parse_bytes,record_selector_emit_bytes+2
