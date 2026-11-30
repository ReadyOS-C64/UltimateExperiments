; All modal returns pass through here before the shell can change phase.
; Save the entry mapping even when no insertion or deletion acquires RAM.
!zone edit_modal_banked
edit_resume_banked:
    lda #2
edit_screen_banked:
    sta editor_result
    lda $01
    pha
    lda editor_result
    cmp #2
    beq .resume
    jsr edit_screen_start
    jmp .close
.resume:
    jsr resume_editor_screen
.close:
    tay
    lda edit_arena_active
    beq .mapping
    jsr swap_edit_arena
    dec edit_arena_active
.mapping:
    pla
    sta $01
    tya
    rts
