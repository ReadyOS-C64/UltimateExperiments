!zone module_cache

; The final staged Ctrl-L parent occupies the first upper pair's page.
fixed_execution_flag:
!if hosted {
    cpx #fixed_execution_pages-1
    bne +
    lda parser_helpers_bank
    cmp #$ff
    bne +
    lda pending_extension
    bne .reserved              ; a narrow DLL can use the first page
+
}
    cpx #single_execution_pages
    bne +
    lda library_depth
    cmp #max_modules-1
    bne +
.reserved:
    lda #$ff
    rts
+   lda execution_page_flags,x
    rts

; X is the root slot. Rehydrate every missing page in its dependency graph
; before executing any Pascal. Internal calls stay on their normal JMP gates.
; A runnable root has already had its entire closure and providers activated.
; On success, X still selects that root.
ensure_resident:
    lda slot_bits,x
    bit runnable_slots
    bne .ready
    stx activation_root
    jsr dependency_closure
    sta required_slots
    lda #0
    sta required_providers
    sta required_heap_providers
    ldx #0
.next:
    lda slot_bits,x
    and required_slots
    beq .skip
    lda module_providers,x
    ora required_providers
    sta required_providers
    lda module_heap_providers,x
    ora required_heap_providers
    sta required_heap_providers
    lda module_pages,x
    bne .skip
    stx activation_slot
    jsr link_with_saved_zp
    bcs .done
    ldx activation_slot
.skip:
    inx
    cpx #max_modules
    bcc .next
    jsr activate_providers
    bcs .done
    ldx activation_root
    lda required_slots
    sta runnable_closures,x
    lda slot_bits,x
    ora runnable_slots
    sta runnable_slots
.ready:
    clc
.done:
    rts

; X is the slot being changed. Invalidate each activated root that used it.
; Use the recorded closure so transitive callers are covered even when
; the directory is changing. Leave X available to the caller.
!zone invalidate_runnable
invalidate_runnable:
    lda runnable_slots
    beq .done
    ldy #max_modules-1
.next:
    lda slot_bits,y
    bit runnable_slots
    beq .skip
    lda slot_bits,x
    and runnable_closures,y
    beq .skip
    lda slot_bits,y
    eor runnable_slots
    sta runnable_slots
.skip:
    dey
    bpl .next
.done:
    rts

; Get the transitive closure of the slot bitmask in A. Expand each
; reachable slot once, including in a sparse or cyclic graph.
!zone dependency_closure
dependency_closure:
    cmp #0
    beq .done
    cmp #$ff
    beq .done
    sta reachable_deps
.scan:
    sta pending_closure
    and #$0f
    bne .low
    lda pending_closure
    lsr
    lsr
    lsr
    lsr
    tay
    ldx .high_slots,y
    bne .expand
.low:
    tay
    ldx .low_slots,y
.expand:
    lda pending_closure
    eor slot_bits,x
    sta pending_closure
    lda module_deps,x
    beq .next
    ora reachable_deps
    cmp #$ff
    beq .done
    tay
    eor reachable_deps           ; queue only the newly discovered slots
    sty reachable_deps
    ora pending_closure
    bne .scan
.next:
    lda pending_closure
    bne .scan
    lda reachable_deps
.done:
    rts

; Slot number of the lowest set bit in a nonzero nibble.
.low_slots:  !byte 0,0,1,0,2,0,1,0,3,0,1,0,2,0,1,0
.high_slots: !byte 0,4,5,4,6,4,5,4,7,4,5,4,6,4,5,4

; Release execution pages between runs. Directory entries, dependency masks,
; cached code and current selection survive. Gate addresses never change.
!zone park_library
park_library:
    lda #0
    sta runnable_slots
    ldx #execution_pages-1
-   sta execution_page_flags,x
    dex
    bpl -
    ldx #max_modules-1
-   sta module_pages,x
    dex
    bpl -
    ldy #3*(max_modules*max_exports-1)
.next:
    lda #<inactive_gate
    sta gates+1,y
    lda #>inactive_gate
    sta gates+2,y
    dey
    dey
    dey
    cpy #$fd
    bne .next
    rts

inactive_gate:
    lda #err_cache
    jmp fail

; Park any Run pair touched by the incoming overlay. A pair above the
; fetch can stay linked. The DLL's canonical image is already in REU.
!zone park_run_pages
park_run_pages:
    lda execution_page_flags+fixed_execution_pages
!for pair, 1, run_execution_pairs-1 {
    ora execution_page_flags+fixed_execution_pages+pair
}
    beq .compiler
    ldy overlay_window_ends,x
    lda #>run_dll_ram
    jsr park_execution_range
.compiler:
    cpx #phase_parse
    beq .banked
    cpx #phase_emit
    bne .done
.upper:
    lda #>parse_helpers_ram
    ldy #>extended_ram
    jmp park_execution_range
.done:
    rts
.banked:
    lda #>var_names
    ldy #>placement_ram
    jsr park_execution_range
    lda execution_page_flags+fixed_execution_pages-1
    beq +
    ldy #>extended_end
    jsr park_execution_range
+
    lda #>compiler_high_ram
    ldy #>high_run_end            ; includes the two app-high pairs
    jsr park_execution_range
    jmp .upper
overlay_window_ends: !byte >edit_packed_end,>run_dll_end,>run_dll_end,>window,>disk_packed_end

; Preserve X, the module slot. The duplicate low-pool flag identifies
; an old pair even if the replacement has already changed its size.
!zone release_execution_page
release_execution_page:
    lda module_pages,x
    beq .done
    cmp #>module_ram
    bcc .pair
    cmp #>placement_ram
    bcc .low
.pair:
    ldy #execution_pages-1
-   cmp execution_page_addresses,y
    beq .clear
    dey
    cpy #single_execution_pages
    bcs -
    rts
.low:
    sec
    sbc #>module_ram
    tay
    lda module_pages,x
    cmp execution_page_flags+1,y
    bne .clear
    lda #0
    sta execution_page_flags+1,y
.clear:
    lda #0
    sta execution_page_flags,y
    sta module_pages,x
.done:
    rts

; Release only the selected unit's linked pages. A later Run restores it
; through the dependency mask, even if its caller is already resident.
park_current:
    jsr selected_slot
    bcs +
    jsr park_slot
    clc
+   rts

; Drop only an unreferenced unit. Stable slot numbers keep bound gates
; and the state of every other generation intact.
!zone unload_unit
unload_current:
    jsr selected_slot
    bcs .done
    lda slot_bits,x
    ldy #max_modules-1
.scan:
    and module_deps,y
    bne .in_use
    lda slot_bits,x
    dey
    bpl .scan
    jsr discard_slot
    jsr select_next
    clc
.done:
    rts
.in_use:
    lda #err_unit_in_use
    jmp fail

selected_slot:
    lda #0
    sta last_error
    sta error_at
    sta error_at+1
    ldx current_slot
    bmi +
    clc
    rts
+   lda #err_empty
    jmp fail

; X is occupied. Invalidate gates and free CPU and REU allocation.
; The old bytes are unreachable. Publication initializes state on reuse.
discard_slot:
    lda slot_bits,x
    eor module_slots
    sta module_slots
    dec module_count
    lda #0
    sta module_extensions,x
    sta module_compact_size,x
    sta module_deps,x
park_slot:
    lda module_pages,x
    beq .park_gates
    jsr invalidate_runnable
    jsr release_execution_page
.park_gates:
    ldy gate_offsets,x
    lda #max_exports
    sta park_gates
.gate:
    lda #<inactive_gate
    sta gates+1,y
    lda #>inactive_gate
    sta gates+2,y
    iny
    iny
    iny
    dec park_gates
    bne .gate
    rts

select_next:
    ldx current_slot
    lda module_slots
    beq .empty_selection
.next_slot:
    inx
    txa
    and #max_modules-1
    tax
    lda slot_bits,x
    and module_slots
    beq .next_slot
    bne .selected
.empty_selection:
    ldx #$ff
.selected:
    stx current_slot
    txa
    rts

park_gates: !byte 0

!zone object_cache
compact_limit = $80              ; save at least 128 DMA bytes per transfer
implicit_extension = $ff         ; canonical extension consists of 256 zeros

cache_descriptor:
    lda #<meta
    sta dma_c64
    lda #>meta
    sta dma_c64+1
    lda #0
    sta dma_reu
    sta dma_len
    lda host_reu_bank
    sta dma_reu+2
    lda #2
    sta dma_len+1
    lda pending_slot
    asl
    clc
    adc #cache_first_page
    adc host_reu_page
    sta dma_reu+1
    rts

; Read metadata into its fixed page and code into either object scratch
; or an unclaimed execution page. The directory supplies the sizes.
fetch_cached_object:
    lda #>object
fetch_cached_at:
    sta object_code_page
    ldx pending_slot
    ldy module_extensions,x
    sty pending_extension
    lda module_compact_size,x
    ldx #0
    cpy #0
    bne .base
    cmp #implicit_extension
    beq .base
    tax
.base:
    jsr cache_descriptor
    lda object_code_page
    cmp #>object
    bne .split
    cpx #0
    beq .full
.split:
    ldy #$91
    jsr transfer_base_pages
    jmp .check_version
.full:
    lda #$91
    jsr dma
.check_version:
    ldx pending_slot
    lda module_compact_size,x
    cmp #implicit_extension
    beq .implicit
    ; Only a slot allocated an extension can receive a second DMA page.
    +extended_object
    beq .expect_extension
    lda pending_extension
    beq .checksum
    bne .bad
.expect_extension:
    lda pending_extension
    beq .bad
    ldy module_compact_size,x
    ldx object_code_page
    inx
    lda #$91
    jsr transfer_extension_at
.checksum:
    ldx pending_slot
    lda module_compact_size,x
    beq .checksum_full
    cmp m_size
    bne .bad
    tax
    jsr checksum_short_at
    clc
    rts
.bad:
    sec
    rts
.checksum_full:
    jsr checksum_at
    clc
    rts
.implicit:
    +extended_object
    bne .bad
    lda m_size
    ora pending_extension
    bne .bad
    jsr checksum_base_at
    clc
    rts

store_cached_object:
    jsr commit_extension_move
    lda pending_extension
    bne .store_full
    lda pending_compact_size
    beq .store_full
    cmp #implicit_extension
    beq .store_full
    ldy #$90
    bne transfer_compact
.store_full:
    jsr cache_descriptor
    lda #$90
    jsr dma
    ldy pending_compact_size
    lda #$90
; Y is the extension prefix length, or zero for an entire page.
transfer_extension:
    ldx #>object_extension
transfer_extension_at:
    stx dma_c64+1
    ldx pending_extension
    beq .done
    pha
    jsr extension_descriptor
    pla
    jmp dma
.done:
    rts

; X identifies a shared half page or the slot's private overflow page.
; Y is the transfer length. The caller supplies the CPU page and the
; primary bank in the existing descriptor.
extension_descriptor:
    sty dma_len
    lda #1
    cpy #0
    beq +
    lsr
+
    sta dma_len+1
    txa
    bmi .overflow
    dex
    txa
    lsr                         ; carry selects the upper 128-byte half
    tax
    lda #0
    ror
    sta dma_reu
    txa
    clc
    adc #cache_extension_page
    adc host_reu_page
    sta dma_reu+1
    rts
.overflow:
    ; The base descriptor already cleared the low REU address byte.
    lda pending_slot
    ora #>cache_overflow_reu
    sta dma_reu+1
!if hosted {
    lda parser_helpers_bank
    sta dma_reu+2
}
    rts

; A is the code prefix length and Y is the REU command. Transfer just
; the prefix at the second slot page and all of the first metadata page.
transfer_compact:
    tax
    jsr cache_descriptor
    lda #>object
; A is the destination/source CPU code page. X is the prefix length,
; with zero selecting a full page. Y holds the REU command.
transfer_base_pages:
    pha
    dec dma_len+1               ; metadata first in both RAM and REU
    tya
    jsr dma
    pla
    sta dma_c64+1
    stx dma_len
    cpx #0
    beq +
    dec dma_len+1
+
    inc dma_reu+1
    tya
    jmp dma

; With no empty pair, two holes in different pages can be combined by
; moving the compact neighbor of the first hole into the second.
!zone plan_extension_move
plan_extension_move:
    ldy #0
    lda extension_used
.first:
    lsr
    bcc .found_first
    iny
    cpy #cache_extension_halves
    bcc .first
    rts
.found_first:
    sty extension_used
.second:
    iny
    cpy #cache_extension_halves
    bcs .done
    lsr
    bcs .second
    iny
    lda extension_used
    eor #1
    clc
    adc #1
    ldx #max_modules-1
.owner:
    cmp module_extensions,x
    beq .found_owner
    dex
    bpl .owner
    sec
.done:
    rts
.found_owner:
    sty pending_move_to
    stx pending_move_slot
    lda extension_used
    and #$fe
    tay
    iny
    clc
    rts

; Keep the first running sum in A and the rolling sum in borrowed zero
; page. Each ADC operand is patched to the active canonical page.
!macro sum_byte .index, ~.label, .keep_sum_in_y {
.label:
    clc
    adc object+.index,x
    tay
    clc
    adc ptr
    sta ptr
    !if .keep_sum_in_y = 0 { tya }
}

!zone object_checksum
; X is the compact prefix length in the final code page. Moving a whole
; page ahead of the others leaves both sums unchanged: each other page
; adds the moved page's starting sum 256 times. Check the prefix first.
; Its zero tail adds (256 - length) * sum, or -length * sum modulo 256.
object_checksum_short:
    lda #>object
    sta object_code_page
checksum_short_at:
    ; Start X at -length. Offsetting the absolute operand by the same
    ; amount makes the first byte land on the selected code page.
    stx .prefix_byte+2
    stx .remaining
    lda object_code_page
    sta .prefix_byte+3
    +extended_object
    beq +
    dec .prefix_byte+3
+
    lda ptr
    pha
    lda #0
    sec
    sbc .remaining
    tax
    lda #0
    sta ptr
.prefix:
    +sum_byte 0, ~.prefix_byte, 0
    inx
    bne .prefix
    sta .sum
    sta .factor
    lda #0
.multiply:
    lsr .remaining
    bcc +
    clc
    adc .factor
+   asl .factor
    ldx .remaining
    bne .multiply
    sta .factor
    lda ptr
    sec
    sbc .factor
    sta ptr
    ldx #1
    lda .prefix_byte+3
    cmp object_code_page
    bne +
    inx
+
    lda #>meta
    bne .configure

object_checksum:
    lda #>object
    sta object_code_page
checksum_at:
    +extended_object
    beq .full_extension
; A whole zero page contributes 256 * sum to the rolling sum, or zero.
checksum_base_at:
    ldx #2
    bne .full_init
.full_extension:
    ldx #3
.full_init:
    lda ptr
    pha
    lda #0
    sta ptr
    sta .sum
    lda #>meta
.configure:
    stx .pages
    ldx #.check_zero-(.again+2)
    stx .again+1
    jmp .patch_page
.page:
    ldx #0
    tay
.resume_sum:
    tya
.next:
    +sum_byte 0, ~.b0, 0
    +sum_byte 1, ~.b1, 0
    +sum_byte 2, ~.b2, 0
    +sum_byte 3, ~.b3, 0
    +sum_byte 4, ~.b4, 0
    +sum_byte 5, ~.b5, 0
    +sum_byte 6, ~.b6, 0
    +sum_byte 7, ~.b7, 1
.advance:
    ; X is eight-byte aligned. Round to the end of this group and step.
    txa
    ora #7
    tax
    inx
.again:
    bne .resume_sum
    tya
    dec .pages
    beq .done
    sta .sum
    ldx #(.resume_sum-(.again+2)) & $ff
    stx .again+1
    lda .b0+3
    cmp #>meta
    bne +
    lda object_code_page
    bne .patch_page
+
    clc
    adc #1
.patch_page:
    ldx #7
.patch:
    ldy operand_offsets,x
    sta .next,y
    dex
    bpl .patch
    lda .sum
    jmp .page
.done:
    sta checksum
    lda ptr
    sta checksum+1
    pla
    sta ptr
    lda checksum
    rts

; Probe every byte. Eight zeros leave the first sum alone and add
; eight copies of it to the rolling sum. Code pages use the plain loop.
.check_zero:
    lda meta,x
    bne .nonzero
    ora meta+1,x
    ora meta+2,x
    ora meta+3,x
    ora meta+4,x
    ora meta+5,x
    ora meta+6,x
    ora meta+7,x
    bne .nonzero
    tya
    asl
    asl
    asl
    clc
    adc ptr
    sta ptr
    jmp .advance
.nonzero:
    jmp .resume_sum
.pages: !byte 0
.sum: !byte 0
.remaining: !byte 0
.factor: !byte 0
operand_offsets:
    !byte .b0+3-.next,.b1+3-.next,.b2+3-.next,.b3+3-.next
    !byte .b4+3-.next,.b5+3-.next,.b6+3-.next,.b7+3-.next

!source "src/validate.asm"

runnable_slots: !byte 0
checksum: !word 0
