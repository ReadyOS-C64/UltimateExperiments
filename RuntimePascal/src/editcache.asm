; Cold-only installer. Edit's code and the REU half of its arena are
; prepared in disk staging before any DLL owns the aggregate pages.
!macro patch_edit_entry .entry, .replacement {
    lda #$4c
    sta editor_boot_stage+.entry-window
    lda #<.replacement
    sta editor_boot_stage+.entry-window+1
    lda #>.replacement
    sta editor_boot_stage+.entry-window+2
}

seed_editor_cache:
    ; Boot has already sent the common seed to REU. Decode Edit from
    ; the launch image and change only its temporary destination.
    lda #<boot_stream
    sta dma_c64
    lda #>boot_stream
    sta dma_c64+1
    lda #<editor_boot_stage
    sta boot_stream
    lda #>editor_boot_stage
    sta boot_stream+1
    jsr unpack_staged_block
    +patch_edit_entry edit_screen, edit_screen_banked
    +patch_edit_entry resume_editor_run, edit_resume_banked
    +patch_edit_entry insert_byte, edit_insert_borrowed
    +patch_edit_entry delete_byte, edit_delete_borrowed
    ldx #phase_edit
    jsr overlay_cache_descriptor
    lda #>editor_boot_stage
    sta dma_c64+1
    lda #$90
    jsr dma
    lda #1
    sta edit_cached

    lda #>edit_arena_reu
    jsr source_reu_setup
!if hosted = 0 {
    inc dma_reu+2
}
    lda #>editor_arena_stage
    sta dma_c64+1
    lda #editor_arena_size
    sta dma_len
    lda #$90
    jmp dma
