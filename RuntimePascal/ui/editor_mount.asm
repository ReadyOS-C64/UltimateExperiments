!source "src/desktop_companion.inc"

; First entry of the Edit phase. Move the reader outside the replacement
; range before fetching the host-linked editor into $4000.
desktop_edit_reader = $5500
editor_run_low = phase_scratch+11
editor_scratch_end = phase_scratch+12 ; actual editor checks its own workspace
!if window+desktop_editor_size > load_stage { !error "Desktop editor overlaps its row workspace" }

!zone desktop_editor_mount
    pha
    ldx #0
.relocate:
    lda desktop_edit_reader_seed,x
    sta desktop_edit_reader,x
    inx
    cpx #desktop_edit_reader_end-desktop_edit_reader
    bne .relocate
    jmp desktop_edit_reader

desktop_edit_reader_seed:
!pseudopc desktop_edit_reader {
    pla
    sta .action
    jsr host_source_drive
    +desktop_read_companion window, desktop_editor_size, desktop_editor_sum, .filename, .filename_end, 12, .ready, .unavailable
.ready:
    lda .action
    jmp window
.unavailable:
    lda #$ff
    sta active_overlay
    ldx #<.error
    ldy #>.error
    jsr say
    lda #0
    rts
.filename:
!if hosted {
    !text "RPEDITH,S,R"
} else {
    !text "RPEDIT,S,R"
}
.filename_end:
.error: !text 13,"EDITOR UNAVAILABLE",13,0
.action: !byte 0
desktop_edit_reader_end:
}
!if desktop_edit_reader_end-desktop_edit_reader > $ff { !error "Editor loader grew past one page" }
