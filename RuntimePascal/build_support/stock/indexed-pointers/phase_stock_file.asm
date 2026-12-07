; The caller checks the packet's seal in CPU RAM before using it.
!ifdef stock_cache_enabled {
!zone phase_stock_memory
read_catalog_file:
    ldx #>catalog_file_stage
!if hosted {
    lda #stock_rpcath_page
    ldy #stock_rpcath_pages
} else {
    lda #stock_rpcats_page
    ldy #stock_rpcats_pages
}
    bne .copy

!ifndef catalog_stock_only {
read_indexed_run_file:
    ldx #>indexed_string_stock_start
!if hosted {
    lda #stock_rpindh_page
    ldy #stock_rpindh_pages
} else {
    lda #stock_rpinds_page
    ldy #stock_rpinds_pages
}
}

.copy:
    sta dma_reu+1
    stx dma_c64+1
    sty dma_len+1
    lda stock_cache_bank
    beq .missing
    sta dma_reu+2
    lda #0
    sta dma_reu
    sta dma_c64
    sta dma_len
    lda #$91
    jsr dma
    clc
    rts
.missing:
    sec
    rts
} else {
; Read exactly the described number of whole pages. The caller checks
; the packet's own checksum before decoding or saving it.
!ifdef catalog_stock_only {
!zone phase_stock_file
read_catalog_file:
    lda #>catalog_file_stage
    sta .store+2
    lda #0
    sta .store+1
    ldx #<.catalog
    ldy #>.catalog
} else {
read_catalog_file:
    ldx #0
    beq read_phase_stock_file
read_indexed_run_file:
    ldx #1

!zone phase_stock_file
read_phase_stock_file:
    lda .starts,x
    sta .store+2
    lda .ends,x
    sta .limit+1
    lda #0
    sta .store+1
!ifdef catalog_stock_name_page {
    ldy #>.catalog
} else {
    ldy .name_high,x
}
    lda .name_low,x
    tax
}
    lda #8
    jsr $ffbd
    jsr host_source_drive
    ldy #2
    tya
    jsr $ffba
    jsr $ffc0
    bcs .done
    ldx #2
    jsr $ffc6
    bcs .close
.next:
    jsr $ffcf
.store:
    sta $ffff
    inc .store+1
    bne .status
    inc .store+2
    lda .store+2
!ifdef catalog_stock_only {
    cmp #>catalog_link_end
} else {
.limit:
    cmp #0
}
    beq .last
.status:
    jsr $ffb7
    beq .next
!ifndef ordinal_link_gate {
    bne .failed
.last:
    jsr $ffb7
    cmp #$40
    bne .failed
    clc
    bcc .close
}
.failed:
    sec
.close:
    php
    jsr $ffcc
    lda #2
    jsr $ffc3
    plp
.done:
    rts
!ifdef ordinal_link_gate {
.last:
    jsr $ffb7
    cmp #$40
    bne .failed
    clc
    bcc .close
}
!ifndef catalog_stock_only {
!ifdef string_value_checkout_ram {
.starts: !byte >catalog_file_stage, >indexed_string_stock_start
.ends: !byte >catalog_link_end, >indexed_string_stock_end
} else {
.starts: !byte >catalog_file_stage, >(meta-$200)
.ends: !byte >catalog_link_end, >meta
}
.name_low: !byte <.catalog, <.indexed
!ifndef catalog_stock_name_page {
.name_high: !byte >.catalog, >.indexed
}
}
!if hosted {
.catalog: !text "RPCATH,S"
    !ifndef catalog_stock_only {
.indexed: !text "RPINDH,S"
    }
} else {
.catalog: !text "RPCATS,S"
.indexed: !text "RPINDS,S"
}
!ifdef catalog_stock_only {
    !if *-.catalog <> 8 { !error "checked Link stock name must occupy eight bytes" }
} else {
    !if *-.catalog <> 16 { !error "checked phase stock names must occupy eight bytes each" }
    !ifdef catalog_stock_name_page {
        !if >.catalog <> >.indexed { !error "standalone phase stock names must share a page" }
    }
}
}
