; Only the backed modal editor uses these entry points. Hold the loan
; across keystrokes and return it before the resident shell resumes.
edit_insert_borrowed:
    jsr can_grow_source
    bcs .full
    jsr acquire_edit_arena
    jmp edit_insert_reu
.full:
    rts

edit_delete_borrowed:
    jsr acquire_edit_arena
    jmp edit_delete_reu

!zone acquire_edit_arena
acquire_edit_arena:
    lda edit_arena_active
    bne .done
    lda $01
    and #$fe
    sta $01
    jsr swap_edit_arena
    inc edit_arena_active
.done:
    rts

; With BASIC banked out, SWAP exchanges the underlying RAM and REU.
; The same transfer gives Run and publication their live data back.
swap_edit_arena:
    lda #>array_arena_bytes
    bne swap_array_pages

swap_parse_arena:
    ; One code page followed by the populated source extension.
    lda edit_length+1
    sec
    sbc #source_cpu_pages-2
swap_array_pages:
    pha
    lda #>edit_arena_reu
    jsr source_reu_setup
!if hosted = 0 {
    inc dma_reu+2
}
    lda #>array_upper_ram
    sta dma_c64+1
    pla
    sta dma_len+1
    lda #$92
    jmp dma

edit_arena_active: !byte 0
