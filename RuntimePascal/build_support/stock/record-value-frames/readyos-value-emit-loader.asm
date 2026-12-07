; The Parse packet installs this reader in the inactive provider lane.
; After Parse the checked Emit packet replaces the reader itself.
* = record_value_emit_ram
!zone install_record_snapshot
install_record_snapshot:
    jsr restore_nested_record_tool
    lda last_error
    ora assembly_source
    bne .done
!ifdef stock_cache_enabled {
    lda #stock_rpvaleh_page
    ldx #stock_rpvaleh_pages
    jsr open_cached_stock
} else {
    lda #.end-.name
    ldx #<.name
    ldy #>.name
    jsr open_record_stock
}
    bcs .close
    lda #>record_value_emit_stage
!ifdef native_pascal_record_results {
    ldx #>record_value_emit_prelude_end
} else {
    ldx #>record_value_emit_end
}
    jsr read_record_pages_at
    bcs .close
    tya
!ifdef native_pascal_record_results {
    bne .damaged
    sta dma_c64
    lda record_value_emit_prelude_end-2
    cmp #record_value_emit_prelude_low
    bne .damaged
    lda record_value_emit_prelude_end-1
    cmp #record_value_emit_prelude_high
    bne .damaged
} else {
    cmp #$40
    bne .damaged
    lda record_value_emit_end-2
    cmp #record_value_emit_low
    bne .damaged
    lda record_value_emit_end-1
    cmp #record_value_emit_high
    bne .damaged
    lda #0
    sta dma_c64
}
    lda #>record_value_emit_stage
    sta dma_c64+1
!ifndef native_pascal_record_results {
    ldx #>record_value_emit_end
}
    jsr check_record_packet
!ifdef native_pascal_record_results {
    bcs .close
!ifdef native_string_signature_rows {
    lda #4
} else {
    lda #3
}
    jsr unpack_staged
    jmp read_readyos_assignment_emit
} else {
.close:
    jsr close_record_stock
    bcs .error
    jmp unpack_two_staged_blocks
}
.damaged:
    sec
!ifdef native_pascal_record_results {
.close:
    jsr close_record_stock
    ; The prelude only closes when reading or validation failed.
} else {
    bcs .close
}
.error:
    ; Drop the call plus the parked Parse status and accumulator.
    pla
    pla
    pla
    pla
    jmp record_compile_source_error
.done:
    rts
.name: !text "RPVALEH,S"
.end:
