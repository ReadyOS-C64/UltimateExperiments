!source "native-qualifier-layout.sym"
!source "native-qualifier-seal.asm"

* = asm_graph_qualify_gates
    ldx #0
-   lda qualified_tool_ram,x
    sta saved_native_prefix,x
    inx
    cpx #native_prefix_bytes
    bne -
    lda #$90
    jsr transfer_native_qualifier_window
    jsr read_native_qualifier
    bcc +
    jmp native_qualifier_failure
+
!ifdef aggregate_qualifier_materializer_ram {
    !source "src/aggregate-qualifier-unpack.asm"
} else {
    jsr unpack_staged_block
}
    ; Native Layout has parked the initializer. Macro input is idle
    ; now, so the late qualifier can keep the candidate in its first page.
    lda #>asm_macro_library_reu
    sta native_candidate_page

    lda qualified_import_gate
    pha
    lda qualified_import_wire
    pha
    lda qualified_import_wire+1
    pha
    lda qualified_declaration_open
    pha
    lda record_import_declaration_floor
    pha
    lda record_import_field_floor
    sta native_field_floor
    lda #0
    sta qualified_declaration_open
    lda asm_saved_schema_floor
    sta record_import_declaration_floor
    ldx #max_named_declarations*8-1
-   lda asm_saved_schema_owners,x
    sta qualified_record_owners,x
    dex
    bpl -

    ldx #native_root_bytes-1
-   lda lookup_qualified_signature_root,x
    sta saved_native_roots,x
    lda native_root_helpers,x
    sta lookup_qualified_signature_root,x
    dex
    bpl -
    jsr stage_signed_gates
    php
    pha
    bcs .restore
    lda record_import_declaration_floor
    sta asm_saved_schema_floor
    lda record_import_field_floor
    sta native_field_floor
    ldx #max_named_declarations*8-1
-   lda qualified_record_owners,x
    sta asm_saved_schema_owners,x
    dex
    bpl -
    lda #$80
    sta asm_record_defer
.restore:
    ldx #native_root_bytes-1
-   lda saved_native_roots,x
    sta lookup_qualified_signature_root,x
    dex
    bpl -
    pla
    tay
    pla
    tax
    lda native_field_floor
    sta record_import_field_floor
    pla
    sta record_import_declaration_floor
    pla
    sta qualified_declaration_open
    pla
    sta qualified_import_wire+1
    pla
    sta qualified_import_wire
    pla
    sta qualified_import_gate
    txa
    pha
    tya
    plp
    bcs native_qualifier_error_at_gate
    jsr restore_native_qualifier_window
    clc
    rts

native_qualifier_error_at_gate:
    pha
    ldx native_failed_gate
    lda asm_external_site_low,x
    sta asm_cursor
    sta source_error_offset
    sta error_at
    lda asm_external_site_high,x
    sta source_error_offset+1
    sta error_at+1
    eor #>source
    sta asm_cursor+1
    lda #1
    sta source_diagnostic
    jsr restore_native_qualifier_window
    pla
    ldx asm_cursor+1
    cpx #>asm_macro_text
    bcc +
    jmp asm_macro_error
+   jmp abort_emit

native_qualifier_failure:
    pha
    jsr restore_native_qualifier_window
    pla
    jmp abort_emit

!zone read_native_qualifier
read_native_qualifier:
!ifndef qualified_type_disk_only {
    ldx parser_helpers_bank
    inx
    bne .owned
    ; Parse marks this loan only after checking the heap directory. Run
    ; cannot allocate between Parse and Emit, but recheck the packet below.
    bit asm_graph_helpers_dirty
    bpl .disk
    lda #qualified_heap_page
    ldy #qualified_stock_pages
    jsr prepare_snapshot_pages
    lda #$91
    jsr transfer_native_type_stage
    jmp .checked
.owned:
    lda #$91
    jsr transfer_native_type_cache
.checked:
    jsr check_native_type
    bcc .done
}
.disk:
!ifdef stock_rptype_page {
    !if stock_rptype_pages <> (qualified_tool_end-qualified_stock_stage)/$100 {
        !error "Native qualifier cache and checkout use different extents"
    }
    lda #stock_rptype_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>qualified_stock_stage
    sta dma_c64+1
    lda #stock_rptype_pages
    sta dma_len+1
    lda #$91
    jsr dma
} else {
    lda #.filename_end-.filename
    ldx #<.filename
    ldy #>.filename
    jsr native_sign_open
    bcs .close
    lda #>qualified_stock_stage
    ldx #>qualified_tool_end
    jsr native_sign_read
.close:
    jsr native_sign_close
    bcs .io
}
!ifdef qualified_type_disk_only {
    jmp check_native_type
} else {
    jsr check_native_type
    bcs .done
    ldx parser_helpers_bank
    inx
    beq .done
    lda #$90
    jmp transfer_native_type_cache
.done:
    rts
}
!ifndef stock_rptype_page {
.io:
    lda #err_source_io
    rts
.filename: !text "RPTYPE,S"
.filename_end:
}

; Match Parse's packed cache in the owned compiler bank. The worker
; uses the late candidate page only after unpacking into CPU RAM.
!ifndef qualified_type_disk_only {
transfer_native_type_cache:
    pha
    lda #>qualified_cache_reu
    jsr source_reu_setup
    lda #qualified_stock_pages
    sta dma_len+1
    pla
transfer_native_type_stage:
    ldy #>qualified_stock_stage
    sty dma_c64+1
    jmp dma
}

!zone check_native_type
check_native_type:
    lda qualified_tool_end-2
    cmp #<native_type_seal
    bne .invalid
    lda qualified_tool_end-1
    cmp #>native_type_seal
    bne .invalid
    lda #0
    sta dma_c64
    lda #>qualified_stock_stage
    sta dma_c64+1
    ldx #>qualified_tool_end
    jsr checksum_through_page
    cmp #1
    bcs .invalid
    rts
.invalid:
    lda #err_reu
    sec
    rts

!zone transfer_native_qualifier_window
restore_native_qualifier_window:
    lda #$91
    jsr transfer_native_qualifier_window
    ldx #0
-   lda saved_native_prefix,x
    sta qualified_tool_ram,x
    inx
    cpx #native_prefix_bytes
    bne -
    rts

transfer_native_qualifier_window:
    sta .command+1
    ldx #0
.next:
    lda #.descriptors_lo
    ldy #.descriptors_hi
    jsr prepare_selected_descriptor
    lda host_reu_bank
    sta dma_reu+2
.command:
    lda #0
    jsr dma
    tya
    tax
    cpx #.end-.descriptors
    bcc .next
    rts
.descriptors:
    !word asm_abi_ram, asm_abi_backup_reu, asm_abi_backup_head_bytes
    !word asm_abi_ram+asm_abi_backup_head_bytes, asm_abi_backup_tail_reu, asm_abi_end-asm_abi_ram-asm_abi_backup_head_bytes
.end:
.descriptors_lo = <.descriptors
.descriptors_hi = >.descriptors
!if asm_abi_ram <> buffer_ram+$200 | asm_abi_end <> qualified_tool_end { !error "qualifier loans must cover the full tool" }
!if asm_abi_backup_reu+asm_abi_backup_head_bytes > asm_abi_backup_tail_reu { !error "qualifier backups overlap" }
!if asm_abi_backup_tail_reu+asm_abi_end-asm_abi_ram-asm_abi_backup_head_bytes > asm_macro_text_reu { !error "qualifier backup crosses frozen text" }
!if asm_macro_library_reu+$100 > asm_abi_backup_tail_reu { !error "qualifier candidate crosses its backup tail" }

!source "qualify-graph.asm"

; RPTYPE links these two helpers in the implicit Parse overlay. Put the
; matching bytes at their original addresses while the qualifier runs.
native_root_helpers:
    !binary "native-qualifier-roots.bin"
native_root_bytes = *-native_root_helpers
saved_native_roots: !fill native_root_bytes,0
; On success the publisher still needs the lowered imported-field bound.
native_field_floor: !byte 0
; Bankless Record stock owns $640a. Keep the unaligned first part of the
; loan in the worker instead of borrowing the adjacent app REU page.
native_prefix_bytes = asm_abi_ram-qualified_tool_ram
saved_native_prefix: !fill native_prefix_bytes,0
!fill native_sign_end-2-*,0
