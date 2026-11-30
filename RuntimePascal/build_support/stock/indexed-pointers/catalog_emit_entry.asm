; Emit starts code after the catalog and keeps the first exported routine
; at the canonical entry zero, whose JMP skips the catalog.
pointer_catalog_work = emit_catalog_scratch
pointer_catalog_emitter_only = 1
emit_catalog_fixed_destination = 1

emit_catalog_begin:
!ifdef emit_catalog_prefix_only {
    lda #>object
}
    sta put_byte+2
    jsr emit_catalog_prefix
    bcc +
    jmp emit_limit
+   rts

!ifndef emit_catalog_prefix_only {
emit_catalog_body_entry:
    txa
    beq +
    tya
+   sta body_entries,x
    rts

emit_catalog_export_entry:
    txa
    beq +
    tya
+   sta exports+9,x
    rts
}

!source "catalog.asm"
!if pointer_catalog_records_offset+pointer_catalog_max_bytes > $40 { !error "catalog overlaps its Emit worker" }
!source "emitter.asm"
!source "emit_catalog_prefix.asm"
emit_catalog_scratch: !fill pointer_catalog_work_bytes,0
