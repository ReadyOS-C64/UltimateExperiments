; Both checked files put this reader in the first page of the publisher
; loan. The publisher's packed input and native recovery data land elsewhere.
!source "record-stock.sym"
!source "schema-stock-seals.asm"

!ifndef native_recovery_reu { native_recovery_reu = qualified_native_reu }
!ifndef native_recovery_bytes { native_recovery_bytes = qualified_native_bytes }

* = schema_publisher_ram
    lda schema_stock_kind
    cmp #'N'
    beq recover_native_seed

!zone load_schema_publisher
load_schema_publisher:
!ifdef native_fixed_array_signatures {
    load_publisher_main = bounded_publisher_main_stage
    load_publisher_main_end = load_publisher_main+bounded_publisher_main_pages*$100
    load_publisher_bank_end = bounded_publisher_bank_stage+bounded_publisher_bank_pages*$100
    lda #>bounded_publisher_bank_stage
    ldx #>load_publisher_bank_end
    jsr read_record_pages_at
    bcs .done
    cpy #0                      ; the main packet must still follow
    bne .invalid
    lda load_publisher_bank_end-2
    cmp #publisher_bank_sum
    bne .invalid
    lda load_publisher_bank_end-1
    cmp #publisher_bank_rolling
    bne .invalid
    ldy #>bounded_publisher_bank_stage
    jsr check_schema_stock
    bcs .done
    jsr .decoder                ; decoding the bank leaves this reader live
} else {
    load_publisher_main = schema_publisher_input_ram
    load_publisher_main_end = load_publisher_main+schema_publisher_stock_pages*$100
}
    lda #>load_publisher_main
    ldx #>load_publisher_main_end
    jsr read_record_pages_at
    bcs .done
    cpy #$40
    bne .invalid
    lda load_publisher_main_end-2
    cmp #publisher_stock_sum
    bne .invalid
    lda load_publisher_main_end-1
    cmp #publisher_stock_rolling
    bne .invalid
    ldy #>load_publisher_main
    jsr check_schema_stock
    bcs .done
!ifdef bounded_publisher_ram {
    ; An eight-page packet is checked in full before its trailing padding
    ; is borrowed for the decoder. The packer keeps the stream below it.
    ldx #.end-.decoder-1
-   lda .decoder,x
    sta bounded_publisher_decoder,x
    dex
    bpl -
    jmp bounded_publisher_decoder
.decoder:
!pseudopc bounded_publisher_decoder {
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
!ifdef native_fixed_array_signatures {
    jsr unpack_staged_block
} else {
    jsr unpack_two_staged_blocks
}
    pla
    sta $01
    plp
    rts
}
.end:
} else {
    jmp unpack_staged_block
}
.invalid:
    sec
.done:
    rts

!zone recover_native_seed
recover_native_seed:
    lda #$ff
    sta active_overlay
    lda #>qualified_native_stage
    ldx #>qualified_native_end
    jsr read_record_pages_at
    bcs .done
    cpy #$40
    bne .invalid
    lda qualified_native_end-2
    cmp #native_stock_sum
    bne .invalid
    lda qualified_native_end-1
    cmp #native_stock_rolling
    bne .invalid
    ldy #>qualified_native_stage
    jsr check_schema_stock
    bcs .done

    ; Save the qualified rows before returning immutable native seeds.
!ifdef call_key_spill_dirty {
    lda qualifier_native_dirty
    and #$ff-call_key_spill_dirty
    beq .seed
}
    jsr .read_owners
.seed:
    lda #>native_recovery_reu
    ldy #>native_recovery_bytes
    jsr prepare_snapshot_pages
    lda #>qualified_native_stage
    sta dma_c64+1
    lda #$90
    jsr dma
    lda #0
    sta qualifier_native_dirty
    clc
.done:
    rts
.invalid:
    sec
    rts
.read_owners:
    lda #$91
    pha
    lda #<.owners
    ldy #>.owners
    ldx #0
    jmp transfer_selected_descriptor
.owners: !word asm_saved_schema_owners,qualified_native_owner_reu,max_named_declarations*8

; The exact read leaves X at its exclusive end page.
check_schema_stock:
    sty dma_c64+1
    lda #0
    sta dma_c64
    jmp check_record_packet

!if schema_publisher_ram+$100 > load_publisher_main { !error "stock reader overlaps packed publisher input" }
!fill schema_publisher_ram+$fe-*,0
