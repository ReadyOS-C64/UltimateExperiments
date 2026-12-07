; The qualifier is finished with its fetched object. Reuse that object's
; second page before the native tool restores the caller's workspace.
ordinal_callable_refill_stage = qualified_object+$100
!if ordinal_callable_refill_stage+$100 > qualified_tool_end {
    !error "Callable refill crosses the retired qualifier object"
}

!zone refill_readyos_callable_parse
refill_readyos_callable_parse:
    lda active_overlay
    cmp #phase_parse
    beq .parse
    clc
    rts
.parse:
    ; Pascal and Assembly use the same callable header parser, which
    ; shares its high RAM window with the Record materializer.
    ; The next Record lookup reloads its image with its owner rows parked.
    lda #ordinal_qualifier_reload_flag
    sta record_qualifier_loaded
    php
    lda $01
    pha
    and #$fe
    ora #6
    sta $01
!ifdef stock_cache_enabled {
    lda #stock_rpclh_page
    ldx #stock_rpclh_pages
    jsr open_cached_stock
} else {
    lda #.name_end-.name
    ldx #<.name
    ldy #>.name
    jsr open_record_stock
}
    bcs .error
    lda #0
    sta .index
.page:
    lda #>ordinal_callable_refill_stage
    ldx #>(ordinal_callable_refill_stage+$100)
    jsr read_record_pages_at
    bcs .error
    ldx .index
    cpx #ordinal_callable_refill_pages-1
    tya
    bcc +
    eor #$40
+   bne .error
    lda ordinal_callable_refill_stage+$fe
    cmp ordinal_callable_refill_seal_lo,x
    bne .error
    lda ordinal_callable_refill_stage+$ff
    cmp ordinal_callable_refill_seal_hi,x
    bne .error
    lda #<ordinal_callable_refill_stage
    sta dma_c64
    lda #>ordinal_callable_refill_stage
    sta dma_c64+1
    ldx #>(ordinal_callable_refill_stage+$100)
    jsr checksum_through_page
    bne .error
    ; Keep disk reads in the caller's normal visible map.
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
    jsr unpack_staged_block
    pla
    sta $01
    plp
    inc .index
    lda .index
    cmp #ordinal_callable_refill_pages
    bcc .page
    clc
    jmp .close
.error:
    sec
.close:
    jsr close_record_stock
    pla
    sta $01
    bcs .bad
    plp
    clc
    rts
.bad:
    plp
    sec
    rts
.index: !byte 0
.name: !text "RPCLH,S"
.name_end:
