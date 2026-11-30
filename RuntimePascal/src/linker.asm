; Publish compiled code or restore a registered object from its REU cache.
; Link into a free RAM page. A failed publish keeps old code and its gate.
publish_disk = $fe
publish_library = $fd
publish_source = $fc
import_unit_missing = 0
import_export_missing = 1
import_signature_mismatch = 2
import_self_reference = 3
import_dependency_cycle = 4
import_invalid_disk_name = 5
export_name_changed = 6
export_signature_changed = 7
export_removed = 8
!zone native_linker
publish:
    lda #0
    sta pending_compact_size
    sta pending_move_to
    ldx reload_slot
    bmi .compiled
    cpx #max_modules
    bcs .cache_error
    lda slot_bits,x
    and module_slots
    beq .cache_error
    stx pending_slot
    lda module_extensions,x
    sta pending_extension
    jsr allocate_execution_page
    bcc +
    jmp .placement_limit
+
    jsr fetch_cached_at
    bcs .cache_error
    ldx pending_slot
    lda checksum
    cmp module_sum,x
    bne .cache_error
    lda checksum+1
    cmp module_sum_hi,x
    bne .cache_error
    jsr validate_code_at
    bcs .cache_error
    ; The cache address already identifies the slot. Verify its name and
    ; ABI against that entry without searching the namespace or directory.
    lda pending_slot
    asl
    asl
    asl
    tax
    ldy #0
.cached_name:
    lda m_unit,y
    cmp module_names,x
    bne .cache_error
    inx
    iny
    cpy #8
    bne .cached_name
    ldx pending_slot
    lda m_exports
    cmp module_export_counts,x
    bne .cache_error
    jsr check_exports
    bcs .cached_abi_error
    jmp .init_binding
.cache_error:
    lda #err_cache
    jmp fail
.cached_abi_error:
    jmp link_error
.compiled:
    cpx #publish_source
    bcc .cache_error
    cpx #$ff
    beq .checksum
    cpx #publish_source
    bne .disk
    ldx m_size
    beq .implicit
    cpx #compact_limit+1
    bcs .checksum
    stx pending_compact_size
    jsr object_checksum_short
    jmp .validate
.implicit:
    ldx #implicit_extension
    stx pending_compact_size
    lda #>object
    sta object_code_page
    jsr checksum_base_at
    jmp .validate
.disk:
    lda disk_compact_size
    sta pending_compact_size
    lda disk_sum
    sta checksum
    lda disk_sum+1
    sta checksum+1
    cpx #publish_library
    beq .identify               ; the disk walk validated this exact object
    bne .validate
.checksum:
    jsr object_checksum
.validate:
    jsr validate_object
    bcs .cache_error
.identify:
    lda #<m_unit
    sta aux
    lda #>m_unit
    sta aux+1
    jsr provider_namespace
    bcc .bad
    jsr find_module
    bcs .new_slot
    ldx found_slot
    ; Ctrl-L checked the existing root before walking its imports.
    ; The walk can only add slots, so that root's ABI is still current.
    ldy reload_slot
    cpy #publish_library
    beq .choose_page
    jsr check_exports
    bcs .bad
    ldx found_slot
    jmp .choose_page
.new_slot:
    ldx #0
.free_slot:
    lda slot_bits,x
    and module_slots
    beq .choose_page
    inx
    cpx #max_modules
    bcc .free_slot
    lda #err_limit
    jmp fail
.bad:
    jmp link_error
.choose_page:
    stx pending_slot
    ldy #0
    lda pending_compact_size
    cmp #implicit_extension
    beq .allocate_page
    +extended_object
    bne .allocate_page
    jsr choose_extension
    bcc .allocate_page
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    beq .placement_limit
}
    ldy #overflow_extension
    bne .allocate_page
.placement_limit:
    lda #err_limit
    jmp fail
.allocate_page:
    sty pending_extension
    jsr allocate_execution_page
    bcs .placement_limit
.init_binding:
    lda #0
    sta pending_deps
    sta pending_providers
    sta pending_heap_providers
    sta pending_near
    ; Resolve each unique import into a resident gate once.
    ldx #0
    stx import_cursor
.resolve:
    ldx import_cursor
    cpx m_imports
    beq .resolve_done
    jsr object_import
    jsr check_import_version
    bcs .import_bad
    jsr find_provider
    bcc .store_address
    cmp #import_unit_missing
    bne .import_bad
.dll:
    jsr find_module
    bcs .import_unit
    ldx found_slot
    cpx pending_slot
    beq .import_self
    lda slot_bits,x
    ora pending_deps
    sta pending_deps
    jsr find_export
    bcs .import_bad
    jsr export_gate_address
.store_address:
    ldx import_cursor
    sta resolved_lo,x
    tya
    sta resolved_hi,x
    inc import_cursor
    bne .resolve
.import_unit:
    lda #import_unit_missing
    beq .import_bad
.import_self:
    lda #import_self_reference
.import_bad:
    jmp import_link_error
.resolve_done:
    jsr check_array_publish
    bcc +
    jmp .cache_error
+
    ; A restore must bind the same direct dependencies. Publication
    ; keeps the registered graph acyclic, including when code is parked.
    ldx reload_slot
    bmi .check_cycle
    lda pending_deps
    cmp module_deps,x
    beq .begin_relocation
    jmp .cache_error
.check_cycle:
    lda pending_deps
    beq .copy_code
    jsr dependency_closure
    ldx pending_slot
    and slot_bits,x
    beq .copy_code
    jmp report_dependency_cycle
.copy_code:
    lda candidate_page
    ldx pending_extension
    jsr copy_object_code
.begin_relocation:
    ldx #0
.relocate:
    cpx relocation_end
    bne +
    jmp .cache
+   lda reloc_work,x
    sta ptr
    lda reloc_work+1,x
    and #rel_second_page
    beq .first_operand_page
    lda candidate_page
    clc
    adc #1
    bne .operand_page
.first_operand_page:
    lda candidate_page
.operand_page:
    sta ptr+1
    ldy #0
    lda reloc_work+1,x
    and #$ff-rel_second_page
    beq .local
    cmp #rel_local_call
    beq .local
    cmp #rel_jump
    beq .local
    cmp #rel_image_word
    beq .local
    cmp #rel_image_high
    beq .add_image_page
    cmp #rel_near_var
    beq .near_var
    cmp #rel_word_inc
    beq .word_inc
    cmp #rel_multiply
    bcc +
    jmp .arithmetic
+
    cmp #rel_far_read
    bcs .far_var                 ; the validator already checked the kind
    stx relocation_cursor
    tax
    lda resolved_lo-1,x
    sta (ptr),y
    lda resolved_hi-1,x
    ldx relocation_cursor
    jmp .word_high
.local:
    ldy #1
.add_image_page:
    lda (ptr),y
    clc
    adc candidate_page
    bne .store_high
.word_high:
    ldy #1
.store_high:
    sta (ptr),y
    inx
    inx
    jmp .relocate
.near_var:
    inc pending_near
    stx relocation_cursor
    ldx pending_slot
    lda (ptr),y
    clc
    adc variable_offsets,x
    sta (ptr),y
    lda #>near_vars
    ldx relocation_cursor
    jmp .word_high
.word_inc:
    inc pending_near
    stx relocation_cursor
    ldx pending_slot
    lda (ptr),y
    clc
    adc variable_offsets,x
    sta (ptr),y
    pha
    iny
    lda #>near_vars
    sta (ptr),y
    ldy #5
    pla
    clc
    adc #1
    sta (ptr),y
    iny
    lda #>near_vars
    ldx relocation_cursor
    jmp .store_high
.far_var:
    stx relocation_cursor
    pha
    lda pending_providers
    ora #provider_vars
    sta pending_providers
    ldx pending_slot
    lda (ptr),y
    clc
    adc variable_offsets,x
    pha
    lda ptr
    sec
    sbc #2
    sta aux
    lda ptr+1
    sbc #0
    sta aux+1
    pla
    sta (aux),y
    pla
    and #$0f
    tax
    lda far_var_entries_lo-2,x
    sta (ptr),y
    lda #>far_var_ram
    ldx relocation_cursor
    jmp .word_high

.arithmetic:
    stx relocation_cursor
    tax
    lda arithmetic_lo-rel_multiply,x
    sta (ptr),y
    lda arithmetic_hi-rel_multiply,x
    ldx relocation_cursor
    jmp .word_high

arithmetic_lo: !byte <scalar_multiply,<scalar_divide,<scalar_modulo,<check_routine_stack
arithmetic_hi: !byte >scalar_multiply,>scalar_divide,>scalar_modulo,>check_routine_stack

far_var_entries_lo:            ; indexed by relocation kind low nibble minus two
    !byte <far_var_read,<far_var_write,0,0,<far_var_byte_inc,<far_var_word_inc
.cache:
    lda reload_slot
    bmi +
    ldx pending_slot
    lda pending_providers
    cmp module_providers,x
    bne .provider_mismatch
    lda pending_heap_providers
    cmp module_heap_providers,x
    bne .provider_mismatch
    jmp .activate
.provider_mismatch:
    jmp .cache_error
+   jsr reset_unit_variables
    jsr reset_unit_buffer
    jsr store_cached_object

    ; The name is stable for the lifetime of an occupied slot.
    ldx pending_slot
    lda slot_bits,x
    bit module_slots
    bne .existing_slot
    ora module_slots
    sta module_slots
    inc module_count
    txa
    asl
    asl
    asl
    tax
    ldy #0
.names:
    lda m_unit,y
    sta module_names,x
    iny
    inx
    cpy #8
    bne .names
    ldx pending_slot
    ldy #0
    jmp .commit_slot
.existing_slot:
    ; A body-only replacement keeps the same activated dependency set.
    lda pending_deps
    cmp module_deps,x
    bne .invalidate
    lda pending_providers
    cmp module_providers,x
    bne .invalidate
    lda pending_heap_providers
    cmp module_heap_providers,x
    beq .existing_exports
.invalidate:
    jsr invalidate_runnable
.existing_exports:
    ldy module_export_counts,x
.commit_slot:
    lda pending_deps
    sta module_deps,x
    lda pending_providers
    sta module_providers,x
    lda pending_heap_providers
    sta module_heap_providers,x
    lda pending_extension
    sta module_extensions,x
    lda pending_compact_size
    sta module_compact_size,x
    lda checksum
    sta module_sum,x
    lda checksum+1
    sta module_sum_hi,x
    stx current_slot
    lda m_exports
    ; Existing names and signatures passed check_exports. Gate offsets
    ; come from the candidate object below, so copy only appended records.
    cpy m_exports
    beq .activate
    sta module_export_counts,x
.next_export:
    jsr export_addresses
    sty exports_left
    lda export_record_low,y
    sta .read_name+1
    lda registry_offsets,y
    clc
    adc write_registry+1
    sta write_registry+1
    bcc +
    inc write_registry+2
+   ldy #registry_stride-1
.export_names:
.read_name:
    lda exports,y
write_registry:
    sta $ffff,y
    dey
    bpl .export_names
    ldy exports_left
    iny
    cpy m_exports
    bne .next_export
.activate:
    ldx pending_slot
    jsr install_execution_page
    lda gate_offsets,x
    tax
    lda m_exports
    sta exports_left
    lda #0
    ldy pending_extension
    beq +
    lda m_entry_pages
+   sta entry_page_bits
    ldy #0
.gate:
    lda exports+9,y
    sta gates+1,x
    lsr entry_page_bits
    lda candidate_page
    adc #0
    sta gates+2,x
    inx
    inx
    inx
    tya
    clc
    adc #10
    tay
    dec exports_left
    bne .gate
    clc
    rts

; Each canonical export starts in the metadata page.
!if >(exports+max_exports*10-1) <> >exports { !error "canonical exports cross a page" }
export_record_low:
!for count, 0, max_exports-1 {
    !byte <(exports+count*10)
}
registry_offsets:
!for count, 0, max_exports {
    !byte count*registry_stride
}

; A replacement may append exports. The published prefix is its ABI.
; X is the existing unit slot. Ignore code offsets when comparing signatures.
!zone check_exports
check_exports:
    lda module_export_counts,x
    sta exports_left
    lda registry_lo,x
    sta compare_published+1
    lda registry_hi,x
    sta compare_published+2
    lda m_exports
    cmp exports_left
    bcc .removed
    ldy #0
    ldx #0
.next:
    lda #registry_stride
    sta entry_page_bits
.fields:
compare_published:
    lda $ffff,x
    cmp exports,y
    bne .changed
    iny
    inx
    dec entry_page_bits
    bne .fields
    iny
    dec exports_left
    bne .next
    clc
    rts
.removed:
    lda #export_removed
    sta link_error_reason
    ldx m_exports
    bne .describe
.changed:
    lda #export_name_changed
    ldx entry_page_bits
    cpx #1
    bne +
    lda #export_signature_changed
+   sta link_error_reason
    ; Y is the canonical byte offset. Recover 10 * ordinal.
    tya
    clc
    adc entry_page_bits
    sec
    sbc #registry_stride
    lsr
    and #max_exports-1
    tax
.describe:
    lda reload_slot
    cmp #publish_source
    bne .published_name
    lda export_source_lo,x
    ldy export_source_hi,x
    jsr set_link_source
.published_name:
    lda registry_offsets,x
    clc
    adc compare_published+1
    sta ptr
    lda compare_published+2
    adc #0
    sta ptr+1
    ldy #7
-   lda m_unit,y
    sta expanded_key,y
    lda (ptr),y
    sta expanded_key+8,y
    dey
    bpl -
    lda #<expanded_key
    sta aux
    lda #>expanded_key
    sta aux+1
    jsr describe_link_name
    sec
    rts

; Find a typed export at aux. The name lookup also serves the parser,
; which uses the declared signature to choose a comparison width.
!zone find_export
find_export:
    jsr lookup_export_name
    bcs .done
    cmp (aux),y
    bne .signature
    clc
.done:
    rts
.signature:
    lda #import_signature_mismatch
    sec
    rts

; X is the DLL slot. On success X is the gate index, A the signature
; and Y the signature offset within the import key. Carry signals failure.
lookup_export_name:
    lda module_export_counts,x
    sta exports_left
    lda registry_lo,x
    sec
    sbc #8                       ; compare registry name against aux+8
    sta compare_export+1
    lda registry_hi,x
    sbc #0
    sta compare_export+2
    txa
    asl
    asl
    tax
.next:
    ldy #8
.compare:
compare_export:
    lda $ffff,y
    cpy #16
    beq .matched
    cmp (aux),y
    bne .skip
    iny
    bne .compare
.matched:
    clc
    rts
.skip:
    dec exports_left
    beq .absent
    inx
    lda compare_export+1
    clc
    adc #registry_stride
    sta compare_export+1
    bcc .next
    inc compare_export+2
    jmp .next
.absent:
    lda #import_export_missing
    sec
    rts

export_addresses:
    lda registry_lo,x
    sta read_registry+1
    sta write_registry+1
    lda registry_hi,x
    sta read_registry+2
    sta write_registry+2
    rts
read_registry:
    lda $ffff,y
    rts

; Search module name (eight bytes at aux). found_slot receives the slot.
!zone find_module
find_module:
    ldy #0
    lda (aux),y
    sta module_search_initial
    ldx #0
.slot:
    lda slot_bits,y
    and module_slots
    beq .next
    lda module_search_initial
    cmp module_names,x
    bne .next
    sty found_slot
    inx
    ldy #1
.byte:
    lda (aux),y
    cmp module_names,x
    bne .different
    inx
    iny
    cpy #8
    bne .byte
    clc
    rts
.different:
    txa
    and #$f8
    tax
    ldy found_slot
.next:
    txa
    clc
    adc #8
    tax
    iny
    cpy #max_modules
    bcc .slot
    sec
    rts

; aux addresses an expanded or inline typed import record. A is the
; reason on failure. Procedures and array references require their ABI.
check_import_version:
    ldy #16
    lda (aux),y
    tax
    and #signature_array|signature_pointer
    cmp #signature_pointer
    bne .return_kind
    txa
    and #signature_arity_mask
    beq .bad
    lda #object_pointer_argument
    bne .version
.return_kind:
    txa
    and #boolean_type_flag
    beq .array
    cpx #signature_boolean_setter
    beq .boolean_setter
    txa
    and #signature_type_mask
    cmp #type_byte
    bne .bad
    lda #object_boolean
    bne .version
.boolean_setter:
    lda #object_boolean_state
    bne .version
.array:
    txa
    and #signature_array
    beq .ordinary
    lda #object_array_abi
    bne .version
.ordinary:
    txa
    and #signature_type_mask
    cmp #type_procedure
    bne .supported
    lda #object_procedure
.version:
    cmp magic+2
    bcc .supported
    beq .supported
.bad:
    lda #import_signature_mismatch
    sec
    rts
.supported:
    clc
    rts

link_error:
    lda #err_link
    jmp fail

; Choose spare execution RAM without claiming it. Return its page in A.
!zone allocate_execution_page
allocate_execution_page:
    lda reload_slot
    bmi .fixed
    lda pending_extension
    beq .fixed
    lda active_overlay
    cmp #phase_run
    bne .fixed
    ldx #fixed_execution_pages
.run:
!if hosted {
    cpx #banked_run_flags
    bne +
    lda parser_helpers_bank
    cmp #$ff
    bne +
    ldx #banked_run_flags_end   ; the fallback parser image must stay in RAM
+
}
    lda execution_page_flags,x
    beq .found
    inx
    cpx #execution_pages
    bcc .run
.fixed:
    jsr find_execution_page
!if hosted {
    bcc .found
    ; The otherwise idle statement pair provides an aperture when
    ; the fixed pool is full. Leave a staged disk parent in place.
    ldx #execution_pages-1
    lda execution_page_flags,x
    bne .no_space
    lda library_depth
    cmp #max_modules-1
    bne .found
.no_space:
    sec
    rts
} else {
    bcs .done
}
.found:
    stx candidate_page_index
    lda execution_page_addresses,x
    sta candidate_page
    cmp #>app_high_ram
    bcc +
    ; A cache fetch can overwrite the parser even if validation fails.
    ldy #end_parser_cache_descriptors
    sty flow_fetch_end
+
    clc
.done:
    rts

; A is the destination page. X is nonzero when the object has two pages.
; Copy the first page in full and then the declared tail for extended
; objects. For single-page objects, copy just the declared code.
!zone copy_object_code
copy_object_code:
    sta .store+2
    cpx #0
    beq .single
    jsr copy_object_page
    inc .store+2
    lda #>object_extension
    bne .source
.single:
    ldy m_size
    beq copy_object_page
    lda #>object
.source:
    sta .read+2
    ldy m_size
    beq .done
.next:
    dey
.read:
    lda object,y
.store:
    sta $ff00,y
    cpy #0
    bne .next
.done:
    rts

; Copy four 64-byte blocks in parallel. A selects the destination page.
; The indexed entry takes the source page in X. Clobbers A, X and Y.
!zone copy_object_page
copy_object_page:
    ldx #>object
copy_indexed_page:
    stx .read_first+2
    stx .read_second+2
    stx .read_third+2
    stx .read_fourth+2
    sta .store_first+2
    sta .store_second+2
    sta .store_third+2
    sta .store_fourth+2
    ldy #0
.next:
.read_first:
    lda object,y
.store_first:
    sta $ff00,y
.read_second:
    lda object+$40,y
.store_second:
    sta $ff40,y
.read_third:
    lda object+$80,y
.store_third:
    sta $ff80,y
.read_fourth:
    lda object+$c0,y
.store_fourth:
    sta $ffc0,y
    iny
    cpy #$40
    bne .next
    rts

; A cycle is known to exist. Find the first import that can reach this
; slot. Keep the normal publish path on the single combined closure.
!zone report_dependency_cycle
report_dependency_cycle:
    lda #0
    sta import_cursor
.next:
    ldx import_cursor
    cpx m_imports
    bne +
    jmp link_error
+
    jsr object_import
    jsr find_module
    bcs .skip
    ldx found_slot
    lda slot_bits,x
    jsr dependency_closure
    ldx pending_slot
    and slot_bits,x
    beq .skip
    lda #import_dependency_cycle
    jmp import_link_error
.skip:
    inc import_cursor
    jmp .next

; aux still addresses the validated import record, inline or expanded.
; Save a printable name before the linker restores the caller's zero page.
!zone describe_link_name
import_link_error:
    sta link_error_reason
    jsr describe_link_name
    lda reload_slot
    cmp #publish_source
    bne +
    ldx import_cursor
    lda import_source_lo,x
    ldy import_source_hi,x
    jsr set_link_source
+   jmp link_error

; A/Y hold the low/high bytes of a source position for Ctrl-G and F1.
set_link_source:
    sta error_at
    sta source_error_offset
    sty error_at+1
    sty source_error_offset+1
    lda #1
    sta source_diagnostic
    rts

describe_link_name:
    ldx #0
    ldy #0
    jsr .name
    lda #'.'
    sta link_error_name,x
    inx
    ldy #8
    jsr .name
    lda #0
    sta link_error_name,x
    rts
.name:
    lda (aux),y
    ; State getter and setter keys store flags in the first three bytes.
    cpy #8
    bcc +
    cpy #11
    bcs +
    and #$7f
+   cmp #0
    beq .done
    cmp #'a'
    bcc .check
    cmp #'z'+1
    bcs .unknown
    and #$df
.check:
    cmp #'A'
    bcc .digit
    cmp #'Z'+1
    bcc .put
    cmp #'_'
    beq .put
.digit:
    cmp #'0'
    bcc .unknown
    cmp #'9'+1
    bcc .put
.unknown:
    lda #'?'
.put:
    sta link_error_name,x
    inx
    iny
    tya
    and #7
    bne .name
.done:
    rts

link_error_reason: !byte 0

!source "src/cache.asm"

pending_slot: !byte 0
pending_extension: !byte 0
pending_compact_size: !byte 0
pending_move_to: !byte 0
pending_move_slot: !byte 0
pair_bits: !byte $03,$03,$0c,$0c,$30,$30,$c0,$c0
candidate_page: !byte 0
candidate_page_index: !byte 0
entry_page_bits: !byte 0
reload_slot: !byte $ff
pending_deps: !byte 0
pending_providers: !byte 0
pending_heap_providers: !byte 0
; Counts near-state relocations in this candidate (at most max_packed_relocs).
pending_near: !byte 0
found_slot: !byte 0
module_search_initial: !byte 0
import_cursor: !byte 0
relocation_cursor: !byte 0
relocation_end: !byte 0
module_count: !byte 0
module_slots: !byte 0
; One flag for each single page or extended pair. The table order defines
; which page each pool offers first.
execution_page_addresses:
!for i, 0, single_execution_pages-1 {
    !byte (>module_ram)+i
}
!for i, 0, upper_execution_pairs-1 {
    !byte (>extended_ram)+2*i
}
!for i, 0, run_execution_pairs-1 {
    !byte (>run_dll_end)-2-2*i
}
!for i, 0, parse_helpers_pairs-1 {
    !byte (>parse_helpers_ram)+2*i
}
!for i, 0, banked_run_pairs-1 {
    !byte (>compiler_high_ram)+2*i
}
!for i, 0, high_run_pairs-1 {
    !byte (>app_high_ram)+2*i
}
!for i, 0, upper_run_pairs-parse_helpers_pairs-1 {
    !byte (>parse_helpers_end)+2*i
}
exports_left: !byte 0
registry_lo:
!for i, 0, max_modules-1 {
    !byte <(module_exports+i*max_exports*registry_stride)
}
registry_hi:
!for i, 0, max_modules-1 {
    !byte >(module_exports+i*max_exports*registry_stride)
}
gate_offsets:
!for i, 0, max_modules-1 {
    !byte i*max_exports*3
}
slot_bits: !byte 1,2,4,8,16,32,64,128
gates:
!for i, 0, max_modules*max_exports-1 {
    jmp inactive_gate
}
!if *-gates <> max_modules*max_exports*3 { !error "export gate stride mismatch" }
!if *-gates > $100 { !error "export gate index exceeds one byte" }

; X is the export gate ordinal. Return the address in A/Y.
export_gate_address:
    stx gate_index
    txa
    asl
    adc gate_index               ; 3 * index fits in a byte
    adc #<gates
    ldy #>gates
    bcc +
    iny
+   rts
gate_index: !byte 0
