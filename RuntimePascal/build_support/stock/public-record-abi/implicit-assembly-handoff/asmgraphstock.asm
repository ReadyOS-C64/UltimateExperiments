; The parked Layout pair is idle during the graph. Macro library text
; has already been expanded and its REU pages can back the pair.
asm_graph_ram = asm_layout_ram
!source "src/asmgraphseal.asm"
!ifdef asm_graph_qualify {
    asm_graph_end = asm_layout_end
    asm_graph_call_target = asm_graph_ram+$06
    asm_graph_find_routine = asm_graph_ram+$12a
    macro_graph_scan_addresses = asm_graph_ram+$181
    macro_graph_word_directive = asm_graph_ram+$1d8
    macro_graph_keep = asm_graph_ram+$218
    asm_graph_note_source = asm_graph_ram+$23f
    macro_graph_close = asm_graph_ram+$252
    asm_graph_qualify_gates = asm_graph_ram+$289
} else {
    !ifdef asm_graph_qualify_readyos {
        asm_graph_end = asm_layout_end
        asm_graph_stage_qualifier = asm_graph_ram+$2c8
        native_sign_bootstrap = load_stage+$64
        native_sign_open = load_stage+$b2
        native_sign_close = load_stage+$ca
        native_sign_read = load_stage+$d5
        asm_graph_qualify_gates = asm_macro_ram
        native_sign_end = asm_graph_qualify_gates+$400
        !if native_sign_end > emitter_imports { !error "qualifier crosses the discarded Macro image" }
    } else {
        asm_graph_end = asm_layout_workspace
    }
    asm_graph_call_target = asm_graph_ram+$10
    asm_graph_find_routine = asm_graph_ram+$136
    macro_graph_scan_addresses = asm_graph_ram+$190
    macro_graph_word_directive = asm_graph_ram+$1f0
    macro_graph_keep = asm_graph_ram+$230
    asm_graph_note_source = asm_graph_ram+$270
    macro_graph_close = asm_graph_ram+$290
}
asm_graph_reset_external = asm_graph_ram
macro_graph_call_name = asm_graph_end-18
macro_graph_prepared_name = macro_graph_call_name+4
macro_graph_keep_name = macro_graph_prepared_name+4
asm_external_gate_count = load_stage
asm_external_gates = asm_external_gate_count+1
asm_external_gate_limit = max_modules*max_exports
asm_external_site_low = asm_external_gates+asm_external_gate_limit
asm_external_site_high = asm_external_site_low+asm_external_gate_limit
!ifdef asm_signed_aliases {
    asm_signed_active = asm_implicit_floor+1
    asm_staged_gate = asm_signed_active+1
    asm_discarded_marker = $fc
    ; Older profiles retain both dispatch workers in the graph packet.
    asm_graph_field_seed = asm_graph_end+$f8
    !ifdef asm_value_worker_ram {
        asm_graph_packet_end = asm_graph_end+$100
        asm_signed_worker_ram = asm_owned_ram-$100
        !ifdef public_record_result_abi {
            asm_value_catalog_fixup = asm_owned_ram-$19
        } else {
            asm_value_catalog_fixup = asm_owned_ram-$20
        }
        !if asm_value_storage_ram < source_extension | asm_value_storage_ram+$300 <> asm_owned_ram-$400 { !error "stored values must use parked Parse pages before the field worker" }
    } else {
        asm_graph_packet_end = asm_graph_end+$200
        asm_signed_worker_ram = asm_owned_ram-$200
    }
    asm_signed_lookup = asm_signed_worker_ram
    asm_signed_argument_descriptor = asm_signed_worker_ram+3
    asm_field_worker_ram = asm_owned_ram-$400
    abi_dereference_kind = asm_field_worker_ram
    asm_borrowed_field_handle = asm_field_worker_ram+3
    asm_address_field = asm_field_worker_ram+6
    asm_address_borrowed_field = asm_field_worker_ram+9
    asm_value_projection = asm_field_worker_ram+12
    asm_graph_return_tail = macro_graph_call_name-$10
    ; Used only in call operand kinds. The capture still emits an ordinary
    ; one-word nominal handle, with no new runtime representation.
    abi_nominal_child = $e0
    !if abi_nominal_owned+max_vars > abi_nominal_child { !error "child kinds overlap whole owned records" }
    abi_projected_field = $10
    asm_projected_offset = asm_staged_gate+1
    !if asm_signed_worker_ram < source_extension | asm_signed_worker_ram+$100 > parse_helpers_end { !error "signed lookup must use parked Parse helpers" }
    !if asm_field_worker_ram < source_extension | asm_field_worker_ram+$100 > parse_helpers_end { !error "field worker must use parked Parse helpers" }
    !if abi_projected_field < abi_array_element+2*max_args | abi_projected_field+2*max_args > $80 { !error "projected field flag overlaps a reference slot" }
    ; Validation suppresses relocation writes. Shared state instructions
    ; can use the relocation lane before sizing reaches a signed call.
    !ifdef asm_value_worker_ram {
        asm_signed_roots_low = asm_stored_field_dereference-$60
        !if asm_signed_roots_low < source_extension | asm_signed_roots_low+3*asm_external_gate_limit > asm_stored_field_dereference { !error "signed roots exceed their parked Parse workspace" }
    } else {
        asm_signed_roots_low = asm_pending_relocations
        !if asm_signed_roots_low+3*asm_external_gate_limit > variable_source_lo { !error "signed gate table overlaps variable source rows" }
    }
    asm_signed_roots_high = asm_signed_roots_low+asm_external_gate_limit
    asm_signed_valid = asm_signed_roots_high+asm_external_gate_limit
    !if asm_projected_offset >= asm_source_page { !error "signed reference state crosses the source cache" }
    !if asm_discarded_marker < typed_body_marker+4*(max_bodies+max_imports) { !error "discarded marker overlaps live typed rows" }
} else {
    asm_graph_packet_end = asm_graph_end
}
asm_graph_pages = >(asm_graph_end-asm_graph_ram)
asm_graph_packet_pages = >(asm_graph_packet_end-asm_graph_ram)
!ifdef asm_graph_qualify_readyos {
    !if asm_external_site_high+asm_external_gate_limit > native_sign_bootstrap { !error "qualifier bootstrap overlaps the graph gates" }
}
!if (<asm_graph_ram) | (<asm_graph_end) { !error "graph packet must use whole pages" }
!if asm_graph_packet_end-asm_graph_ram > asm_macro_library_pages*asm_macro_library_count*$100 { !error "graph backup exceeds the idle library pages" }
!if asm_external_site_high+asm_external_gate_limit > macro_arguments { !error "graph gates and source offsets exceed the retired catalog" }

!ifdef asm_graph_warm_cache {
    !if hosted {
        asm_graph_cache_reu = $d600
        asm_graph_cache_end = buffer_backing_reu
        asm_graph_heap_first = heap_pages-asm_graph_packet_pages
        !if asm_graph_heap_first < 1 { !error "graph cache exceeds free heap check" }
    } else {
        ; Standalone bank one below its first seeded compiler tool.
        asm_graph_cache_bank = 1
!ifdef native_fixed_array_signatures {
        asm_graph_cache_reu = $4100
        asm_graph_cache_end = schema_tail_reu
} else {
        asm_graph_cache_reu = $4000
        asm_graph_cache_end = boolean_tool_reu
}
    }
    !macro check_asm_graph_cache {
        !if <asm_graph_cache_reu { !error "graph cache must be page aligned" }
        !if asm_graph_cache_reu+(asm_graph_packet_end-asm_graph_ram) > asm_graph_cache_end { !error "graph cache exceeds compiler-bank space" }
        !if hosted {
            !if asm_graph_cache_reu < comparison_keys_reu+comparison_keys_bytes { !error "graph cache overlaps owned comparison keys" }
        }
    }
}

!zone asm_graph_checkout
asm_graph_checkout:
    lda #$90
    ldx #asm_graph_packet_pages
    jsr transfer_asm_graph
    inc asm_graph_loaded
!ifdef asm_graph_warm_cache {
    lda #$91
    jsr transfer_asm_graph_cache
    bcs .cold
    jsr check_asm_graph
    beq .ready
.cold:
}
asm_graph_disk_read = *
!ifdef stock_cache_enabled {
!if hosted {
    !if stock_rpscnr_pages <> asm_graph_packet_pages { !error "Assembly graph cache has the wrong extent" }
    lda #stock_rpscnr_page
} else {
    !if stock_rpscan_pages <> asm_graph_packet_pages { !error "Assembly graph cache has the wrong extent" }
    lda #stock_rpscan_page
}
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>asm_graph_ram
    sta dma_c64+1
    lda #asm_graph_packet_pages
    sta dma_len+1
    lda #$91
    jsr dma
} else {
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
    jsr $ffbd
    jsr host_source_drive
    lda #lf_source
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcs .io
    ldx #lf_source
    jsr $ffc6
    bcs .io
    lda #>asm_graph_ram
    sta .store+2
    lda #0
    sta .store+1
.read:
    jsr $ffcf
.store:
    sta asm_graph_ram
    jsr $ffb7
    tay
    inc .store+1
    bne .status
    inc .store+2
    lda .store+2
    cmp #>asm_graph_packet_end
    beq .end
.status:
    tya
    beq .read
    bne .io
.end:
    cpy #$40
    bne .io
    jsr .close
}
    jsr check_asm_graph
    bne .damaged
!ifdef asm_graph_warm_cache {
    lda #$90
    jsr transfer_asm_graph_cache
.ready:
}
!ifdef asm_signed_aliases {
    jmp asm_graph_end
} else {
    rts
}
!ifndef stock_cache_enabled {
.io:
    jsr .close
    lda #err_source_io
    bne .fail
}
.damaged:
    lda #err_reu
.fail:
asm_graph_abort = *
    pha
    dec asm_graph_loaded
    lda #$91
    ldx #asm_graph_packet_pages
    jsr transfer_asm_graph
    jmp macro_abort_after_control
!if hosted { asm_graph_host_stock = 1 }
!ifndef stock_cache_enabled {
.close:
    jsr $ffcc
    lda #lf_source
    jmp $ffc3
.name:
!if hosted {
    !text "RPSCNR,S"
} else {
    !text "RPSCAN,S"
}
.end_name:
}

!zone check_asm_graph
check_asm_graph:
    lda asm_graph_packet_end-2
    cmp #<asm_graph_seal
    bne .done
    lda asm_graph_packet_end-1
    cmp #>asm_graph_seal
    bne .done
    lda #0
    sta dma_c64
    lda #>asm_graph_ram
    sta dma_c64+1
    ldx #>asm_graph_packet_end
    jmp checksum_through_page
.done:
    rts

asm_graph_release:
    lda asm_graph_loaded
    beq +
    dec asm_graph_loaded
    lda #$91
    ldx #asm_graph_pages
    bne transfer_asm_graph
+   rts

transfer_asm_graph:
    pha
    lda #>asm_macro_library_reu
    ldy #>asm_graph_ram
    jsr macro_page_dma
    stx dma_len+1
    pla
    jmp dma

!ifdef asm_graph_warm_cache {
; Every fetch is checked. Bankless ReadyOS may reuse unallocated heap
; pages without marking them as owned. A live block takes priority.
!zone transfer_asm_graph_cache
transfer_asm_graph_cache:
    pha
    !if hosted {
        ldx parser_helpers_bank
        cpx #$ff
        beq .heap
    } else {
        ldx #asm_graph_cache_bank
    }
    lda #>asm_graph_cache_reu
.transfer:
    jsr source_reu_setup
    stx dma_reu+2
    lda #>asm_graph_ram
    sta dma_c64+1
    lda #asm_graph_packet_pages
    sta dma_len+1
    pla
    jsr dma
    clc
    rts
    !if hosted {
.heap:
    !ifdef asm_type_heap_cache {
        ; The native qualifier still needs this overlapping extent.
        bit asm_graph_helpers_dirty
        bmi .occupied
    }
    ldx #heap_pages-1
.check:
    lda heap_page_end,x
    bne .occupied
    dex
    cpx #asm_graph_heap_first-1
    bne .check
    lda host_reu_page
    clc
    adc #heap_data_page+asm_graph_heap_first
    ldx host_reu_bank
    jmp .transfer
.occupied:
        pla
        sec
        rts
    }
}

asm_graph_loaded: !byte 0
