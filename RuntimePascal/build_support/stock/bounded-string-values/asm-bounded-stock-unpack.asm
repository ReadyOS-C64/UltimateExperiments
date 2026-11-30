; The graph loader verified the low packet and left its file open.
; KERNAL reads bytes into the RAM below its ROM. The Macro overlay
; remains resident while this second packet is read.
* = asm_owned_ram+$100
!zone asm_bounded_checkout
    lda #<asm_bounded_stock_stage
    sta .write+1
    lda #>asm_bounded_stock_stage
    sta .write+2
.read:
    jsr $ffcf
.write:
    sta asm_bounded_stock_stage
    jsr $ffb7
    tay
    inc .write+1
    bne .status
    inc .write+2
    lda .write+2
    cmp #>asm_bounded_stock_end
    beq .extent
.status:
    tya
    beq .read
    bne .io
.extent:
    cpy #$40
    bne .io
    jsr .close
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    lda asm_bounded_stock_end-2
    cmp #<asm_bounded_stock_seal
    bne .damaged
    lda asm_bounded_stock_end-1
    cmp #>asm_bounded_stock_seal
    bne .damaged
    lda #<asm_bounded_stock_stage
    sta dma_c64
    lda #>asm_bounded_stock_stage
    sta dma_c64+1
    ldx #>asm_bounded_stock_end
    jsr checksum_through_page
    bne .damaged
    jsr unpack_staged_block
    pla
    sta $01
    plp
    pla
    sta record_import_field_floor
    jmp asm_graph_return_tail
.damaged:
    pla
    sta $01
    plp
    lda #err_reu
    bne .fail
.io:
    jsr .close
    lda #err_source_io
.fail:
    tax
    pla
    sta record_import_field_floor
    txa
    jmp asm_graph_abort
.close:
    jsr $ffcc
    lda #lf_source
    jmp $ffc3

!if * > asm_value_packet_end-2 { !error "Assembly worker installer exceeds its checked page" }
