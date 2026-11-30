; Called after the original indexed/string checkout returns. The
; transfer adapter uses A=$91 for a fetch, $90 for a verified refill.
; The cold reader reports carry if it did not reach the exact packet end.
!zone checkout_array_value_worker
checkout_array_value_worker:
!ifdef native_fixed_array_admission {
    lda required_heap_providers
    and #provider_array_value
    beq .return
} else {
    php
    sei
    lda #<classify_wide_bound   ; prevent stale gateways after a failed retry
    ldx #>classify_wide_bound
    jsr .store_dispatch
    plp
}
    lda #$91
    jsr transfer_array_value_stock
    jsr .check
    bcc .install
    jsr read_array_value_stock
    bcs .io
    jsr .check
    bcs .damaged
    jsr .install
    lda #$90
!ifdef native_fixed_array_admission {
    ; The transfer adapter and DMA preserve the installer's C and V.
    jmp transfer_array_value_stock
} else {
    jsr transfer_array_value_stock
    clc
    rts
}
.io:
    lda #err_source_io
!ifdef native_fixed_array_admission {
    jmp fail
} else {
    sec
    rts
}
.damaged:
    lda #err_reu
!ifdef native_fixed_array_admission {
    jmp fail
} else {
    sec
    rts
}
.check:
    lda array_value_stock_end-2
    cmp #<array_value_stock_seal
    bne .bad
    lda array_value_stock_end-1
    cmp #>array_value_stock_seal
    bne .bad
    lda array_value_stock_ram
    eor #<array_value_gateway_ram
    bne .bad
    lda array_value_stock_ram+1
    cmp #>array_value_gateway_ram
    bne .bad
    lda array_value_stock_ram+array_value_bank_block_offset
!ifdef native_fixed_array_admission {
    !if <array_value_worker_ram { !error "Fixed-array high Run worker must remain page aligned" }
} else {
    eor #<array_value_worker_ram
}
    bne .bad
    lda array_value_stock_ram+array_value_bank_block_offset+1
    cmp #>array_value_worker_ram
    bne .bad
!ifndef native_fixed_array_admission {
    lda #<array_value_stock_ram
    sta dma_c64
    lda #>array_value_stock_ram
    sta dma_c64+1
}
    ldx #>array_value_stock_end
    jsr checksum_through_page
    bne .bad
    clc
.return:
    rts
.bad:
    sec
    rts
.install:
    php
    sei
    lda $01
    pha
    and #$fd
    ora #1
    sta $01
    jsr unpack_two_staged_blocks
    lda #<dispatch_array_value_bound
    ldx #>dispatch_array_value_bound
!ifdef native_fixed_array_admission {
    sta array_value_bound_dispatch
    stx array_value_bound_dispatch+1
    lda #$20                    ; JSR to cleanup in the installed low worker
    sta fixed_array_run_return_patch
    lda #<finish_array_value_run
    sta fixed_array_run_return_patch+1
    lda #>finish_array_value_run
    sta fixed_array_run_return_patch+2
} else {
    jsr .store_dispatch
}
    pla
    sta $01
    plp
!ifdef native_fixed_array_admission {
    bit string_concat_page      ; restore the pool's per-Run lease flag
    ; PLP restored the successful checksum's clear carry.
    rts
} else {
    clc
    rts
.store_dispatch:
    sta array_value_bound_dispatch
    stx array_value_bound_dispatch+1
    rts
}

!if * > array_value_checkout_end {
    !error "Fixed-array installer exceeds its transient Run scratch"
}
