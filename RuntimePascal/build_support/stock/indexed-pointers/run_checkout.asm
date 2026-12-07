; The packet occupies idle string workspace until the root starts.
!ifndef indexed_string_stock { indexed_string_stock = 0 }
!if indexed_string_stock {
    indexed_stock_ram = meta-$300
    indexed_stock_end = meta-$100
!ifdef native_fixed_array_admission {
    indexed_disk_end = meta+$200
} else {
    indexed_disk_end = meta+$100
}
    !if hosted {
        indexed_stock_reu = indexed_string_stock_reu
    } else {
        indexed_stock_reu = asm_macro_text_reu+asm_macro_text_bytes-(indexed_disk_end-indexed_stock_ram)
    }
} else {
    indexed_stock_ram = meta-$200
    indexed_stock_end = meta
    indexed_disk_end = meta
}
!ifndef indexed_dynamic_checkout { indexed_dynamic_checkout = 0 }
!if indexed_string_stock = 0 {
!if indexed_boot_mount {
    indexed_stock_reu = indexed_boot_stock_reu
} else {
    !ifdef indexed_owned_checkout {
        indexed_stock_reu = indexed_owned_stock_reu
    } else {
        indexed_stock_reu = asm_macro_text_reu
    }
}
}
!if (<indexed_stock_ram) | (<indexed_stock_end) | (<indexed_stock_reu) { !error "indexed packet must use whole pages" }
!if indexed_stock_ram < string_concat_buffer | indexed_disk_end > string_character_buffer { !error "indexed packet exceeds idle Run scratch" }
!if indexed_boot_mount = 0 {
    !if indexed_stock_end-indexed_stock_ram > asm_macro_text_bytes { !error "indexed packet exceeds macro backing" }
}

; A Run request reaches here after restoring its entire DLL closure.
; Macro expansion and nested typed Link have finished with their stock.
!zone activate_indexed_provider
activate_indexed_provider:
!if indexed_string_stock {
!if hosted = 0 {
    lda required_heap_providers
    and #provider_array_indexed
    beq .ordinary
    bit active_heap_providers
    bne .ready
}
} else {
    lda active_heap_providers
    eor #provider_array_indexed
    and required_heap_providers
    and #provider_array_indexed
    beq .ready
}
    lda #$91
!if indexed_string_stock {
    ldy #>(indexed_stock_end-indexed_stock_ram)
}
    jsr transfer_indexed_stock
    jsr check_indexed_stock
!if indexed_string_stock {
    bcs .refill
    jsr .install_bundle
.ready:
    clc
    jsr string_value_checkout_ram
    bcc .done
.refill:
    jsr read_indexed_stock
    bcs .damaged
    jsr .install_bundle
    sec
    jsr string_value_checkout_ram
    bcs .damaged
    ; The descriptor setup and DMA preserve C and the Run lease in V.
    lda #$90
    ldy #>(indexed_disk_end-indexed_stock_ram)
!ifdef native_fixed_array_admission {
    jsr transfer_indexed_stock
} else {
    jmp transfer_indexed_stock
}
.done:
!ifdef native_fixed_array_admission {
    bvc +
    ; The gateway can be replaced once its final return address is gone.
    jmp fixed_array_bundle_checkout_ram
+
}
    rts
.install_bundle:
    jsr unpack_staged_block
    lda active_heap_providers
    ora #provider_array_indexed
    sta active_heap_providers
    rts
!if hosted = 0 {
.ordinary:
    clv
    clc
    rts
}
} else {
!if indexed_boot_mount {
    bcs .damaged
} else {
    bcc .install
    jsr read_indexed_stock
    bcs .damaged
    lda #$90
    jsr transfer_indexed_stock
.install:
}
    lda #0
    sta dma_c64
    lda #>indexed_stock_ram
    sta dma_c64+1
    jsr unpack_staged_block
    lda active_heap_providers
    ora #provider_array_indexed
    sta active_heap_providers
.ready:
    clc
    rts
}
.damaged:
    lda #err_reu
    jmp fail

transfer_indexed_stock:
    pha
!ifdef native_fixed_array_admission {
    lda #>indexed_stock_reu
!if hosted {
    jsr prepare_snapshot_pages
} else {
    jsr source_reu_setup
    inc dma_reu+2
    sty dma_len+1
}
    lda #>indexed_stock_ram
    sta dma_c64+1
} else {
!if indexed_string_stock & (hosted = 0) {
    lda #>indexed_stock_reu
    jsr source_reu_setup
    inc dma_reu+2                ; the standalone Run bundle is in bank one
    sty dma_len+1
    lda #>indexed_stock_ram
    sta dma_c64+1
} else {
!if indexed_string_stock {
    ; Read the indexed block alone. A cold disk fill stores the bundle.
    sty dma_len+1
}
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    lda #>indexed_stock_ram
    sta dma_c64+1
!if indexed_dynamic_checkout & (indexed_string_stock = 0) {
    lda indexed_worker_page
} else {
    lda #>indexed_stock_reu
}
    sta dma_reu+1
!if hosted {
!if indexed_string_stock {
    lda host_reu_bank
} else if indexed_dynamic_checkout {
    lda indexed_gateway_bank
} else {
!ifdef indexed_owned_checkout {
    lda parser_helpers_bank
} else {
    lda host_reu_bank
}
}
} else {
    lda #1
}
    sta dma_reu+2
!if indexed_string_stock = 0 {
    lda #>(indexed_disk_end-indexed_stock_ram)
    sta dma_len+1
}
}
}
    pla
    jmp dma

!zone check_indexed_stock
!if indexed_string_stock & (hosted = 0) {
read_indexed_stock:
!if indexed_boot_mount {
    jsr indexed_bundle_reader
} else {
    jsr read_indexed_run_file
}
    bcs .return
}
check_indexed_stock:
    lda indexed_stock_end-2
    cmp #<indexed_stock_seal
    bne .bad
    lda indexed_stock_end-1
    cmp #>indexed_stock_seal
    bne .bad
!ifdef stock_cache_enabled {
    indexed_checksum_address_ready = indexed_string_stock & (hosted = 0)
} else {
    indexed_checksum_address_ready = 0
}
; Both standalone REU read routes leave the packet address in the DMA shadow.
!if indexed_checksum_address_ready = 0 {
    !if hosted & indexed_string_stock {
        !ifndef native_fixed_array_admission {
            lda #0
            sta dma_c64
        }
    } else {
        lda #0
        sta dma_c64
    }
    lda #>indexed_stock_ram
    sta dma_c64+1
}
    ldx #>indexed_stock_end
    jsr checksum_through_page
    bne .bad
    clc
.return:
    rts
.bad:
    sec
    rts

!if indexed_string_stock & hosted {
read_indexed_stock = read_indexed_run_file
} else if (indexed_boot_mount = 0) & (indexed_string_stock = 0) {
!zone read_indexed_stock
read_indexed_stock:
    jsr read_indexed_run_file
    bcc check_indexed_stock
    rts
}
