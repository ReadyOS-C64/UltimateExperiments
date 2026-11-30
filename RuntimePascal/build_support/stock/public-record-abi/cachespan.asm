; Read or verify a span in a published DLL's canonical code bytes.
; X selects the live slot. The caller supplies a CPU pointer, a code
; offset, and a nonempty length. Carry set means a bad span or a failed
; REU operation. All geometry is checked before the first transfer.
; The caller must use structurally checked object offsets. Cache page
; padding is addressable when the final page is stored in full.
cache_span_address = cache_span_work
cache_span_offset = cache_span_address+2
cache_span_length = cache_span_offset+2
cache_span_slot = cache_span_length+2
cs_end = cache_span_slot+1
cache_span_work_end = cs_end+2

!zone cached_code_span
read_cached_code_span:
    lda #$91
    bne .start

verify_cached_code_span:
    lda #$93
.start:
    sta .command+1
    cpx #max_modules
    bcs .bad
    lda slot_bits,x
    and module_slots
    beq .bad
    stx cache_span_slot
    lda cache_span_length+1
    ora cache_span_offset+1
    cmp #2
    bcs .bad
    lda cache_span_length+1
    ora cache_span_length
    beq .bad
    lda cache_span_address
    clc
    adc cache_span_length
    lda cache_span_address+1
    adc cache_span_length+1
    bcs .bad
    lda cache_span_offset
    clc
    adc cache_span_length
    sta cs_end
    lda cache_span_offset+1
    adc cache_span_length+1
    sta cs_end+1
    jsr stored_end
    bcs .bad
    cpx cs_end+1
    bcc .bad
    bne .route
    cmp cs_end
    bcs .route
.bad:
    sec
    rts
.route:
    lda cache_span_offset+1
    bne .tail_only
    jsr .descriptor
    inc dma_reu+1                ; canonical code follows slot metadata
    lda cache_span_offset
    sta dma_reu
    ldx cs_end+1
    beq .base_only
    cpx #1
    bne .split
    lda cs_end
    beq .base_only
.split:
    lda #0
    sec
    sbc cache_span_offset
    sta dma_len
    lda #1
    sbc #0
    sta dma_len+1
    jsr .initial_address
    jsr .transfer
    bcs .bad
    jsr .extension
    ; The second CPU chunk begins one base-page remainder later.
    lda cache_span_address
    sec
    sbc cache_span_offset
    sta dma_c64
    lda cache_span_address+1
    adc #0
    sta dma_c64+1
    lda cs_end
    sta dma_len
    ldx cs_end+1
    dex
    stx dma_len+1
    jmp .transfer
.tail_only:
    jsr .extension
    lda cache_span_offset
    clc
    adc dma_reu
    sta dma_reu
.base_only:
    jsr .initial_address
    lda cache_span_length
    sta dma_len
    lda cache_span_length+1
    sta dma_len+1
    jmp .transfer

.initial_address:
    lda cache_span_address
    sta dma_c64
    lda cache_span_address+1
    sta dma_c64+1
    rts

; The resident routines use pending_slot when configuring an overflow
; page. Restore the candidate slot before any DMA can return to Link.
.descriptor:
    lda pending_slot
    pha
    lda cache_span_slot
    sta pending_slot
    jsr cache_descriptor
    pla
    sta pending_slot
    rts
.extension:
    jsr .descriptor
    ldx cache_span_slot
    lda pending_slot
    pha
    stx pending_slot
    lda module_extensions,x
    tax
    ldy #0
    jsr extension_descriptor
    pla
    sta pending_slot
    rts

.transfer:
    php
    sei
.command:
    lda #0
    jsr dma
    lda $df00
    plp
    and #$60                    ; transfer complete, verify error clear
    cmp #$40
    beq .ok
    sec
    rts
.ok:
    clc
    rts

; End of physically stored code in A/X. Full extensions must use the
; lower half of their page. Compact halves cannot overrun their neighbor.
!zone stored_end
stored_end:
    lda module_compact_size,x
    tay
    lda module_extensions,x
    beq .base
    cmp #overflow_extension
    beq .overflow
    cmp #cache_extension_halves+1
    bcs .bad
    cpy #0
    bne .extension
    lsr
    bcc .bad
    bcs .extension
.overflow:
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    beq .bad
}
.extension:
    ldx #1
    bne .tail
.base:
    ldx #0
    cpy #implicit_extension
    beq .complete
.tail:
    cpy #0
    beq .complete
    cpy #compact_limit+1
    bcs .bad
    tya
    rts
.complete:
    inx
    lda #0
    clc
    rts
.bad:
    sec
    rts
