; Run after resetting the Emit cursor, metadata and relocation table.
; Return Y at the first generated instruction. An empty catalog keeps
; the old entry cursor and object ABI. The catalog itself starts at 4.
!zone emit_catalog_prefix
emit_catalog_prefix:
    jsr emit_pointer_catalog
    bcs .done
    beq .done
    sta object+pointer_catalog_prefix_offset
    adc #pointer_catalog_records_offset
    tay
    sta object+1
    lda #$4c
    sta object
    lda #0
    sta object+2
    ldx assembly_source
    beq .pascal
    ; In final Emit the ABI reuses the entries from layout. Route calls
    ; to the first body through the canonical JMP, just like exports.
    sta abi_entry_lo
    sty scratch_offset
!ifdef asm_value_catalog_fixup {
    jsr asm_value_catalog_fixup
    jmp .marked
    ; Preserve the start of the adjoining saved-result checkout.
    !fill 6,0
} else {
    lda #1
    sta asm_pending_relocations
    ldx #rel_image_word
    stx asm_pending_relocations+1
    bne .marked
}
.pascal:
    lda #1
    sta reloc_work
    ; This relocation already contains its final canonical offset.
    ; The Pascal branch fixup pass only rewrites rel_jump records.
    ldx #rel_image_word
    stx reloc_work+1
.marked:
    sta m_relocs
    lda #pointer_catalog_marker   ; no exports have been emitted yet
    sta m_entry_pages
    lda #object_image_relocation
    jsr require_control_version
    clc
.done:
    rts
