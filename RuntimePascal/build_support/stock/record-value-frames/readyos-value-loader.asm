!ifdef decoded_record_stock {
; The nested loan has already preserved the existing Parse context.
* = record_value_loader_ram
!zone load_private_record_values
load_private_record_values:
    lda #>module_ram
    ldy #>array_initial_work
    jsr park_execution_range
    lda #stock_rpvalh_page
    ldx #2
    jsr open_cached_stock
    lda #>record_value_packet_ram
    ldx #>(record_value_packet_ram+$200)
    jsr read_record_pages_at
    bcs .error
    eor #$40
    bne .error
    sta dma_c64
    sta record_qualifier_loaded
!ifdef record_run_requested { sta record_run_requested }
    lda record_value_packet_ram+$1fe
    cmp #record_value_parse_prelude_low
    bne .error
    lda record_value_packet_ram+$1ff
    cmp #record_value_parse_prelude_high
    bne .error
    lda #>record_value_packet_ram
    sta dma_c64+1
    jsr check_record_packet
    bcs .error
    jsr record_value_packet_ram
    bcs .error
    rts
.error:
    jmp record_value_parse_failed
record_value_loader_middle:
!if * > record_value_loader_tail_ram { !error "Decoded Record loader crosses its tail" }

!pseudopc record_value_loader_tail_ram {
    pla
    pla
    jsr restore_nested_record_tool
    jmp record_compile_source_error
}
} else {
; Execute only after the nested Record packet and its driver were checked.
; The checked input reuses the retired nested packet's call-key lanes.
* = record_value_loader_ram
!zone load_private_record_values
load_private_record_values:
    lda #>module_ram
    ldy #>array_initial_work
    jsr park_execution_range
!ifdef stock_cache_enabled {
    lda #stock_rpvalh_page
    ldx #stock_rpvalh_pages
    jsr open_cached_stock
} else {
    lda #.name_end-.name
    ldx #<.name
    ldy #>.name
    jsr open_record_stock
}
    bcs .close
    lda #>record_value_packet_ram
!ifdef native_record_result_fields {
    ldx #>record_value_parse_prelude_end
} else {
    ldx #>record_value_packet_end
}
    jsr read_record_pages_at
    bcs .close
    tya
!ifndef native_record_result_fields {
    eor #$40
}
    bne .bad
    sta dma_c64
    sta record_qualifier_loaded
!ifdef native_record_result_fields {
    lda record_value_parse_prelude_end-2
    cmp #record_value_parse_prelude_low
    bne .bad
    lda record_value_parse_prelude_end-1
    cmp #record_value_parse_prelude_high
} else {
    lda record_value_packet_end-2
    cmp #record_value_stock_low
    bne .bad
    lda record_value_packet_end-1
    cmp #record_value_stock_high
}
    bne .bad
    lda #>record_value_packet_ram
    sta dma_c64+1
!ifndef native_record_result_fields {
    ldx #>record_value_packet_end
}
    jsr check_record_packet
!ifdef native_record_result_fields {
    bcc .install
}
.close:
    jsr close_record_stock
    bcs .fail
    jmp .install
.bad:
    sec
    bcs .close
record_value_loader_middle:
!if * > record_value_loader_tail_ram { !error "Record value loader crosses its tail" }

!macro return_record_parse_error {
    ; The loader is called once from .parse in compile_record_phases.
    pla
    pla
    jsr restore_nested_record_tool
    jmp record_compile_source_error
}

; Use the checked frame packet's padding for this short continuation.
!pseudopc record_value_loader_tail_ram {
!ifdef native_record_result_fields {
.fail:
!if * <> record_value_parse_failed { !error "Record value failure entry moved" }
    +return_record_parse_error
.install:
!ifdef native_string_signature_rows {
    lda #8
} else { !ifdef readyos_string_header_stock {
    lda #5
} else {
    lda #4
} }
    jsr unpack_staged
!ifdef native_string_signature_rows {
    jsr mount_bounded_signatures
}
    jmp read_readyos_record_values
} else {
.install:
!ifdef native_pascal_record_results {
    lda #4
    jmp unpack_staged
} else {
    jmp unpack_two_staged_blocks
}
.fail:
    +return_record_parse_error
}
.name: !text "RPVALH,S"
.name_end:
    !if * > record_value_dispatch_ram { !error "Record value loader crosses its shell loan" }
}
}
