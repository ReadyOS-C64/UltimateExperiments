; Share the counted-loop slot. The caller's return address selects the
; ordinal route in the banked worker. Counted loops have a common site.
.with_ordinal:
    jsr compact_ordinal_entry
compact_counted_site = *-1
    rts
compact_ordinal_entry:
    php
    sei
    pha
    lda $01
    pha
    and #$f8
    sta $01
    jmp compact_ordinal_worker
compact_ordinal_return:
    sta $01
    pla
    plp
    rts

; All scoped source-page fetches issue the same immediate read.
ordinal_parse_dma_entry:
    php
    sei
!ifdef ordinal_typed_loops { sta .dma_command+1 }
    lda $01
    pha
!ifdef ordinal_typed_loops {
    lda #$35                    ; REU reads must see the rows beneath KERNAL
} else {
    ora #6
}
    sta $01
!ifdef ordinal_typed_loops {
.dma_command:
}
    lda #$91
    jsr dma
    pla
    sta $01
!ifdef ordinal_typed_loops {
    lda .dma_command+1
} else {
    lda #$91
}
    plp
    rts
    !if *-.with_ordinal > 47 { !error "Compact ordinal veneer crosses the counted-loop slot" }
    !fill .with_ordinal+47-*,0
