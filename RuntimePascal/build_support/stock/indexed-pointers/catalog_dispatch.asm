; Marked objects use a separately checked validator. Keep the original
; Link packet and transfer path for every other object.
catalog_link_end = link_validator_end+$100
catalog_file_stage = catalog_link_end-$600
!ifdef ordinal_link_gate {
catalog_packed_ram = catalog_link_end-$568
} else {
catalog_packed_ram = catalog_link_end-$558
}
catalog_cache_reu = asm_macro_text_reu+$500
catalog_stock_bytes = catalog_link_end-catalog_file_stage
!if catalog_cache_reu < typed_abi_backup_reu+typed_abi_end-typed_abi_ram { !error "catalog cache overlaps the nested typed Link backup" }
!if catalog_cache_reu+catalog_stock_bytes > asm_macro_text_reu+asm_macro_text_bytes { !error "catalog cache leaves the idle macro text" }
!if hosted {
    catalog_cache_head_pages = 4
    catalog_cache_tail_pages = (>catalog_stock_bytes)-catalog_cache_head_pages
    catalog_heap_first = heap_pages-catalog_cache_tail_pages
    !if catalog_cache_reu+catalog_cache_head_pages*$100 > host_parse_reu { !error "catalog cache overlaps checked Parse snapshot" }
    !if catalog_heap_first < 1 { !error "catalog cache tail exceeds heap loan" }
}

; ReadyOS binds the owner in its resident linker. Reuse the unused
; entries' packed bytes when the parser has a warm-cache transfer.
!ifndef indexed_parse_warm_cache {
!ifdef object_string_value {
; Binding sees only checked versions. Managed arrays borrow the string pool.
catalog_bind_owner:
    lda #0
    ldy magic+2
    cpy #object_string_value
    bcc +
!ifdef record_aggregate_run_loan {
    tya
    sbc #object_string_value
    lsr
    tax
    lda managed_run_demands,x
} else {
    lda #provider_string_value|provider_array_indexed
!ifdef native_fixed_array_admission {
    cpy #object_fixed_array_value
    bcc +
    ora #provider_array_value
}
}
+   cpy #object_image_relocation
    bcc +
    bit m_entry_pages
    bpl +
    ora #$08                    ; checked pointer catalog
+   sta pending_heap_providers
    lda #0
    rts
!ifdef record_aggregate_run_loan {
managed_run_demands:
    !byte provider_string_value|provider_array_indexed
    !byte provider_string_value|provider_array_indexed|provider_array_value
    !byte provider_record_aggregate_demand
    !ifdef ordinal_link_gate { !byte provider_record_aggregate_demand }
    !if hosted = 0 { catalog_stock_name_page = 1 }
}
} else {
catalog_marked:
    bit m_entry_pages
    bpl +
    lda magic+2
    cmp #object_image_relocation
    rts
+   clc
    rts

; Called during binding, after the candidate has passed validation. The
; disk dependency walker validates each parent before it can bind.
catalog_bind_owner:
    jsr catalog_marked
    lda #0
    bcc +
    lda #$08
+   sta pending_heap_providers
    lda #0                       ; the ordinary binding clears the next byte
    rts
}
}

; The assembler initializer packet has already been serialized into
; the candidate. The seventh Link page can use its scratch backing.
catalog_transfer_tail:
    ldx #1
    stx dma_len+1
    ldx #>link_validator_end
!ifdef indexed_bankless_gateway_reu {
    ; The macro input is dead before Link starts. Keep the initializer
    ; page available for the bankless checked Run gateway.
    ldy #>asm_macro_library_reu
} else {
    ldy #>asm_initializer_reu
}
    jmp catalog_transfer_pages

!zone catalog_transfer_cache
catalog_transfer_cache:
!if hosted {
!ifdef readyos_retained_link_cache {
    ldx parser_helpers_bank
    inx
    bne catalog_transfer_owned_cache
}
    ; The last two pages share the heap only while it has no owners here.
    pha
    bit asm_graph_helpers_dirty
    bmi .busy
    ldx #heap_pages-1
.free:
    lda heap_page_end,x
    bne .busy
    dex
    cpx #catalog_heap_first-1
    bne .free
    ldx #catalog_cache_head_pages
    stx dma_len+1
    ldx #>catalog_file_stage
    ldy #>catalog_cache_reu
    pla
    pha
    jsr catalog_transfer_pages
    ldx #catalog_cache_tail_pages
    stx dma_len+1
    ldx #(>catalog_file_stage)+catalog_cache_head_pages
    lda host_reu_page
    clc
    adc #heap_data_page+catalog_heap_first
    tay
    pla
    jsr catalog_transfer_pages
    clc
    rts
.busy:
    pla
    sec
    rts
} else {
    ldx #>catalog_stock_bytes
    stx dma_len+1
    ldx #>catalog_file_stage
    ldy #>catalog_cache_reu
!ifdef native_fixed_array_admission {
    clc
    jmp catalog_transfer_pages
} else {
    jsr catalog_transfer_pages
    clc
    rts
}
}

!ifdef readyos_retained_link_cache {
catalog_transfer_owned_cache:
    pha
    ldx #catalog_owned_head_pages
    stx dma_len+1
    ldx #>catalog_file_stage
    ldy #>catalog_owned_head_reu
    jsr catalog_transfer_owned_pages
    ldx #catalog_owned_tail_pages
    stx dma_len+1
    ldx #(>catalog_file_stage)+catalog_owned_head_pages
    ldy #>catalog_owned_tail_reu
    pla
    jsr catalog_transfer_owned_pages
    clc
    rts

!if catalog_owned_head_reu+catalog_owned_head_pages*$100 > comparison_parse_reu {
    !error "owned Link cache crosses the comparison parser"
}
!if catalog_owned_tail_reu+catalog_owned_tail_pages*$100 > record_frame_arg_cache_reu {
    !error "owned Link cache crosses the Record argument stock"
}
!if catalog_owned_head_pages+catalog_owned_tail_pages <> >catalog_stock_bytes {
    !error "owned Link cache does not cover the complete checked packet"
}
}

catalog_transfer_pages:
    pha
!ifdef readyos_retained_link_cache {
    lda host_reu_bank
    jmp catalog_transfer_in_bank

catalog_transfer_owned_pages:
    pha
    lda parser_helpers_bank
catalog_transfer_in_bank:
    sta dma_reu+2
}
    stx dma_c64+1
    sty dma_reu+1
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
!ifndef readyos_retained_link_cache {
!if hosted {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
}
    pla
    jmp dma

; A Build or launcher snapshot can overwrite the idle macro text. Check
; the entire cached image every time and repeat the disk read on a miss.
!zone catalog_fetch_stock
catalog_fetch_stock:
    lda #$91
    jsr catalog_transfer_cache
!if hosted {
    bcs .disk
} else {
    !ifndef native_fixed_array_admission { bcs .disk }
}
    jsr check_catalog_stock
    bcc .ready
.disk:
    jsr read_catalog_stock
    bcs .ready
    lda #$90
!if hosted {
    jsr catalog_transfer_cache
    clc
} else {
!ifdef native_fixed_array_admission {
    jmp catalog_transfer_cache
} else {
    jsr catalog_transfer_cache
    clc
}
}
.ready:
    rts

!zone read_catalog_stock
read_catalog_stock:
    jsr read_catalog_file
    bcc check_catalog_stock
    rts

!zone check_catalog_stock
check_catalog_stock:
    lda catalog_link_end-2
    cmp #catalog_packet_sum
    bne .bad
    lda catalog_link_end-1
    cmp #catalog_packet_rolling
    bne .bad
    lda #0
    sta dma_c64
    lda #>catalog_file_stage
    sta dma_c64+1
    ldx #>catalog_link_end
    jsr checksum_through_page
    bne .bad
    clc
    rts
.bad:
    sec
    rts

!ifdef readyos_retained_link_cache {
    catalog_stock_only = 1
}
!source "phase_stock_file.asm"
