; Optional IDE screen helpers. The default packed editor has a fixed slot.
!zone edit_ide

editor_page_remaining = find_pending_length+1
editor_previous_span = editor_page_remaining+1

paint_editor_header:
    ldx #39
.paint:
    lda editor_header,x
    ora #$80
    sta $0400,x
    lda #3                       ; cyan title strip
    sta $d800,x
    dex
    bpl .paint
    rts

editor_header:
    !scr " runtime pascal             ctrl-a menu "
!if *-editor_header <> 40 { !error "editor header width differs from screen" }

next_editor_ring_slot:
    inx
    cpx #editor_text_rows
    bcc +
    ldx #0
+   rts

; Set the viewport to the preceding visual row, preserving the cursor.
; A wrap uses 40 bytes. A physical newline requires scanning only the
; preceding logical line to account for any partial wrap at its end.
previous_editor_top:
    jsr save_editor_zp
    lda top_offset
    sta ptr
    lda top_offset+1
    ora #>source
    sta ptr+1
    ldy #0
    jsr .retreat
    bcs .restore
    lda (ptr),y
    ldx #39
    cmp #13
    bne .subtract
    ldx #0
.line:
    jsr .retreat
    bcs .subtract
    lda (ptr),y
    cmp #13
    beq .subtract
    inx
    cpx #40
    bcc .line
    ldx #0
    beq .line
.subtract:
    inx
    stx editor_previous_span
    lda top_offset
    sec
    sbc editor_previous_span
    sta top_offset
    lda top_offset+1
    sbc #0
    sta top_offset+1
    clc
.restore:
    jmp restore_editor_zp
.retreat:
    lda ptr
    bne .byte
    lda ptr+1
    cmp #>source
    beq .start
    dec ptr+1
.byte:
    dec ptr
    clc
    rts
.start:
    sec
    rts

; The live row table includes an off-screen lookahead row. Move it and
; the screen cells together. Recolor only the newly exposed edge.
editor_row_lexer = editor_keyword_left+1
editor_row_word_color = editor_row_lexer+editor_text_rows+1
editor_row_operand = editor_row_word_color+editor_text_rows+1
editor_paint_end = editor_row_operand+editor_text_rows+1
editor_dirty_row = editor_paint_end+1
editor_change_delta = editor_dirty_row+1
editor_previous_length = editor_change_delta+1
editor_expected_offset = editor_previous_length+1
editor_expected_lexer = editor_expected_offset+2
editor_expected_word = editor_expected_lexer+1
editor_expected_operand = editor_expected_word+1
editor_dirty_page = editor_expected_operand+1
editor_syntax_page = editor_dirty_page+1
editor_scroll_cells = (editor_text_rows-1)*40
editor_color_start = editor_text_start+$d400

!macro copy_editor_row_entry .destination, .source {
    lda visible_row_lo+.source,x
    sta visible_row_lo+.destination,x
    lda visible_row_hi+.source,x
    sta visible_row_hi+.destination,x
    lda editor_row_lexer+.source,x
    sta editor_row_lexer+.destination,x
    lda editor_row_word_color+.source,x
    sta editor_row_word_color+.destination,x
    lda editor_row_operand+.source,x
    sta editor_row_operand+.destination,x
}

!macro copy_editor_cell .destination, .source {
    lda editor_text_start+.source,x
    sta editor_text_start+.destination,x
    lda editor_color_start+.source,x
    sta editor_color_start+.destination,x
}

refresh_editor_scroll_down:
    jsr save_editor_zp
    jsr toggle_caret
scroll_editor_down:
    ldx #0
.offsets_up:
    +copy_editor_row_entry 0, 1
    inx
    cpx #editor_text_rows
    bcc .offsets_up
    lda visible_row_lo
    sta top_offset
    lda visible_row_hi
    sta top_offset+1
!for page, 0, 2 {
    ldx #0
-
    +copy_editor_cell page*$100, page*$100+40
    inx
    bne -
}
    ldx #0
.partial_up:
    +copy_editor_cell $300, $300+40
    inx
    cpx #editor_scroll_cells-$300
    bcc .partial_up
    ldx #editor_text_rows-1
    jsr point_editor_to_row
    jsr repaint_editor_row
    ldx #editor_text_rows-1
    jsr finish_editor_refresh
    clc
    rts

refresh_editor_scroll_up:
    jsr save_editor_zp
    jsr toggle_caret
    ldx #editor_text_rows
.offsets_down:
    +copy_editor_row_entry 0, -1
    dex
    bne .offsets_down
    ldx #editor_scroll_cells-$300-1
.partial_down:
    +copy_editor_cell $300+40, $300
    dex
    bpl .partial_down
!for page, 0, 2 {
    ldx #0
-
    dex
    +copy_editor_cell (2-page)*$100+40, (2-page)*$100
    txa
    bne -
}
    jsr prepare_editor_syntax
    ldx #0
    jsr repaint_editor_row
    ldx #0
finish_editor_refresh:
    jsr set_editor_row_caret
    jmp restore_editor_zp

set_editor_row_caret:
    stx caret_row
    lda edit_cursor
    sec
    sbc visible_row_lo,x
    sta caret_column
    jsr position_caret
    jsr toggle_caret
    jmp paint_offset

; A jump to a source offset already on screen only moves the caret.
refresh_editor_caret:
    lda edit_cursor
    cmp visible_row_lo
    lda edit_cursor+1
    sbc visible_row_hi
    bcc .outside
    ldx #0
    jsr find_editor_caret_row
    bcs .outside
    stx destination_row
    jsr toggle_caret
    ldx destination_row
    jsr set_editor_row_caret
    clc
    rts
.outside:
    sec
    rts

point_editor_to_row:
    lda visible_row_lo,x
    sta ptr
    lda visible_row_hi,x
    ora #>source
    sta ptr+1
    lda editor_row_lexer,x
    sta editor_lexer
    lda editor_row_word_color,x
    sta editor_word_color
    lda editor_row_operand,x
    sta editor_asm_operand
    rts

; PTR and the lexer describe the row at X. Record the next row's state
; as well so another incremental paint can pick up from there.
repaint_editor_row:
    stx screen_row
    inx
    stx editor_paint_end
    dex
    lda #>editor_text_start
    sta aux+1
    lda #<editor_text_start
    cpx #0
    beq .positioned
.row_address:
    clc
    adc #40
    bcc +
    inc aux+1
+
    dex
    bne .row_address
.positioned:
    sta aux
    sta store_editor_color+1
    lda aux+1
    clc
    adc #$d4
    sta store_editor_color+2
    lda #0
    sta screen_col
    sta fill_row
    jmp paint_editor_rows

remember_editor_change:
    sta editor_change_delta
    lda edit_cursor+1
    sta editor_dirty_page
    lda edit_length
    sta editor_previous_length
    lda caret_row
    sta editor_dirty_row
    rts

; At a visual wrap, the preceding row may end in a token that now
; continues differently. A physical newline isolates older rows.
dirty_preceding_wrap:
    jsr cursor_left
    bcs .done
    jsr read_edit_cursor
    cmp #13
    beq +
    dec editor_dirty_row
+
    jmp cursor_right
.done:
    rts

; Paint the changed row and continue only while wrap or syntax state
; changes. After seeing a matching boundary, just translate cached
; logical offsets for the rows whose screen cells are still correct.
refresh_editor_change:
    ldx editor_dirty_page
    cpx editor_lex_high_page
    bcc .invalidate
    bne .check_row
.invalidate:
    txa
    beq +
    dex
+
    stx editor_lex_high_page
    jsr detect_editor_source_mode
    cmp editor_asm_mode
    beq .check_row
    sec
    rts
.check_row:
    ldx editor_dirty_row
    bpl +
    sec
    rts
+
    jsr save_editor_zp
    jsr toggle_caret
    ldx editor_dirty_row
    jsr point_editor_to_row
.row:
    inx
    jsr translate_editor_row
    sty editor_expected_offset
    sta editor_expected_offset+1
    lda editor_row_lexer,x
    sta editor_expected_lexer
    lda editor_row_word_color,x
    sta editor_expected_word
    lda editor_row_operand,x
    sta editor_expected_operand
    dex
    jsr repaint_editor_row
    ldx screen_row
    lda visible_row_hi,x
    cmp editor_expected_offset+1
    bne .next
    bmi .stable
    lda visible_row_lo,x
    cmp editor_expected_offset
    bne .next
    lda editor_row_lexer,x
    cmp editor_expected_lexer
    bne .next
    lda editor_row_word_color,x
    cmp editor_expected_word
    bne .next
    lda editor_row_operand,x
    cmp editor_expected_operand
    bne .next
.stable:
    inx
    cpx #editor_text_rows+1
    bcs .find_caret
    jsr translate_editor_row
    sta visible_row_hi,x
    tya
    sta visible_row_lo,x
    jmp .stable
.next:
    cpx #editor_text_rows
    bcc .row
.find_caret:
    ldx editor_dirty_row
    jsr find_editor_caret_row
    bcc .chosen
    ; An insertion can place the caret immediately below the viewport.
    ; The old caret is already gone and the visible rows are up to date.
    jmp scroll_editor_down
.chosen:
    jsr finish_editor_refresh
    clc
    rts

; Start the search at visual row X. Carry is set below the viewport.
find_editor_caret_row:
.choose:
    lda visible_row_hi+1,x
    bmi .visible_row
    lda edit_cursor
    cmp visible_row_lo+1,x
    lda edit_cursor+1
    sbc visible_row_hi+1,x
    bcc .visible_row
    inx
    cpx #editor_text_rows
    bcc .choose
    rts
.visible_row:
    clc
    rts

; Translate only live source offsets. Keep the negative EOF marker.
!zone translate_ide_row
translate_editor_row:
    lda visible_row_hi,x
    bmi .empty
    ldy editor_change_delta
    bmi .subtract
    lda visible_row_lo,x
    clc
    adc #1
    tay
    lda visible_row_hi,x
    adc #0
    rts
.subtract:
    lda visible_row_lo,x
    sec
    sbc #1
    tay
    lda visible_row_hi,x
    sbc #0
    rts
.empty:
    ldy visible_row_lo,x
    rts
