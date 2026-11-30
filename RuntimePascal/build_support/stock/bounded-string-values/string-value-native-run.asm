; Called by indexed provider activation after every required DLL is resident.
; Carry selects a disk packet already staged at string_value_stock_stage.
; Return carry set on damage so the caller can make one checked disk retry.
; Overflow identifies a successful checkout that must be reset next Run.
!if (>string_concat_buffer & $40) = 0 { !error "String worker page cannot signal the Run lease" }
!zone checkout_string_values
checkout_string_values:
    lda required_heap_providers
!ifdef record_aggregate_run_loan {
    and #provider_string_value|provider_array_value
} else {
    and #provider_string_value
}
!ifdef readyos_string_header_stock {
    bne .checkout
    ldx readyos_comparator_pending
    beq .ordinary
.checkout:
    pha                          ; zero requests only the comparator
    !if <string_value_stock_stage | <indexed_string_stock_reu | <string_value_stock_bytes {
        !error "ReadyOS Run checkout requires whole REU pages"
    }
    lda #>string_value_stock_stage
    sta dma_c64+1
    bcs .select_checksum
    lda #>(indexed_string_stock_reu+$200)
    ldy #>string_value_stock_bytes
    jsr fetch_snapshot_pages
} else {
    beq .ordinary
    lda #>string_value_stock_stage
    sta dma_c64+1
    bcs .verify
    ldx #4
-   lda .descriptor,x
    sta dma_reu,x
    dex
    bpl -
    inx                           ; the page-aligned fetch starts at zero
    stx dma_c64
!if hosted {
    lda host_reu_bank
    sta dma_reu+2
}
    lda #$91
    jsr dma
}
!ifdef readyos_string_header_stock {
.select_checksum:
    pla
    pha
    bne .verify
!ifdef native_fixed_array_admission {
    lda #>string_comparator_stock
    sta dma_c64+1
} else {
    inc dma_c64+1
}
    lda #<string_comparator_stock
    sta dma_c64
}
.verify:
    lda string_value_stock_stage+string_value_stock_bytes-2
    cmp #<string_value_stock_seal
    bne .damaged
    lda string_value_stock_stage+string_value_stock_bytes-1
    cmp #>string_value_stock_seal
    bne .damaged
    ldx #>(string_value_stock_stage+string_value_stock_bytes)
    jsr checksum_through_page
    bne .damaged
!ifdef readyos_string_header_stock {
    ; A fixed copy keeps the independent suffix out of the decoder.
    ldx #string_comparator_bytes-1
-   lda string_comparator_stock,x
    sta compare_checked_strings,x
    dex
    bpl -
    pla
    beq .ordinary
}
    lda string_value_stock_stage+1
    eor #>string_concat_buffer
    ora string_value_stock_stage
!ifdef native_fixed_array_admission {
    bne .bad_destination
} else {
    bne .damaged
}
!ifdef native_fixed_array_admission {
    lda #5
} else {
    lda #4
}
    jsr unpack_staged
    lda #0
    sta string_value_floor
    lda #>string_concat_buffer
    sta string_concat_page
    bit string_concat_page       ; bit 6 signals a renewed lease next Run
    clc
    rts
.ordinary:
    clv
    clc
    rts
.damaged:
!ifdef readyos_string_header_stock {
    pla
}
.bad_destination:
    sec
    rts

!ifndef readyos_string_header_stock {
.descriptor:
    !word indexed_string_stock_reu+$200
    !byte 1-hosted
    !word string_value_stock_bytes
}
