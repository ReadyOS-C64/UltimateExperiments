; The retained REU schema seed contains these two entry points. Move
; the disk driver above its input and output before loading the codec.
    jmp aggregate_schema_validate
    jmp aggregate_schema_match

!zone stage_aggregate_schema
aggregate_schema_validate:
    ldy #0
    beq .stage
aggregate_schema_match:
    ldy #3
.stage:
    pha
    txa
    pha
    tya
    pha
    ldx #end_schema_driver-seed_schema_driver-1
-   lda seed_schema_driver,x
    sta record_schema_driver_ram,x
    dex
    cpx #$ff
    bne -
    jmp load_aggregate_schema

!ifdef ordinal_schema_decode_cache {
run_stock_name_address = *
    !text run_stock_name
run_stock_name_length = *-run_stock_name_address
}

seed_schema_driver:
!pseudopc record_schema_driver_ram {
!zone load_aggregate_schema
load_aggregate_schema:
!ifdef ordinal_schema_decode_cache {
    php
}
    lda $01
    pha
    and #$fe
    ora #$06                     ; KERNAL and serial I/O, with BASIC hidden
    sta $01
    lda #>record_schema_cache_ram
    ldx #>run_stock_start
    jsr copy_schema_stock
    jsr check_schema_stock
    bcc .decode
    jsr read_run_stock
    bcs .return
    jsr check_schema_stock
    bcs .return
    lda #>run_stock_start
    ldx #>record_schema_cache_ram
    jsr copy_schema_stock
.decode:
!ifdef ordinal_schema_decode_cache {
    sei
    lda #>record_schema_cache_ram
    sta dma_c64+1
    lda $01
    and #$fc
    sta $01
}
aggregate_schema_decode_call = *
    jsr unpack_staged_block
.return:
    pla
    sta $01
!ifdef ordinal_schema_decode_cache {
    rol .carry+1
    plp
.carry:
    lda #0
    lsr
}
    pla
    sta .entry+1
    pla
    tax
    pla
    bcs .failed
.entry:
    jmp schema_tool_ram          ; the codec can now reuse the driver bytes
.failed:
    rts

!zone check_schema_stock
check_schema_stock:
    lda run_stock_end-2
    cmp #<aggregate_schema_seal
    bne .damaged
    lda run_stock_end-1
    cmp #>aggregate_schema_seal
    bne .damaged
    lda run_stock_start
!ifdef ordinal_schema_decode_cache {
    !if <schema_tool_ram { !error "Banked schema checkout requires a page-aligned destination" }
} else {
    cmp #<schema_tool_ram
}
    bne .damaged
    lda run_stock_start+1
    cmp #>schema_tool_ram
    bne .damaged
    lda #<run_stock_start
    sta dma_c64
    lda #>run_stock_start
    sta dma_c64+1
    ldx #>run_stock_end
    jsr checksum_through_page
    bne .damaged
    clc
    rts
.damaged:
    sec
    rts

; A/X name the source/destination pages. No REU bank is needed for the
; warm packet. Run can replace the cache tail with its own worker.
!zone copy_schema_stock
copy_schema_stock:
    sta .read+2
    stx .write+2
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    ldx #>(run_stock_end-run_stock_start)
    ldy #0
.read:
    lda $ff00,y
.write:
    sta $ff00,y
    iny
    bne .read
    inc .read+2
    inc .write+2
    dex
    bne .read
    pla
    sta $01
    plp
    rts

!source "read-run-stock.asm"
    !if * > schema_tool_ram+schema_loan_pages*$100 {
        !error "aggregate schema driver exceeds the backed archive page"
    }
}
end_schema_driver:
!if * > run_stock_start { !error "aggregate schema seed exceeds its decode space" }
