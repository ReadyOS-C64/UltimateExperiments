; public build_current: parse -> emit canonical code -> link and publish.
; Carry set on failure, status and error_at exposed to the host.
!zone build_phase
build_current:
    lda #0
    beq .start
build_editor_source:
    lda source_paging_hint
    ora #$40
.start:
    sta term_paging
    lda $01
    pha
    and #$fe                    ; expose compiler RAM, keep KERNAL and I/O
    sta $01
    jsr .compile
    ldy #0
    sty term_paging
    tay
    pla
    sta $01
    tya
    rts
.compile:
    lda #0
    sta source_diagnostic
    sta link_error_name
    sta last_error
    sta error_at
    sta error_at+1
    lda #phase_parse
    jsr compile_parse
    bcs .failed
    lda #phase_emit
    jsr overlay_call
    jsr restore_asm_buffers
    bcs .failed
    ldx #publish_source
    bne link_with_saved_zp
.failed:
    rts

; Emit returns here on success and after its stack-unwinding failure.
; Preserve the result while returning any loaned buffer pages.
!zone restore_asm_buffers
restore_asm_buffers:
    php
    pha
    lda asm_buffer_loan
    beq .done
    jsr restore_asm_loans
    lda #0
    sta asm_buffer_loan
.done:
    pla
    plp
    rts
asm_buffer_loan: !byte 0

!zone asm_load_state_layout
asm_load_state_layout:
    lda array_init_present
    beq .layout
    lda #$90
    jsr asm_transfer_initializer
.layout:
    jmp load_asm_layout

; The lower initializer page overlaps Layout staging and branches.
asm_transfer_initializer:
    pha
    lda #>asm_initializer_reu
    jsr source_reu_setup
    lda #>array_initial_work
    sta dma_c64+1
    inc dma_len+1
!if hosted {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
    pla
    jmp dma

; X selects an arbitrary canonical object ($ff), a disk-verified object
; ($fe), a validated library node ($fd), an emitter object ($fc), or a slot.
link_with_saved_zp:
    stx reload_slot
    lda active_overlay
    cmp #phase_parse
    bne +
    lda #$ff                     ; a direct publish can reuse the lookup page
    sta active_overlay
+
    lda #0
    sta last_error
    sta link_error_name
    ; Share the CPU's two indirect pointer pairs only for the linker call.
    ldx #3
-   lda ptr,x
    pha
    dex
    bpl -
    jsr publish
    ldx #0
-   pla
    sta ptr,x
    inx
    cpx #4
    bne -
    lda last_error
    beq +
    sec
    rts
+   clc
    rts
run_current:
    lda #0
    sta run_arg_bytes
run_export:
    sta run_export_index
    lda #>string_concat_buffer-1
    sta string_concat_page
    lda #0
    sta link_error_name
    sta last_error
    sta error_at
    sta error_at+1
    ; The registry outlives linked code. A rejected entry should not
    ; fetch the runner, restore DLL pages or activate providers.
    ldx current_slot
    bmi .empty
    lda run_export_index
    cmp module_export_counts,x
    bcs .arguments
    jsr export_addresses
    ldy run_export_index
    lda .signature_offsets,y
    tay
    jsr read_registry
    sta run_type
    and #signature_array|signature_pointer
    bne .arguments
    lda run_type
    lsr
    and #(max_args*2)
    cmp run_arg_bytes
    bne .arguments
    lda run_type
    and #signature_type_mask
    sta run_type
    lda #phase_run
    cmp active_overlay
    beq .run
    jsr overlay_load
    ldx current_slot
.run:
    lda $01
    pha
    and #$fe                    ; restore and execute code in the BASIC shadow
    sta $01
    jsr runner_entry
    tay
    pla
    sta $01
    tya
    rts
.arguments:
    lda #err_arguments
    jmp fail
.empty:
    lda #err_empty
    jmp fail
.signature_offsets:
!for i, 0, max_exports-1 {
    !byte i*registry_stride+8
}

; A selects a phase. Preserve the overlay's result contract when it returns.
!zone overlay_dispatch
overlay_call:
    jsr overlay_load
    jmp window

overlay_load:
    cmp active_overlay
    beq .done
    tax
    jsr sync_source_extension
    cpx #phase_run
    beq +
    jsr park_run_pages
    jsr invalidate_run_providers
+
    cpx #phase_run
    bne load_packed_overlay
    jsr overlay_descriptor
load_window:
    lda #>window
    sta dma_c64+1
    lda #<window
    sta dma_c64
    jsr fetch_overlay
finish_overlay_load:
    cpx #phase_parse
    bne .done
    jmp load_parser_helpers
.done:
    rts

fetch_overlay:
    lda #$91
    jsr dma
    stx active_overlay
    rts

!zone load_packed_overlay
load_packed_overlay:
    lda overlay_cached,x
    beq .packed
    jsr overlay_cache_descriptor
    jmp load_window
.packed:
    jsr overlay_descriptor
    lda overlay_staging_lo,x
    sta dma_c64
    lda overlay_staging_hi,x
    sta dma_c64+1
    jsr fetch_overlay
    jmp compiler_unpack
; The packer fills the staged address, REU offset and size of the four phases.
overlay_staging_lo: !fill phase_count,0
overlay_staging_hi: !fill phase_count,0

; The extra compiler extent belongs to this app on either target.
!zone overlay_cache_descriptor
overlay_cache_descriptor:
!if hosted {
    lda parser_helpers_bank
} else {
    lda #0
}
    sta dma_reu+2
    lda #0
    sta dma_reu
    sta dma_c64
    lda .cache_pages,x
    sta dma_reu+1
    lda .size_lo,x
    sta dma_len
    lda .size_hi,x
    sta dma_len+1
    rts
.cache_pages: !byte >edit_cache_reu,>parse_cache_reu,>emit_cache_reu,0,>disk_cache_reu
    !byte >scanner_cache_reu,>lookup_cache_reu,>parser_helpers_reu,>parse_helpers_reu
    !byte >parse_flow_reu
.size_lo: !byte <editor_cached_size,<parser_size,<emitter_size,0,<disk_size
    !byte <parse_scanner_size,<parse_lookup_cache_size,<compiler_high_size,<parse_helpers_size
    !byte <(high_run_end-app_high_ram)
.size_hi: !byte >editor_cached_size,>parser_size,>emitter_size,0,>disk_size
    !byte >parse_scanner_size,>parse_lookup_cache_size,>compiler_high_size,>parse_helpers_size
    !byte >(high_run_end-app_high_ram)

!zone parser_image_transfers
load_parser_helpers:
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    bne +
    ldx #parse_scanner_descriptor
    jmp expand_parse_scanner
+
}
flow_fetch_end = *+1
    ldy #flow_parser_cache_descriptor ; patched when code is linked into high Run RAM
    lda #$91
    ldx #scanner_cache_descriptor
transfer_parser_cache:
    sta .command+1
    sty .end+1
.next:
    jsr overlay_cache_descriptor
    lda .cpu_lo-scanner_cache_descriptor,x
    sta dma_c64
    lda .cpu_hi-scanner_cache_descriptor,x
    sta dma_c64+1
.command:
    lda #0
    jsr dma
    inx
.end:
    cpx #0
    bne .next
    lda #flow_parser_cache_descriptor
    sta flow_fetch_end
    rts
.cpu_lo: !byte <parse_scanner_ram,<parse_lookup_ram,<compiler_high_ram,<parse_helpers_ram,<app_high_ram
.cpu_hi: !byte >parse_scanner_ram,>parse_lookup_ram,>compiler_high_ram,>parse_helpers_ram,>app_high_ram

; Overlay descriptors are relative to the host-owned REU extent.
overlay_descriptor:
    lda overlay_offsets_lo,x
    sta dma_reu
    lda host_reu_bank
    sta dma_reu+2
    lda overlay_offsets_hi,x
    clc
    adc host_reu_page
    sta dma_reu+1
    lda overlay_sizes_lo,x
    sta dma_len
    lda overlay_sizes_hi,x
    sta dma_len+1
    rts

; Cold start. Round trip the last reserved byte and restore it afterward.
!zone cold_start
runtime_init:
    lda #<reu_probe
    sta dma_c64
    lda #>reu_probe
    sta dma_c64+1
    lda #$ff
    sta dma_reu
    lda host_reu_page
    clc
    adc #>(reu_bytes-1)
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    lda #0
    sta dma_len+1
    lda #1
    sta dma_len
    lda #$91
    jsr dma
    lda reu_probe
    sta reu_probe_original
    eor #$ff
    sta reu_probe_expected
    sta reu_probe
    lda #$90
    jsr dma
    lda reu_probe_original
    sta reu_probe
    lda #$91
    jsr dma
    lda reu_probe
    cmp reu_probe_expected
    php
    lda reu_probe_original
    sta reu_probe
    lda #$90
    jsr dma
    plp
    beq .present
    lda #err_reu
    jmp fail
.present:
!if hosted = 0 {
    lda standalone_seeded
    bne .seeded
}
    jsr seed_runtime
!if hosted = 0 {
    inc standalone_seeded
.seeded:
}
    lda #$ff
    sta active_overlay
    sta current_slot
    sta buffer_owner
    jsr park_library
    lda #0
    sta module_count
    sta module_slots
    ldx #max_modules-1
-   sta module_extensions,x
    sta module_compact_size,x
    sta module_deps,x
    dex
    bpl -
    sta active_providers
    sta active_heap_providers
    jsr reset_heap
    jsr reset_source_buffer
    sta last_error
    sta link_error_name
    clc
    rts

; Immediate transfers, no REU IRQs. Protect the descriptor from CPU IRQs.
; Fixed-address fills restore increment mode before restoring P.
dma:
    php
    sei
    pha
    lda $df00
    lda #0
    sta $df09
    sta $df0a
dma_addresses:
    lda dma_c64
    sta $df02
    lda dma_c64+1
    sta $df03
    lda dma_reu
    sta $df04
    lda dma_reu+1
    sta $df05
    lda dma_reu+2
    sta $df06
    lda dma_len
    sta $df07
    lda dma_len+1
    sta $df08
    pla
    sta $df01
    plp
    rts

; Fill an advancing REU range from one fixed C64 byte, or the reverse.
; Restore normal address control before releasing the outer IRQ mask.
dma_zero_reu:
    lda #<zero_byte
    sta dma_c64
    lda #>zero_byte
    sta dma_c64+1
    lda #$90
    ldy #$80
    bne dma_fill_fixed
dma_fill_ram:
    lda #$91
    ldy #$40
dma_fill_fixed:
    php
    sei
    jsr .fixed_source
    lda #0
    sta $df0a
    plp
    rts
.fixed_source:
    php
    pha
    lda $df00
    lda #0
    sta $df09
    sty $df0a
    jmp dma_addresses
zero_byte: !byte 0

!source "src/linker.asm"
!source "src/providers.asm"
!source "src/variables.asm"
!source "src/scan.asm"
!source "src/sourceswap.asm"
!source "src/pointers.asm"
!source "src/scanident.asm"

!source "src/stateexports.asm"
!source "src/stringindex.asm"
!source "src/stringcompiler.asm"
!source "src/stringconcat.asm"
!source "src/stringreference.asm"
!source "src/updatesource.asm"
!source "src/branches.asm"
!source "src/relocations.asm"
!source "src/bodysummary.asm"
!source "src/importpack.asm"
!source "src/arithmetic.asm"

fail:
    sta last_error
    sec
    rts

!if hosted = 0 {
standalone_seeded: !byte 0
}
active_overlay: !byte $ff
overlay_cached:
edit_cached: !byte 0
parse_cached: !byte 0
emit_cached: !byte 0
!byte 0                         ; Run is stored raw in the primary extent
disk_cached: !byte 0
current_slot: !byte $ff
last_error: !byte 0
error_at: !word 0
source_diagnostic: !byte 0
source_error_offset: !word 0
run_type: !byte 0
run_export_index: !byte 0
run_arg_bytes: !byte 0
run_stack: !byte 0
run_arguments: !fill max_args*2
run_high: !byte 0
term_count: !byte 0
dma_c64: !word 0
dma_reu: !byte 0,0,0
dma_len: !word 0
host_reu_page: !byte 0
host_reu_bank: !byte 0
!if hosted {
parser_helpers_bank: !byte $ff
}
reu_probe: !byte 0
reu_probe_original: !byte 0
reu_probe_expected: !byte 0
; Startup help and the Parse scanner have their own staging destinations.
overlay_offsets_lo: !byte 0,0,0,<tail_seed_reu,0,<shell_help_offset,<parse_scanner_offset
overlay_offsets_hi: !byte 0,0,0,>tail_seed_reu,0,>shell_help_offset,>parse_scanner_offset
overlay_sizes_lo: !byte 0,0,0,<(end_runner-seed_runner),0,<shell_help_token_bytes,<scanner_token_bytes
overlay_sizes_hi: !byte 0,0,0,>(end_runner-seed_runner),0,>shell_help_token_bytes,>scanner_token_bytes
