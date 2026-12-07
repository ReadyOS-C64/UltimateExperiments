; The shell loan checks this two-page installer before invoking it.
; Verify the payload before installing into any of the live Parse loans.
!zone install_decoded_record_stock
.rolling = ptr
* = record_value_packet_ram
install_decoded_record_stock:
    ldx #0
    jsr .fetch_page
    lda staging+stock_mirror_bank_offset
    cmp #$ff
    beq .software
    cmp stock_cache_bank
    beq .mirror_bad
    sta .mirror+1
    ldx #stock_rpvalh_page+2
.compare_page:
    jsr .fetch_page
.mirror:
    lda #0
    sta dma_reu+2
    lda #$93                    ; REU compare, CPU staging is unchanged
    jsr dma
    lda $df00
    and #$60
    cmp #$40                    ; complete and no mismatch
    bne .mirror_bad
    inx
    cpx #stock_rpvalh_page+stock_rpvalh_pages
    bne .compare_page
    jmp .verified
.mirror_bad:
    sec
    rts

.software:
    lda ptr
    pha
    lda #0
    sta .sum+1
    sta .rolling
    ldx #stock_rpvalh_page+2
.page:
    jsr .fetch_page
    txa
    pha
    ldx #0
.sum:
    lda #0
.check_byte:
    ; X advances by a complete group. All indexed reads stay on this page.
    !for column, 0, 7 {
        clc
        adc staging+column,x
        tay
        clc
        adc .rolling
        sta .rolling
        tya
    }
    txa
    clc
    adc #8
    tax
    tya
    bcc .check_byte
    sta .sum+1
    pla
    tax
    inx
    cpx #stock_rpvalh_page+stock_rpvalh_pages
    beq +
    jmp .page
+
    ldy .rolling
    pla
    sta ptr
    lda .sum+1
    cmp #record_decoded_sum
    bne .bad
    tya
    cmp #record_decoded_rolling
    bne .bad

.verified:
    ldx #0
.next:
    lda #<descriptors
    ldy #>descriptors
    jsr prepare_selected_descriptor
    sty .index+1
    lda stock_cache_bank
    sta dma_reu+2
    lda dma_c64+1
    and #$f0
    cmp #$d0
    beq .shadow
    lda #$91
    jsr dma
.advance:
.index:
    ldx #0
    cpx #descriptor_bytes
    bcc .next
!ifdef ordinal_typed_loops {
    ; Exactly two pages remain in the pre-Parse staging loan.
    lda #stock_rposyn_page
    jsr source_reu_setup
    lda ordinal_stock_bank
    sta dma_reu+2
    lda #>staging
    sta dma_c64+1
    lda #2
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>(staging+$200)
    jsr checksum_through_page
    bne .bad
}
    clc
    rts
.bad:
    sec
    rts

.fetch_page:
    txa
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>staging
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jmp dma

.shadow:
    ; Arm the REU while I/O is visible, then trigger with RAM mapped in.
    ; The trigger writes back the original byte at $FF00.
    php
    sei
    lda #$81
    jsr dma
    lda $01
    pha
    and #$fc
    sta $01
    lda $ff00
    sta $ff00
    pla
    sta $01
    plp
    jmp .advance

staging = record_value_packet_ram+$200
descriptors:
