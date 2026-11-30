; The linker has already validated the catalog and published its bit.
; Read the catalog from the owner's current execution page. Its first
; byte follows the three-byte JMP at offset zero.

; A/X is the normalized arena offset, Y is the width, and
; wide_array_slot is the checked owner. The index is in pointer_subscript.
!zone index_pointer_for_owner
index_pointer_for_owner:
    sta pointer_origin
    stx pointer_origin+1
    sty pointer_kind
    ldx wide_array_slot
    cpx #max_modules
    bcs .bad
    lda module_heap_providers,x
    and #pointer_catalog_provider
    beq .bad
    lda module_pages,x
    beq .bad
    sta pointer_catalog_source+1
    lda #pointer_catalog_prefix_offset
    sta pointer_catalog_source
    ldy #0
    lda (pointer_catalog_source),y
    cmp #pointer_catalog_max_bytes+1
    bcs .bad
    sta pointer_catalog_size
    inc pointer_catalog_source
    ldy pointer_kind
    ; The owning gate normalized the handle page and selected byte or word.
    jmp index_saved_array_pointer
.bad:
    lda #0
    tax
    sec
    rts
