; F1 browser for the filename dialog. Read DOS's BASIC-format directory
; as a stream. Keep five matching names and rescan only to change pages.
dir_capacity = 5
dir_name_size = 17
dir_names = $5700
dir_candidate = dir_names+dir_capacity*dir_name_size
dir_screen = screen+4*row_width+4
dir_color = color+4*row_width+4

!zone desktop_directory
browse_directory:
    lda #9
    jsr draw_dialog_frame
    jsr draw_file_heading
    lda #0
    sta first
.page:
    lda #0
    sta selected_file
    jsr read_directory
.draw:
    jsr draw_directory
.key:
    jsr getin
    beq .key
    cmp #3
    beq .done
    cmp #$1b
    beq .done
    cmp #13
    beq .pick
    cmp #$91
    beq .up
    cmp #$11
    bne .key
    ldx selected_file
    inx
    cpx dir_count
    bcc .select
    lda has_more
    beq .key
    lda first
    clc
    adc #dir_capacity
    bcs .key
    sta first
    jmp .page
.up:
    ldx selected_file
    bne .previous
    lda first
    beq .key
    sec
    sbc #dir_capacity
    sta first
    jsr read_directory
    ldx #dir_capacity
.previous:
    dex
.select:
    stx selected_file
    jmp .draw
.pick:
    lda dir_count
    beq .key
    lda selected_file
    jsr name_offset
    tay
    ldx #0
.copy:
    lda dir_names,y
    beq .picked
    sta file_name,x
    iny
    inx
    cpx #filename_limit
    bcc .copy
.picked:
    stx file_name_length
.done:
    rts

read_directory:
    lda #0
    sta dir_count
    sta skipped
    sta has_more
    sta io_error
    sta io_finished
    lda #1
    ldx #<.pattern
    ldy #>.pattern
    jsr $ffbd
    lda #11
    ldx file_drive
    ldy #0
    jsr $ffba
    jsr $ffc0
    bcc +
    jmp .failed_open
+
    ldx #11
    jsr $ffc6
    bcc +
    jmp .failed
+
    jsr get_directory_byte      ; embedded BASIC load address
    jsr get_directory_byte
    jsr get_directory_byte      ; disk title's link and block count
    jsr get_directory_byte
    jsr get_directory_byte
    jsr get_directory_byte
    jsr .skip_line
.line:
    lda io_error
    beq +
    jmp .close
+
    jsr get_directory_byte
    sta link_low
    jsr get_directory_byte
    ora link_low
    bne +
    jmp .close
+
    jsr get_directory_byte
    jsr get_directory_byte
.quote:
    jsr get_directory_byte
    beq .line
    cmp #$22
    bne .quote
    lda #0
    sta candidate_length
.name:
    jsr get_directory_byte
    beq .line
    cmp #$22
    beq .check
    ldx candidate_length
    cpx #filename_limit
    bcs .name
    and #$7f
    cmp #'a'
    bcc +
    cmp #'z'+1
    bcs +
    and #$df
+
    sta dir_candidate,x
    inc candidate_length
    bne .name
.check:
    ldx candidate_length
    cpx #5
    bcs +
    jmp .skip
+
    lda #0
    sta dir_candidate,x
    lda dir_candidate-4,x
    cmp #'.'
    beq +
    jmp .skip
+
    lda file_action
    cmp #$89
    beq .source
    cmp #$8a
    beq .source
    cmp #desktop_app_basic
    beq .prg
    cmp #desktop_app_readyos
    beq .prg
    cmp #desktop_project_basic
    beq .project
    lda #'R'
    ldy #2
    bne .suffix
.source:
    lda dir_candidate-3,x
    cmp #'R'
    beq .project
    cmp #'A'
    beq .assembly
    lda #'P'
    ldy #0
    beq .suffix
.assembly:
    ldy #8
    bne .suffix
.prg:
    lda #'P'
    ldy #4
    bne .suffix
.project:
    lda #'R'
    ldy #6
.suffix:
    cmp dir_candidate-3,x
    bne .skip
    lda .extension,y
    cmp dir_candidate-2,x
    bne .skip
    lda .extension+1,y
    cmp dir_candidate-1,x
    bne .skip
    lda skipped
    cmp first
    bcs .visible
    inc skipped
    bcc .skip
.visible:
    lda dir_count
    cmp #dir_capacity
    bcc .add
    inc has_more
    bne .close
.add:
    jsr name_offset
    tay
    ldx #0
.save:
    lda dir_candidate,x
    sta dir_names,y
    beq .saved
    iny
    inx
    bne .save
.saved:
    inc dir_count
.skip:
    jsr .skip_line
    jmp .line
.failed:
    inc io_error
.close:
    jsr $ffcc
    lda #11
    jmp $ffc3
.failed_open:
    inc io_error
    rts
.skip_line:
    jsr get_directory_byte
    bne .skip_line
    rts
.pattern: !text "$"
.extension: !text "ASPDRGPASM"

; A is a list row. Each entry has sixteen bytes and its NUL.
name_offset:
    sta scaled
    asl
    asl
    asl
    asl
    clc
    adc scaled
    rts

!zone desktop_directory_byte
get_directory_byte:
    lda io_finished
    bne .end
    jsr $ffcf
    ldx $90
    beq .done
    cpx #$40
    bne .end
    inc io_finished
    bne .done
.end:
    inc io_error
    lda #0
.done:
    ora #0                      ; report the byte, not the KERNAL status in X
    rts

!zone desktop_directory_draw
draw_directory:
    ldx #.help_end-.help-1
-   lda .help,x
    sta screen+10*row_width+4,x
    lda #gray
    sta color+10*row_width+4,x
    dex
    bpl -
    lda #0
    sta paint_row
.next:
    lda paint_row
    jsr name_offset
    sta .char+1
    lda #>dir_names
    sta .char+2
    lda paint_row
    ldx #white
    cmp selected_file
    bne +
    ldx #cyan
+   stx row_ink
    ldx paint_row
    lda .screen_lo,x
    sta .put+1
    sta .ink+1
    lda .screen_hi,x
    sta .put+2
    clc
    adc #>(color-screen)
    sta .ink+2
    ldy #0
    cpx dir_count
    bcs .fill
.char:
    lda dir_names,y
    beq .fill
    and #$3f
    jsr .cell
    iny
    bne .char
.fill:
    lda #32
-   jsr .cell
    iny
    cpy #18
    bcc -
    inc paint_row
    lda paint_row
    cmp #dir_capacity
    bcc .next
    lda dir_count
    bne .done
    ldx #.empty_end-.empty-1
-   lda .empty,x
    sta dir_screen,x
    lda #white
    sta dir_color,x
    dex
    bpl -
.done:
    rts
.cell:
.put:
    sta dir_screen,y
    pha
    lda row_ink
.ink:
    sta dir_color,y
    pla
    rts
.screen_lo:
!for .row,0,dir_capacity-1 {
    !byte <(dir_screen+row_width*.row)
}
.screen_hi:
!for .row,0,dir_capacity-1 {
    !byte >(dir_screen+row_width*.row)
}
.help: !scr " cursor: choose  return: use name"
.help_end:
.empty: !scr " no matching files"
.empty_end:

file_drive: !byte 8
first: !byte 0
selected_file: !byte 0
dir_count: !byte 0
skipped: !byte 0
has_more: !byte 0
io_error: !byte 0
io_finished: !byte 0
link_low: !byte 0
candidate_length: !byte 0
scaled: !byte 0
paint_row: !byte 0
row_ink: !byte 0
