; The C64 keyboard supplies upper case PETSCII for ordinary letters.
; Buffer is NUL-terminated and can contain multiple input lines.
!zone editor_overlay
!ifdef editor_ide {
    cmp #$01
    bne +
    jmp resume_editor_menu
+
}
    cmp #$86
    bne +
    jmp resume_editor_run
+
    cmp #0
    bne +
    jsr cursor_to_diagnostic
    lda #1
    jmp edit_screen
+
    cmp #key_update_source
    bne +
    lda #3
    jmp edit_screen
+
    cmp #key_edit
    bne +
    lda #0
    jmp edit_screen
+   cmp #key_edit_error
    bne +
    jsr cursor_to_diagnostic
    lda #0
    jmp edit_screen
+
    cmp #$14                     ; delete
    beq .delete
    cmp #13
    beq .append
    cmp #32
    bcc .idle
    cmp #$60
    bcs .idle
.append:
    pha
    jsr can_grow_source
    bcs .full
    pla
    pha
    jsr editor_store
    inc edit_length
    bne .finish_change
    inc edit_length+1
.finish_change:
    lda #0
    jsr editor_store
    jsr cursor_to_end
    jsr mark_source_edited
    pla
    jsr $ffd2
.idle:
    lda #0
    rts
.full:
    pla
    bcs .idle                    ; can_grow_source returned carry set
.delete:
    lda edit_length
    bne +
    lda edit_length+1
    beq .idle
    dec edit_length+1
+   dec edit_length
    lda #$14
    pha
    bne .finish_change

cursor_to_end:
    lda edit_length
    sta edit_cursor
    lda edit_length+1
    sta edit_cursor+1
    rts

; Parser offsets are relative to source. Clamp an EOF error to the NUL.
cursor_to_diagnostic:
    lda source_diagnostic
    beq .done
    lda edit_length
    cmp source_error_offset
    lda edit_length+1
    sbc source_error_offset+1
    bcc cursor_to_end
    lda source_error_offset
    sta edit_cursor
    lda source_error_offset+1
    sta edit_cursor+1
.done:
    rts

mark_source_edited:
    lda #0
    sta source_diagnostic
    lda #1
    sta source_changed
    rts

!zone can_grow_source
can_grow_source:
    lda edit_length
    cmp #$ff
    bne .done
    lda edit_length+1
    cmp source_limit_page
    bcs .done
    cmp #>source_cpu_limit
    bne .space
    ; Claim the entire extension at the first crossing. Later keystrokes
    ; can grow anywhere within it until Edit yields ownership.
    jsr park_source_pairs
.space:
    clc
.done:
    rts

!zone editor_store
editor_store:
    pha
    lda edit_length+1
    clc
    adc #>source
    sta .write+2
    ldx edit_length
    pla
.write:
    sta source,x
    rts

!source "src/editscreen.asm"
