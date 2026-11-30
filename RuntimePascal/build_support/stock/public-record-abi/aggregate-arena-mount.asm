; The cold Record-file load pins this packed stream's CRC before it
; reuses the spent bounded-signature backing in bank one.
!zone mount_record_arena_compiler
mount_record_arena_compiler:
    lda #$35
    sta $01                   ; the enclosing bank gate restores the port
    lda #$91
    jsr transfer_record_arena_stock
    jmp unpack_two_staged_blocks
!if * <> transfer_record_arena_stock { !error "Record packet transfer entry moved" }
    pha
    ldx #6
-   lda .transfer,x
    sta dma_c64,x
    dex
    bpl -
    pla
    jmp dma
.transfer:
    !word record_arena_stage_ram, record_arena_stock_reu
    !byte 1
    !word record_arena_packet_pages*$100
