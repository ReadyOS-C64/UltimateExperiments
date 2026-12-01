; Modal source editor. The shell keeps its KERNAL transcript while this
; overlay owns the screen. Edits preserve the contiguous compiler buffer.
!ifdef editor_ide {
    editor_text_start = $0428
    editor_text_rows = 22
} else {
    editor_text_start = $0400
    editor_text_rows = 23
}

!zone edit_screen
edit_screen:
    sta editor_result
edit_screen_start:
    lda #0
    sta viewport_valid
    jsr clear_screen
    ldx #0
    lda $0286                    ; KERNAL current text color
-   sta $d800,x
    sta $d900,x
    sta $da00,x
    cpx #192
    bcs +
    sta $db00,x
+   inx
    bne -
!ifdef editor_ide {
    jsr paint_editor_header
    jsr clear_editor_checkpoints
}
.redraw:
    jsr save_editor_zp
    jsr render_editor
    jsr restore_editor_zp
.key:
!ifdef editor_ide {
editor_ide_input:
}
    jsr $ffe4
    beq .key
    cmp #3
    bne +
    jmp .exit
+
    cmp #key_edit
    bne +
    jmp .exit
+
    cmp #$86
    bne +
    rts                          ; resident shell switches to the Run overlay
+
    cmp #key_run_export          ; Ctrl-F belongs to Find in the editor
    beq .find
    cmp #key_editor_find_next
    bne +
    lda editor_find_length
    beq .find
    bcs .search                  ; CMP set carry for Find Next
.find:
    jsr prompt_editor_find
    bcs .key
.search:
    jsr search_editor
!ifdef editor_ide {
    jsr refresh_editor_caret
    bcs .search_redraw
    jsr paint_result
    jmp .key
.search_redraw:
}
    jmp .redraw
+
!ifdef editor_ide {
    cmp #$01                     ; Keep the highlighted viewport under the menu.
    bne +
    ldx top_offset
    stx desktop_editor_top
    ldx top_offset+1
    stx desktop_editor_top+1
    ldx editor_result
    stx desktop_editor_result
    rts
+
    cmp #$08                     ; Ctrl-H, previous screen
    bne +
    jmp .page_up
+
    cmp #$0a                     ; Ctrl-J, next screen
    bne +
    jmp .page_down
+
}
    jsr find_shell_command
    bcc +
    jmp .action
+
    cmp #$9d                     ; cursor left
!ifdef editor_ide {
    bne +
    jmp .left
+
} else {
    beq .left
}
    cmp #$1d                     ; cursor right
!ifdef editor_ide {
    bne +
    jmp .right
+
} else {
    beq .right
}
    cmp #$91                     ; cursor up
    bne +
    jmp .up
+
    cmp #$11                     ; cursor down
    bne +
    jmp .down
+
    cmp #$13                     ; HOME
    bne +
    jmp .home
+
    cmp #$93                     ; SHIFT-HOME
    bne +
    jmp .end
+   cmp #key_edit_error
    bne +
    jsr cursor_to_diagnostic
    jmp .redraw
+
    cmp #$14
    beq .delete
    cmp #13
    beq .insert
    cmp #32
!ifdef editor_ide {
    bcc .ignore_key
    cmp #$60
    bcc .insert
.ignore_key:
    jmp .key
} else {
    bcc .back_to_key
    cmp #$60
    bcs .back_to_key
}
.insert:
    sta inserted_byte
!ifdef editor_ide {
    lda #1
    jsr remember_editor_change
    lda caret_column
    bne +
    jsr dirty_preceding_wrap
+
}
    jsr save_editor_zp
    jsr insert_byte
    jmp .changed
.delete:
    jsr cursor_left
!ifdef editor_ide {
    bcs .ignore_key
    lda #$ff
    jsr remember_editor_change
    lda caret_column
    bne +
    dec editor_dirty_row
+
} else {
    bcs .back_to_key
}
    jsr save_editor_zp
    jsr delete_byte
.changed:
!ifdef editor_ide {
    jsr restore_editor_zp
    lda editor_previous_length
    cmp edit_length
    beq .back_to_key
    lda editor_result
    beq +
    lda #0
    sta editor_result
    jsr clear_editor_result
+
    jsr refresh_editor_change
    bcs .redraw_after_change
    jmp .key
.redraw_after_change:
    jmp .redraw
} else {
    ; The cached top row stays valid if the edit starts at or after it.
    ; A delete before it leaves the caret there, so render starts over.
    lda #0
    sta editor_result
    jsr restore_editor_zp
    jmp .redraw
}
.left:
    jsr cursor_left
    bcs .back_to_key
    lda caret_column
    bne +
!ifdef editor_ide {
    ldx caret_row
    bne .left_visible
    jsr previous_editor_top
    jsr refresh_editor_scroll_up
    jmp .key
.left_visible:
    jsr toggle_caret
    ldx caret_row
    dex
    jsr set_editor_row_caret
    jmp .key
} else {
    jmp .redraw
}
+
    jsr toggle_caret
    dec caret_column
    jmp .move_caret
.right:
    jsr read_edit_cursor
    cmp #13
    beq .right_row
    ldx caret_column
    cpx #39
    beq .right_row
    jsr cursor_right
    bcs .back_to_key
    jsr toggle_caret
    inc caret_column
.move_caret:
    jsr toggle_caret
    jsr paint_offset
.back_to_key:
    jmp .key
.right_row:
    jsr cursor_right
!ifdef editor_ide {
    bcs .back_to_key
    lda caret_row
    cmp #editor_text_rows-1
    bne .right_visible
    jsr refresh_editor_scroll_down
    jmp .key
.right_visible:
    jsr toggle_caret
    ldx caret_row
    inx
    jsr set_editor_row_caret
    jmp .key
} else {
    bcc .redraw_jump
    jmp .key
}
.up:
    ldx caret_row
    bne .up_visible
!ifdef editor_ide {
    jsr previous_editor_top
    bcs .back_to_key
    ldy top_offset+1
    ldx top_offset
} else {
    ldy top_previous+1
    bmi .back_to_key
    ldx top_previous
}
    lda #$ff
    sta destination_row
    bne .move_to_row
.up_visible:
    dex
    jmp .vertical
.down:
    ldx caret_row
    lda visible_row_hi+1,x
    bmi .back_to_key
    inx
.vertical:
    stx destination_row
    lda visible_row_hi,x
    tay
    lda visible_row_lo,x
    tax
.move_to_row:
    stx edit_cursor
    sty edit_cursor+1
    ldx caret_column
    beq .arrived
.step_column:
    jsr read_edit_cursor
    cmp #13
    beq .arrived
    jsr cursor_right
    bcs .arrived
    dex
    bne .step_column
.arrived:
    lda destination_row
    cmp #editor_text_rows
!ifdef editor_ide {
    bcc .arrived_visible
    bmi .arrived_previous
    jsr refresh_editor_scroll_down
    jmp .key
.arrived_previous:
    jsr refresh_editor_scroll_up
    jmp .key
.arrived_visible:
} else {
    bcs .redraw_jump
}
    stx columns_remaining
    jsr toggle_caret
    lda caret_column
    sec
    sbc columns_remaining
    sta caret_column
    lda destination_row
    sta caret_row
    jsr position_caret
    jmp .move_caret
.redraw_jump:
    jmp .redraw
.home:
    lda #0
    sta edit_cursor
    sta edit_cursor+1
!ifdef editor_ide {
    beq .position
} else {
    beq .redraw_jump
}
.end:
    jsr cursor_to_end
!ifdef editor_ide {
.position:
    jsr refresh_editor_caret
    bcs .redraw_jump
    jmp .key
} else {
    jmp .redraw
}
!ifdef editor_ide {
.page_up:
    lda #editor_text_rows
    sta editor_page_remaining
-
    jsr previous_editor_top
    bcs .page_top
    dec editor_page_remaining
    bne -
    beq .page_top
.page_down:
    lda visible_row_hi+editor_text_rows
    bmi .end
    sta top_offset+1
    lda visible_row_lo+editor_text_rows
    sta top_offset
.page_top:
    lda top_offset+1
    sta edit_cursor+1
    lda top_offset
    sta edit_cursor
    jmp .redraw
}
.exit:
    lda #0
.action:
    pha
    jsr clear_screen
    pla
    rts

resume_editor_run:
    lda #2
    sta editor_result
resume_editor_screen:
!ifdef editor_ide {
    ; Execute or Disk may reuse the viewport and lexical checkpoints.
    jmp edit_screen_start
} else {
!if hosted {
    ; ReadyOS Run can reuse the viewport and row scratch.
    jmp edit_screen_start
} else {
    jsr paint_result
    jmp .key
}
}

!ifdef editor_ide {
resume_editor_menu:
    lda desktop_editor_result
    sta editor_result
    lda desktop_editor_top
    sta top_offset
    lda desktop_editor_top+1
    sta top_offset+1
    lda #1
    sta viewport_valid
    sta editor_menu_rebuild
    jsr clear_editor_checkpoints
    ; Restore the row and lexer state without writing over the cells the
    ; menu just restored. These opcodes share the addressing modes of STA.
    lda #$b1
    sta paint_editor_cell
    lda #$ad
    sta store_editor_color
    jmp .redraw
editor_menu_rebuild: !byte 0
}

clear_screen:
    lda #147
    jmp $ffd2

read_edit_cursor:
    lda edit_cursor+1
    ora #>source
    sta read_caret+2
    ldy edit_cursor
read_caret:
    lda source,y
    rts

cursor_left:
    lda edit_cursor
    bne +
    lda edit_cursor+1
    beq cursor_boundary
    dec edit_cursor+1
+   dec edit_cursor
    clc
    rts

cursor_right:
    lda edit_cursor
    cmp edit_length
    bne +
    lda edit_cursor+1
    cmp edit_length+1
    beq cursor_boundary
+   inc edit_cursor
    bne +
    inc edit_cursor+1
+   clc
    rts
cursor_boundary:
    sec
    rts

save_editor_zp:
    ldx #3
-   lda ptr,x
    sta saved_editor_zp,x
    dex
    bpl -
    rts
restore_editor_zp:
    ldx #3
-   lda saved_editor_zp,x
    sta ptr,x
    dex
    bpl -
    rts

!zone prompt_editor_find
prompt_editor_find:
    jsr clear_editor_result
    ldy #6
    jsr paint_message
    sta find_pending_length      ; paint_message stops at the NUL
.key:
    jsr $ffe4
    beq .key
    cmp #3
    beq .cancel
    ldx find_pending_length
    cmp #13
    beq .commit
    cmp #$14
    beq .delete
    cmp #32
    bcc .key
    cmp #$60
    bcs .key
    cpx #editor_find_capacity
    bcs .key
    sta find_pending_text,x
    inc find_pending_length
    cmp #$40
    bcc .echo
    and #$1f
.echo:
    sta $07cd,x
    jmp .key
.delete:
    dex
    bmi .key
    stx find_pending_length
    lda #32
    bne .echo
.commit:
    cpx #0
    beq .cancel
    stx editor_find_length
    dex
-   lda find_pending_text,x
    sta editor_find_text,x
    dex
    bpl -
    clc
    rts
.cancel:
    jsr paint_result
    sec
    rts

; Carry selects Find Next. The source pointer advances one byte after a
; mismatch, including overlaps, and wraps once. Only a hit moves the caret.
!zone search_editor
search_editor:
    jsr save_editor_zp
    lda edit_cursor
    sta ptr
    lda edit_cursor+1
    ora #>source
    sta ptr+1
    ldy #0
    bcc .first
    lda (ptr),y
    beq .first
    jsr scan_advance
.first:
    jsr .wrap_eof
    lda (ptr),y
    beq .miss
    lda ptr
    sta aux
    lda ptr+1
    sta aux+1
.candidate:
    ldy #0
.match:
    lda (ptr),y
    cmp #'a'
    bcc +
    cmp #'z'+1
    bcs +
    and #$df
+   cmp editor_find_text,y
    bne .advance
    iny
    cpy editor_find_length
    bne .match
    lda ptr
    sta edit_cursor
    lda ptr+1
    eor #>source
    sta edit_cursor+1
    lda #0
    beq .done
.advance:
    ldy #0
    jsr scan_advance
    jsr .wrap_eof
    lda ptr
    cmp aux
    bne .candidate
    lda ptr+1
    cmp aux+1
    bne .candidate
.miss:
    lda #editor_search_miss
.done:
    sta editor_result
    jmp restore_editor_zp
.wrap_eof:
    lda (ptr),y
    bne +
    sty ptr                      ; Y is zero
    lda #>source
    sta ptr+1
+   rts

; Carry the NUL when shifting. These operations do not call the KERNAL while
; the shared zero-page pointers are borrowed.
!zone insert_byte
insert_byte:
    jsr can_grow_source
    bcs .done
insert_source_cpu:
    lda #0
    sta ptr
    lda #1
    sta aux
    lda edit_length+1
    ora #>source
    sta ptr+1
    sta aux+1
    lda edit_cursor+1
    ora #>source
    tax
    ldy edit_length
.copy:
    ; The low byte of aux shifts each indexed write one byte right.
    lda (ptr),y
    sta (aux),y
    cpy edit_cursor
    bne .step
    cpx ptr+1
    beq .write
.step:
    dey
    cpy #$ff
    bne .copy
    dec ptr+1
    dec aux+1
    bne .copy
.write:
insert_source_write:
    lda inserted_byte
    sta (ptr),y
    jsr mark_source_edited
    inc edit_length
    bne +
    inc edit_length+1
+   jsr cursor_right
.done:
    rts

!zone delete_byte
delete_byte:
    lda #0
    sta aux
delete_source_cpu:
    lda #1
    sta ptr
    lda edit_cursor+1
    ora #>source
    sta aux+1
    sta ptr+1
    ldy edit_cursor
.copy:
    lda (ptr),y
    sta (aux),y
    beq .done
    iny
    bne .copy
    inc ptr+1
    inc aux+1
    bne .copy
.done:
delete_source_done:
    lda edit_length
    bne +
    dec edit_length+1
+   dec edit_length
    jmp mark_source_edited

; Locate the caret and visible visual rows. CR and the 40-column wrap
; both end a visual row. Store logical offsets independent of ZP.
!zone render_editor
render_editor:
    lda viewport_valid
    beq .from_start
    lda edit_cursor
    cmp top_offset
    lda edit_cursor+1
    sbc top_offset+1
    bcs .from_viewport
.from_start:
    lda #$ff
    sta top_previous+1
    lda #0
    sta top_offset
    sta top_offset+1
    sta top_previous
    lda #1
    sta viewport_valid
.from_viewport:
    lda top_offset
    sta ptr
    sta row_offset
    lda top_offset+1
    sta row_offset+1
    ora #>source
    sta ptr+1
    lda #0
    sta visual_row
    sta visual_column
!ifdef editor_ide {
    ; Reuse the row table as a ring while finding the new top. The
    ; renderer rebuilds the table in screen order after finding the caret.
    sta screen_row
    lda row_offset
    sta visible_row_lo
    lda row_offset+1
    sta visible_row_hi
}
    ldy #0
.scan:
    lda ptr
    cmp edit_cursor
    bne .advance
    lda ptr+1
    eor #>source
    cmp edit_cursor+1
    beq .located
.advance:
    lda (ptr),y
    cmp #13
    beq .row
    inc visual_column
    lda visual_column
    cmp #40
    beq .row
    jsr scan_advance
    jmp .scan
.row:
!ifndef editor_ide {
    lda row_offset
    sta previous_row
    lda row_offset+1
    sta previous_row+1
}
    jsr scan_advance
    lda ptr
    sta row_offset
    lda ptr+1
    eor #>source
    sta row_offset+1
    lda #0
    sta visual_column
!ifdef editor_ide {
    ldx screen_row
    jsr next_editor_ring_slot
    stx screen_row
    lda row_offset
    sta visible_row_lo,x
    lda row_offset+1
    sta visible_row_hi,x
    lda visual_row
    cmp #editor_text_rows-1
    bne .more_rows
    ; Keep exactly enough preceding rows to show the caret at the bottom.
    jsr next_editor_ring_slot
    lda visible_row_lo,x
    sta top_offset
    lda visible_row_hi,x
    sta top_offset+1
    jmp .scan
.more_rows:
    inc visual_row
    jmp .scan
} else {
    inc visual_row
    lda visual_row
    cmp #editor_text_rows
    bne .scan
    lda #0
    sta visual_row
    lda row_offset
    sta top_offset
    lda row_offset+1
    sta top_offset+1
    lda previous_row
    sta top_previous
    lda previous_row+1
    sta top_previous+1
    jmp .scan
}
.located:
    lda visual_column
    sta caret_column
    lda visual_row
    sta caret_row
!ifdef editor_ide {
    jsr prepare_editor_syntax
} else {
    lda top_offset
    sta ptr
    lda top_offset+1
    ora #>source
    sta ptr+1
}
    lda #<editor_text_start
    sta aux
    lda #>editor_text_start
    sta aux+1
    lda #0
    sta screen_row
    sta screen_col
    sta fill_row
!ifdef editor_ide {
    lda #editor_text_rows
    sta editor_paint_end
    jsr paint_editor_rows
    jmp .draw_footer
paint_editor_rows:
}
    jsr record_visible_row
.paint:
    ldy #0
    lda fill_row
    bne .space
    lda (ptr),y
    beq .eof
    cmp #13
    beq .newline
!ifdef editor_ide {
    pha
    jsr editor_syntax_color
    jsr store_editor_color
    pla
    ldy #0
}
!ifdef editor_ide {
    jsr advance_editor_syntax
} else {
    jsr scan_advance
}
    cmp #'a'
    bcc .screen_code
    cmp #'z'+1
    bcs .screen_code
    and #$df
.screen_code:
    cmp #$40
    bcc .place
    cmp #$60
    bcs .upper_graphic
    and #$1f
    bpl .place
.upper_graphic:
    sec
    sbc #$20
    bpl .place
.newline:
!ifdef editor_ide {
    jsr reset_editor_line_syntax
    jsr advance_editor_syntax
} else {
    jsr scan_advance
}
    inc fill_row
    bne .space
.eof:
    lda #$ff
    sta fill_row
.space:
!ifdef editor_ide {
    lda #editor_plain_color
    jsr store_editor_color
}
    lda #32
.place:
!ifdef editor_ide {
paint_editor_cell:
}
    sta (aux),y
    inc aux
    bne +
    inc aux+1
+   inc screen_col
    lda screen_col
    cmp #40
    bne .paint
    lda #0
    sta screen_col
    inc screen_row
    jsr record_visible_row
    lda #0
    sta fill_row
    lda screen_row
!ifdef editor_ide {
    cmp editor_paint_end
    bne .paint
    rts
} else {
    cmp #editor_text_rows
    bne .paint
}
.draw_footer:
!ifdef editor_ide {
    lda editor_menu_rebuild
    beq +
    lda #0
    sta editor_menu_rebuild
    lda #$91
    sta paint_editor_cell
    lda #$8d
    sta store_editor_color
    jmp position_caret
+
}
    ldx #39
.footer:
    lda editor_footer,x
    sta $0798,x
    dex
    bpl .footer
    jsr paint_result
    jsr position_caret
    jsr toggle_caret
paint_offset:
    lda edit_cursor+1
    ldx #0
    jsr paint_hex
    lda edit_cursor
    jmp paint_hex

position_caret:
    lda #>editor_text_start
    sta caret_read+2
    sta caret_write+2
    lda #<editor_text_start
    ldx caret_row
    beq .set_caret_low
.caret_row_address:
    clc
    adc #40
    bcc +
    inc caret_read+2
    inc caret_write+2
+   dex
    bne .caret_row_address
.set_caret_low:
    sta caret_read+1
    sta caret_write+1
    rts

record_visible_row:
    ldx screen_row
!ifdef editor_ide {
    lda editor_lexer
    sta editor_row_lexer,x
    lda editor_word_color
    sta editor_row_word_color,x
    lda editor_asm_operand
    sta editor_row_operand,x
}
    lda ptr
    sta visible_row_lo,x
    lda ptr+1
    eor #>source
    ldy fill_row
    bpl +
    tya
+   sta visible_row_hi,x
    rts

toggle_caret:
    ldx caret_column
caret_read:
    lda editor_text_start,x
    eor #$80
caret_write:
    sta editor_text_start,x
    rts

paint_hex:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr paint_nibble
    pla
    and #15
paint_nibble:
    tay
    lda editor_hex,y
    sta $07c0,x
    inx
    rts

; ACME maps lowercase source letters to the C64 uppercase screen glyphs.
editor_hex: !scr "0123456789abcdef"

; Paint the status area for both a full redraw and a footer-only update.
!zone paint_editor_result
paint_result:
    jsr clear_editor_result
    ldy editor_result
    beq .done
    cpy #editor_search_miss
    beq paint_message
    lda last_error
    bne .error
    dey
    beq .message
    cpy #2                       ; source update status
    beq .message
    lda run_type
    cmp #type_procedure
    bne .message
    ldy #4
.message:
    jsr paint_message
    lda last_error
    bne paint_hex
    lda editor_result
    cmp #2
    bne .done
    lda run_type
    cmp #type_procedure
    beq .done
    cmp #type_word
    bne +
    lda run_high
    jsr paint_hex
+   lda editor_run_low
    jmp paint_hex
.error:
    ldy #3
    bne .message
.done:
    rts

clear_editor_result:
    ldx #35
    lda #32
-   sta $07c4,x
    dex
    bpl -
    rts

paint_message:
    ldx #8
    lda result_start,y
    tay
-   lda result_labels,y
    beq +
    sta $07c0,x
    inx
    iny
    bne -
+   rts

editor_search_miss = 5           ; also the index of its footer label
result_start: !byte result_built-result_labels,result_value-result_labels
    !byte result_saved-result_labels,result_error-result_labels,result_completed-result_labels
    !byte result_not_found-result_labels,result_find-result_labels
result_labels:
result_built: !scr "built",0
result_value: !scr "result $",0
result_saved: !scr "source saved",0
result_completed: !scr "completed",0
result_error: !scr "error $",0
result_not_found: !scr "not found",0
result_find: !scr "find ",0

scan_advance:
    inc ptr
    bne +
    inc ptr+1
+   rts

saved_editor_zp = phase_scratch
inserted_byte = saved_editor_zp+4
top_offset = inserted_byte+1
top_previous = top_offset+2
viewport_valid = top_previous+2
editor_result = viewport_valid+1
editor_run_low = editor_result+1
row_offset = editor_run_low+1
previous_row = row_offset+2
destination_row = previous_row+2
columns_remaining = destination_row+1
visual_column = columns_remaining+1
visual_row = visual_column+1
caret_column = visual_row+1
caret_row = caret_column+1
screen_row = caret_row+1
screen_col = screen_row+1
fill_row = screen_col+1
editor_scratch_end = fill_row+1
; The 24th offset is the first row beyond the viewport. A negative high
; byte marks rows after EOF. This scratch belongs to the modal editor.
visible_row_lo = load_stage
visible_row_hi = visible_row_lo+24
find_pending_text = visible_row_hi+24
find_pending_length = find_pending_text+editor_find_capacity
!ifdef editor_ide {
editor_footer: !scr "cursors move  ^h/^j page  stop returns  "
!if *-editor_footer <> 40 { !error "editor footer width differs from screen" }
!source "src/editide.asm"
!source "src/editidestyle.asm"
} else {
editor_footer: !scr "cursors move  del erases  stop returns  "
!if *-editor_footer <> 40 { !error "editor footer width differs from screen" }
}
