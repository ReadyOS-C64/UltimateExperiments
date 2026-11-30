!source "layout.sym"
* = asm_value_packet_ram
!ifdef native_assembly_record_results {
    !source "asm-record-call.asm"
    !fill asm_result_return-*,0
    !source "asm-record-result.asm"
    !fill asm_signed_roots_low-*,0
}
!fill asm_stored_field_dereference-*,0
!source "asm-stored-fields.asm"
!fill asm_value_storage_ram-*,0
!source "asm-storage-values.asm"
!fill asm_field_worker_ram-*,0
!source "asm-borrowed-dispatch.asm"
!fill asm_value_worker_ram-*,0
!source "asm-record-values.asm"
!ifdef native_assembly_record_results {
    !if asm_value_packet_end > asm_owned_end {
        !error "Assembly result staging crosses the parked owned-tool pages"
    }
    !if hosted {
        !source "asm-record-raw-return.asm"
    }
}
!fill asm_signed_worker_ram-*,0
!source "asm-signed-dispatch.asm"
!fill asm_value_catalog_fixup-*,0
; Request a replay during sizing. Register the catalog's JMP in final Emit.
    lda #1
    ldx asm_pass
    beq .layout
    sta asm_pending_relocations
    ldx #rel_image_word
    stx asm_pending_relocations+1
    rts
.layout:
    sta asm_needs_symbols
    rts
!ifdef native_assembly_record_results {
    !if hosted {
        !if asm_result_destination_ram+$100 > public_array_compiler_ram {
            !error "Assembly result worker crosses the idle comparison loan"
        }
    } else {
        !if asm_result_destination_ram+$100 > array_gate_ram {
            !error "Assembly result worker crosses the declaration helper page"
        }
    }
    !fill asm_owned_ram-*,0
    !pseudopc asm_result_destination_ram {
        !source "asm-result-destination.asm"
        !fill asm_result_destination_ram+$fe-*,0
    }
} else {
    !fill asm_value_packet_end-2-*,0
}
