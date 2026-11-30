; Defer using the canonical relocation lane until the last pass has
; finished reading declarations. The parser's names and counts alias it.
asm_pending_relocations = declaration_names-2*max_packed_relocs
!if asm_label_hi+asm_max_labels > asm_pending_relocations { !error "assembler labels overlap pending relocations" }

!zone asm_record_fixup
asm_record_fixup:
    lda asm_pass
    beq .done
    lda asm_fixup
    beq .done
    ldx m_relocs
    cpx #max_packed_relocs
    bcc +
    jmp emit_limit
+
    lda code_page
    beq +
    lda #rel_second_page
+   ora asm_fixup
    pha
    txa
    asl
    tax
    lda scratch_offset
    sta asm_pending_relocations,x
    pla
    sta asm_pending_relocations+1,x
    inc m_relocs
.done:
    rts

!zone asm_finish_relocations
asm_finish_relocations:
    lda m_relocs
    beq .done
    asl
    tax
-   dex
    lda asm_pending_relocations,x
    sta reloc_work,x
    cpx #0
    bne -
    lda #object_image_relocation
    jmp require_control_version
.done:
    rts
