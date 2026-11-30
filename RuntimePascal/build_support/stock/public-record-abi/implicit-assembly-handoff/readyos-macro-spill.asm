; Macro expansion has returned from the Pascal Emit entry. The graph
; and typed Assembly writers have yet to mount in this workspace.
macro_spill_first = window
macro_spill_second = window+$800
macro_spill_first_pages = 4
macro_spill_second_pages = 3
macro_spill_pages = macro_spill_first_pages+macro_spill_second_pages
macro_owned_end = asm_macro_text_reu+asm_macro_text_bytes
!if asm_macro_text_reu+asm_macro_text_bytes-host_parse_reu <> macro_spill_pages*$100 {
    !error "macro expansion loan does not cover the protected REU pages"
}
; The owned bank's first two Pascal routine archives are idle during
; native assembly. The first four pages below them contain Parse code.
!if host_parse_reu < body_archive_reu | macro_owned_end > body_archive_reu+2*body_archive_stride {
    !error "macro expansion exceeds the first two Pascal archives"
}
!if record_pointer_archive_slot < 3 | macro_owned_end > owned_record_stock_reu {
    !error "the native expansion loan overlaps moved archives or Record stock"
}

!zone spill_macro_page
spill_macro_page:
    pha
    ldy #>emitter_imports
    jsr macro_text_page_dma
    pla
    bcs .spill
    lda #$90
    jmp dma
.spill:
    sbc #(>host_parse_reu)-(>macro_spill_first)
    cmp #>(macro_spill_first+macro_spill_first_pages*$100)
    bcc .copy
    adc #(>macro_spill_second)-(>macro_spill_first)-macro_spill_first_pages-1
.copy:
    sta .destination+2
    ldy #0
-   lda emitter_imports,y
.destination:
    sta macro_spill_first,y
    iny
    bne -
    rts
