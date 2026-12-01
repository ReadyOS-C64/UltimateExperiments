; Emit one parsed Pascal unit into the wide linker's owned REU image.
; Call after the normal Parse phase, with BASIC ROM banked out. The first
; Emit pass determines body entries and the data layout. The second writes
; final code and initialized data without a canonical DLL intermediate.
rp_wide_pascal_err_provider = $40

!macro rp_wide_pascal_redirect .address, .target {
    lda #$4c
    sta .address
    lda #<.target
    sta .address+1
    lda #>.target
    sta .address+2
}

!zone rp_wide_pascal
rp_wide_pascal_emit:
    php
    cld
    lda #0
    sta .reserved
    sta .patched
    sta .stage_runtime
    ldx rp_wide_count
    bne +
    sta rp_wide_reference_count
+
    lda rp_wide_reference_count
    sta .first_reference
    jsr .compile
    sta .result
    beq .done
    lda .first_reference
    sta rp_wide_reference_count
    lda .stage_runtime
    beq +
    lda #0
    sta rp_wide_runtime
    sta rp_wide_runtime+1
+
    lda .reserved
    beq .done
    dec rp_wide_count
    lda rp_wide_offset+1
    sta rp_wide_size+1
.done:
    lda .patched
    beq +
    ldy #2
-   lda .saved_branch,y
    sta emit_branch,y
    lda .saved_relax,y
    sta relax_branches,y
    dey
    bpl -
    lda .saved_paged
    sta finish_paged_body
+
    lda #$ff
    sta active_overlay          ; reload the unmodified compiler when needed
    plp
    lda .result
    cmp #1
    rts

.compile:
    lda assembly_source
    ora array_init_present
    bne .unsupported
    lda rp_wide_size
    bne .limit_error
    lda #>rp_image_max_size
    sec
    sbc rp_wide_size+1
    bcc .limit_error
    sta .limit
    lda rp_wide_size+1
    clc
    adc #>rp_image_start
    sta .base_page
    ldx #7
-   lda m_unit,x
    sta rp_wide_query_module,x
    dex
    bpl -
    jsr rp_wide_find_module
    bcs .overlay
    lda #err_syntax
    rts
.unsupported:
    lda #rp_wide_pascal_err_provider
    rts
.limit_error:
    lda #err_limit
    rts
.overlay:
    lda active_overlay
    cmp #phase_emit
    beq .mount
    lda #phase_emit
    jsr overlay_load
    bcc .mount
    lda #err_reu
    rts
.mount:
    ldy #2
-   lda emit_branch,y
    sta .saved_branch,y
    lda relax_branches,y
    sta .saved_relax,y
    dey
    bpl -
    lda finish_paged_body
    sta .saved_paged
    inc .patched
    +rp_wide_pascal_redirect put, .put
    +rp_wide_pascal_redirect record_operand, .record
    +rp_wide_pascal_redirect emit_branch, .long_branch
    +rp_wide_pascal_redirect emit_body_statements, .begin_statements
    +rp_wide_pascal_redirect next_body, .finish_body
    +rp_wide_pascal_redirect finalize_candidate, .end_pass
    lda #$60                    ; each wide body patches its own branches
    sta finish_paged_body
    lda #$18
    sta relax_branches
    lda #$60
    sta relax_branches+1

    lda #0
    sta .writing
    sta .operand_bytes
    sta .needs_runtime
    jsr window
    bcs .failed
    sty .state_offset
    lda code_page
    sta .state_offset+1
    tya
    clc
    adc #state_width
    sta .scratch_offset
    lda code_page
    adc #0
    sta .scratch_offset+1
    lda .scratch_offset
    clc
    adc #2
    tay
    lda .scratch_offset+1
    adc #0
    bcs .image_error
    ldx .needs_runtime
    beq .round
    ldx rp_wide_runtime+1
    bne .round
    ; The runtime goes immediately after this module's two scratch bytes.
    ; It may cross a page, and later modules address the same copy.
    inc .stage_runtime
    sty rp_wide_runtime
    pha
    clc
    adc .base_page
    sta rp_wide_runtime+1
    tya
    clc
    adc #rp_wide_runtime_size
    tay
    pla
    adc #0
    bcs .image_error
.round:
    ; If the exclusive end has a remainder, round up to a whole page.
    tax
    cpy #0
    beq +
    inx
+   stx rp_wide_length+1
    lda #0
    sta rp_wide_length
    jsr rp_wide_add
    bcs .image_error
    sta .slot
    inc .reserved
    inc .writing
    jsr window
    bcs .failed
    cpy .state_offset
    bne .changed
    lda code_page
    cmp .state_offset+1
    bne .changed
    jsr .append_data
    bcs .failed
    jmp .publish_symbols
.failed:
    rts
.changed:
    lda #err_syntax
    rts
.image_error:
    lda #err_limit
    rts

; Return the cursor saved before canonical metadata selection used Y.
.end_pass:
    ldy scratch_offset
    ldx emit_sp
    txs
    lda #0
    clc
    rts

.append_data:
    ; Reuse Emit's abort convention for DMA and extent errors while
    ; appending the initialized scalar area and two expression bytes.
    tsx
    stx emit_sp
    ldx #0
.initial:
    lda has_initializer
    beq +
    lda initial_work,x
+   jsr .put
    inx
    cpx #state_width
    bcc .initial
    lda #0
    jsr .put
    jsr .put
    lda .stage_runtime
    beq .finish_data
    ldx #0
.copy_runtime:
    lda rp_wide_runtime_start,x
    jsr .put
    inx
    cpx #rp_wide_runtime_size
    bcc .copy_runtime
.finish_data:
    tya
    beq .data_done
    lda #0
.padding:
    jsr .put
    cpy #0
    bne .padding
.data_done:
    lda #0
    clc
    rts

.publish_symbols:
    ldx .slot
    lda #0
    sta rp_wide_export_counts,x
    txa
    asl
    asl
    asl
    tax
    ldy #0
-   lda m_unit,y
    sta rp_wide_module_names,x
    inx
    iny
    cpy #8
    bcc -
    lda .slot
    sta rp_wide_query_slot
    lda #0
    sta .ordinal
    sta .export_offset
.publish_next:
    ldx .ordinal
    cpx m_exports
    beq .published
    lda body_entries,x
    sta rp_wide_symbol
    lda body_entry_pages,x
    sta rp_wide_symbol+1
    ldy .export_offset
    ldx #0
-   lda exports,y
    sta rp_wide_query_symbol,x
    iny
    inx
    cpx #8
    bcc -
    lda exports,y
    jsr .scalar_signature
    bcs .next_export
    jsr rp_wide_save_typed_export
    bcs .failed_publish
.next_export:
    inc .ordinal
    lda .export_offset
    clc
    adc #10
    sta .export_offset
    bne .publish_next
.published:
    lda #0
.failed_publish:
    rts

; Use the stock long-branch encodings. Keep the operand's full offset in
; the two existing branch lanes until this body's addresses are known.
.long_branch:
    ldx emit_stmt
    lda #$80
    sta branch_mode,x
    jmp emit_branch+3
.begin_statements:
    tya
    pha
    lda body_stmt_end,x
    sta .branch_end
    lda body_stmts,x
    tay
    lda #$ff
-   cpy .branch_end
    beq +
    sta branch_mode,y
    iny
    bne -
+   pla
    tay
    lda body_stmt_end,x
    jmp emit_body_statements+3
.finish_body:
    lda .writing
    beq .next_body
    ldx body_index
    lda body_marks,x
    beq .next_body
    lda state_bodies,x
    bne .next_body
    tya
    pha
    lda body_stmt_end,x
    sta .branch_end
    lda body_stmts,x
    tax
.jump_site:
    cpx .branch_end
    beq .branches_done
    lda branch_mode,x
    cmp #$ff
    beq .next_site
    stx .branch_index
    sta .patch_page
    lda branch_end,x
    sta .patch_byte
    lda branch_target,x
    tax
    jsr branch_destination
    clc
    adc .base_page
    pha
    tya
    jsr .write_patch
    inc .patch_byte
    bne +
    inc .patch_page
+   pla
    jsr .write_patch
    ldx .branch_index
.next_site:
    inx
    bne .jump_site
.branches_done:
    pla
    tay
.next_body:
    inc body_index
    jmp next_body+3
.write_patch:
    ldx .patch_page
    cpx code_page
    bne .flushed
    ldx .patch_byte
    sta rp_image_buffer,x
    rts
.flushed:
    sta rp_wide_metadata
    lda .patch_byte
    sta rp_wide_metadata_offset
    lda .patch_page
    clc
    adc rp_wide_offset+1
    sta rp_wide_metadata_offset+1
    ldy #1
    jsr rp_wide_metadata_write
    bcc .patch_done
    jmp .dma_error
.patch_done:
    rts

.record:
    cmp #rel_jump
    beq .jump
    cmp #rel_word_inc
    beq .long_operand
    cmp #rel_near_var
    beq .ordinary
    cmp #rel_local_call
    beq .ordinary
    cmp #0
    beq .ordinary
    cmp #rel_multiply
    bcc .import
    cmp #rel_stack_guard+1
    bcs .bad_relocation
    sta .needs_runtime
.ordinary:
    sta .operand_kind
    lda #2
    bne .set_operand
.long_operand:
    sta .operand_kind
    lda #7
.set_operand:
    sta .operand_span
    lda .writing
    beq .recorded
    lda .operand_span
    sta .operand_bytes
.recorded:
    rts
.jump:
    lda .writing
    beq .recorded
    ldx emit_stmt
    tya
    sta branch_end,x
    lda code_page
    sta branch_mode,x
    rts
.bad_relocation:
    lda #rp_wide_pascal_err_provider
    jmp abort_emit
.import:
    cmp #max_imports+1
    bcs .bad_relocation
    stx .saved_x
    ldx .writing
    bne .import_reference
    ldx .saved_x
    rts

; The normal emitter writes the two placeholder bytes after this hook.
.import_reference:
    sty rp_wide_operand
    tax
    lda code_page
    sta rp_wide_operand+1
    ; The 1-based import ID selects a 17-byte key in the Emit table.
    lda #0
    dex
    beq .key_offset
    clc
-   adc #17
    dex
    bne -
.key_offset:
    tay
    ldx #0
-   lda emitter_imports,y
    sta rp_wide_query_module,x
    lda emitter_imports+8,y
    sta rp_wide_query_symbol,x
    iny
    inx
    cpx #8
    bne -
    lda emitter_imports+8,y
    jsr .scalar_signature
    bcs .bad_relocation
    sta rp_wide_reference_signature
    stx rp_wide_reference_signature+1
    ldx .slot
    lda #rp_wide_word
    jsr rp_wide_save_typed_reference
    bcs .recipe_error
    ldx .saved_x
    ldy rp_wide_operand
    rts
.recipe_error:
    cmp #rp_wide_err_dma
    bne +
    jmp .dma_error
+
    jmp emit_limit

; Normalize both compiler encodings to the typed descriptor. Legacy
; scalar arguments occupy word slots. Typed scalar kinds retain their
; word, byte or Boolean identity; references require runtime providers.
.scalar_signature:
    tay
    and #signature_type_mask
    beq .typed_signature
    tya
    jsr typed_signature_legacy
    bcs .signature_done
    jmp .check_descriptor
.typed_signature:
    tya
    beq .unsupported_signature
    jsr compile_gate_descriptor
.check_descriptor:
    tay
    and #$0f
    cmp #typed_argument_boolean+1
    bcs .signature_done
    tya
    lsr
    lsr
    lsr
    lsr
    cmp #typed_argument_boolean+1
    bcs .signature_done
    txa
    and #$0f
    cmp #typed_argument_boolean+1
    bcs .signature_done
    cpx #$10
    bcc .unsupported_signature
    cpx #typed_result_limit*16
    tya
.signature_done:
    rts
.unsupported_signature:
    sec
    rts

.put:
    php
    pha
    lda code_page
    cmp .limit
    bcc .inside
    jmp emit_limit
.inside:
    lda .writing
    beq .advance
    lda .operand_bytes
    beq .original
    dec .operand_bytes
    cmp .operand_span
    beq .relocate_low
    cmp #6
    beq .high
    cmp #2
    beq .increment_address
    cmp #1
    beq .high
.original:
    pla
    pha
    jmp .store
.relocate_low:
    pla
    pha
    jsr .address
    lda .address_low
    jmp .store
.increment_address:
    inc .address_low
    bne +
    inc .address_high
+   lda .address_low
    jmp .store
.high:
    lda .address_high
.store:
    sta rp_image_buffer,y
.advance:
    iny
    bne .put_done
    lda .writing
    beq .new_page
    txa
    pha
    php
    sei
    lda #0
    sta $df04
    sta rp_image_chunk
    lda code_page
    clc
    adc rp_wide_offset+1
    sta $df05
    lda rp_wide_bank
    sta $df06
    lda #$90
    jsr rp_image_dma
    plp
    cmp #0
    bne .dma_error
    pla
    tax
    ldy #0
.new_page:
    inc code_page
.put_done:
    pla
    plp
    rts
.dma_error:
    lda #err_reu
    jmp abort_emit

.address:
    sta .operand_argument
    lda .operand_kind
    beq .scratch
    cmp #rel_local_call
    beq .body_address
    cmp #rel_multiply
    bcs .provider_address
    lda .operand_argument
    clc
    adc .state_offset
    sta .address_low
    lda .state_offset+1
    adc #0
    jmp .absolute_page
.scratch:
    lda .operand_argument
    clc
    adc .scratch_offset
    sta .address_low
    lda .scratch_offset+1
    adc #0
    jmp .absolute_page
.body_address:
    stx .saved_x
    ldx .operand_argument
    lda body_entries,x
    sta .address_low
    lda body_entry_pages,x
    ldx .saved_x
.absolute_page:
    clc
    adc .base_page
    sta .address_high
    rts
.provider_address:
    stx .saved_x
    tax
    lda .provider_entries-rel_multiply,x
    clc
    adc rp_wide_runtime
    sta .address_low
    lda rp_wide_runtime+1
    adc #0
    sta .address_high
    ldx .saved_x
    rts

.provider_entries:
    !byte rp_wide_multiply-rp_wide_runtime_start, rp_wide_divide-rp_wide_runtime_start
    !byte rp_wide_modulo-rp_wide_runtime_start, rp_wide_stack_guard-rp_wide_runtime_start

.writing: !byte 0
.needs_runtime: !byte 0
.stage_runtime: !byte 0
.result: !byte 0
.reserved: !byte 0
.first_reference: !byte 0
.patched: !byte 0
.saved_branch: !fill 3,0
.saved_relax: !fill 3,0
.saved_paged: !byte 0
.limit: !byte 0
.base_page: !byte 0
.slot: !byte 0
.state_offset: !word 0
.scratch_offset: !word 0
.branch_end: !byte 0
.branch_index: !byte 0
.patch_page: !byte 0
.patch_byte: !byte 0
.ordinal: !byte 0
.export_offset: !byte 0
.operand_kind: !byte 0
.operand_span: !byte 0
.operand_bytes: !byte 0
.operand_argument: !byte 0
.address_low: !byte 0
.address_high: !byte 0
.saved_x: !byte 0

!source "appimage/rp_wide_runtime.asm"
