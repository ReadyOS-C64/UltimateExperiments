; Runtime Pascal desktop menu. A = 1 on ReadyOS, 0 in standalone.
; X/Y is the current Disk overlay's filename prompt entry.
; Returns a shell command key in A, or zero on cancellation.
; Disk lends the overlay window, directory scratch at $5700, and two
; display buffers in idle call-name storage until it receives a command.
!cpu 6510
!source "ui/app_actions.inc"
!source "ui/companion.inc"
!source "ui/project_layout.inc"

screen = $0400
color = $d800
saved_screen = $5900
saved_color = $5b00
row_width = 40
saved_cells = 480
!if saved_screen+saved_cells > saved_color | saved_color+saved_cells > desktop_project_name_length { !error "Desktop menu data overlaps" }
pane_width = 25
text = $fb
panel = $fd
getin = $ffe4

white = 1
cyan = 3
yellow = 7
light_blue = 14
gray = 15
reverse = $80
; ReadyOS TUI screen codes, shared by menus and dialogs.
box_horizontal = $40
box_vertical = $5d
box_top_left = $70
box_top_right = $6e
box_bottom_left = $6d
box_bottom_right = $7d

* = $4900
menu_entry:
    sta hosted
    stx prompt_lo
    sty prompt_hi
    lda $ba
    sta file_drive
    ldx #3
.save_zp:
    lda text,x
    sta saved_zp,x
    dex
    bpl .save_zp
    jsr save_desktop
    lda #0
    sta group
    sta item
    sta expanded
.redraw:
    jsr restore_desktop
    jsr draw_bar
    lda expanded
    beq .key
    jsr draw_pane
.key:
    jsr getin
    beq .key
    cmp #3
    beq .stop
    cmp #$1b
    beq .stop
    cmp #1
    bne +
.stop:
    jmp .cancel
+
    cmp #$1d
    beq .right
    cmp #$9d
    beq .left
    cmp #$11
    beq .down
    cmp #$91
    beq .up
    cmp #13
    beq .enter
    ldy expanded
    bne .choose_letter
    ldx #group_count-1
.find_group:
    cmp group_keys,x
    beq .open_group
    dex
    bpl .find_group
    bmi .key
.open_group:
    stx group
.open:
    lda #1
    sta expanded
.reset:
    lda #0
    sta item
    beq .redraw
.right:
    ldx group
    inx
    cpx #group_count
    bcc .select_group
    ldx #0
    beq .select_group
.left:
    ldx group
    bne +
    ldx #group_count
+   dex
.select_group:
    stx group
    jmp .reset
.down:
    lda expanded
    beq .open
    ldx item
    inx
    cpx count
    bcs .key
    bcc .move_item
.up:
    ldx item
    beq .key
    dex
.move_item:
    lda item
    stx item
    jsr redraw_item
    lda item
    jsr redraw_item
    jmp .key
.enter:
    lda expanded
    beq .open
    ldx item
    jsr load_item
    jmp .accept
.choose_letter:
    sta letter
    ldx #0
.find_item:
    jsr load_item
    ldy #0
    lda (text),y
    cmp letter
    beq .command
    inx
    cpx count
    bcc .find_item
    jmp .key
.command:
    iny
    lda (text),y
    bne .finish
.accept:
    ldy #1
    lda (text),y
    bne .finish
.cancel:
    lda #0
.finish:
    jsr maybe_file_dialog
    pha
    jsr restore_desktop
    ldx #3
.restore_zp:
    lda saved_zp,x
    sta text,x
    dex
    bpl .restore_zp
    pla
    cmp #desktop_app_basic
    beq .export
    cmp #desktop_app_readyos
    beq .export
    cmp #desktop_project_basic
    bcs .export
!if desktop_hosted {
    cmp #desktop_app_install
    beq .export
}
    rts
.export:
    pha
    lda #147
    jsr $ffd2
    pla
    jmp desktop_mount_app

save_desktop:
    ldx #0
-   lda screen,x
    sta saved_screen,x
    lda color,x
    sta saved_color,x
    inx
    bne -
-   lda screen+$100,x
    sta saved_screen+$100,x
    lda color+$100,x
    sta saved_color+$100,x
    inx
    cpx #saved_cells-$100
    bne -
    rts

restore_desktop:
    ldx #0
-   lda saved_screen,x
    sta screen,x
    lda saved_color,x
    sta color,x
    inx
    bne -
-   lda saved_screen+$100,x
    sta screen+$100,x
    lda saved_color+$100,x
    sta color+$100,x
    inx
    cpx #saved_cells-$100
    bne -
    rts

draw_bar:
    ldx #row_width-1
-   lda tab_text,x
    sta screen,x
    lda #white
    sta color,x
    dex
    bpl -
    ldx #group_count-1
.accelerators:
    ldy group_cols,x
    lda #cyan
    sta color,y
    dex
    bpl .accelerators
    ldx group
    ldy group_cols,x
    lda group_widths,x
    tax
.selected:
    lda screen,y
    ora #reverse
    sta screen,y
    lda #cyan
    sta color,y
    iny
    dex
    bne .selected
    rts

draw_pane:
    ldx group
    lda group_sizes,x
    cpx #group_count-1
    bne +
    clc
    adc hosted
+   sta count
    lda group_offsets,x
    sta base
    lda #0
    sta pane_item
    jsr position_panel
    jsr panel_top
.next:
    jsr advance_panel
    jsr paint_item
    inc pane_item
    lda pane_item
    cmp count
    bcc .next
    jsr advance_panel
    jmp panel_bottom

redraw_item:
    sta pane_item
    jsr position_panel
    ldx pane_item
.row:
    jsr advance_panel
    dex
    bpl .row
paint_item:
    jsr panel_edges
    ldx pane_item
    jsr load_item
    ldy #0
    lda (text),y
    and #$3f
    sta key_glyph
    ldx #white
    lda pane_item
    cmp item
    bne +
    ldx #cyan
+   stx ink
    ldy #1
    lda #32
    jsr put_cell
    iny
    lda key_glyph
    ora #reverse
    jsr put_cell
    iny
    lda #32
    jsr put_cell
    ldy #4
.copy:
    dey
    dey
    lda (text),y
    iny
    iny
    cmp #0
    beq .padding
    jsr put_cell
    iny
    bne .copy
.padding:
    cpy #pane_width-1
    bcs .painted
    lda #32
-   jsr put_cell
    iny
    cpy #pane_width-1
    bcc -
.painted:
    rts

panel_top:
    ldx #0
    beq panel_rule
panel_bottom:
    ldx #2
panel_rule:
    lda #light_blue
    sta ink
    ldy #0
    lda border_corners,x
    jsr put_cell
    iny
    lda #box_horizontal
-   jsr put_cell
    iny
    cpy panel_right
    bcc -
    lda border_corners+1,x
    jmp put_cell
border_corners: !byte box_top_left,box_top_right,box_bottom_left,box_bottom_right

panel_edges:
    lda #light_blue
    sta ink
    ldy #0
    lda #box_vertical
    jsr put_cell
    ldy panel_right
put_cell:
    sta (panel),y
    pha
    lda ink
.color_write:
    sta color,y
    pla
    rts
position_panel:
    lda #pane_width-1
    sta panel_right
    ldx group
    clc
    lda group_cols,x
    adc #row_width-1
    cmp #row_width*2-pane_width
    bcc +
    lda #row_width*2-pane_width
+   sta panel
    lda #>screen
    sta panel+1
    bne adjust_color
advance_panel:
    clc
    lda panel
    adc #row_width
    sta panel
    bcc +
    inc panel+1
+   ; The color plane is $d400 bytes above the screen plane.
adjust_color:
    lda panel
    sta .color_write+1
    lda panel+1
    clc
    adc #>(color-screen)
    sta .color_write+2
    rts

; A is the number of interior rows. Panels share the same screen/color
; writer so every window joins its corners and side lines the same way.
draw_dialog_frame:
    pha
    lda #<(screen+row_width)
    sta panel
    lda #>(screen+row_width)
    sta panel+1
    lda #row_width-1
    sta panel_right
    jsr adjust_color
    jsr panel_top
    pla
    tax
.clear_row:
    jsr advance_panel
    jsr panel_edges
    ldy #1
    lda #32
-   jsr put_cell
    iny
    cpy panel_right
    bcc -
    dex
    bne .clear_row
    jsr advance_panel
    jmp panel_bottom

load_item:
    txa
    clc
    adc base
    asl
    tay
    lda item_records,y
    sta text
    lda item_records+1,y
    sta text+1
    rts

group: !byte 0
item: !byte 0
expanded: !byte 0
hosted: !byte 0
count: !byte 0
base: !byte 0
letter: !byte 0
pane_item: !byte 0
key_glyph: !byte 0
ink: !byte 0
panel_right: !byte 0
saved_zp: !fill 4,0
tab_text: !scr " file  edit  build  run  unit  session  "
!if *-tab_text <> row_width { !error "menu tab width" }
group_keys: !text "FEBRUS"
group_count = *-group_keys
group_cols: !byte 1,7,13,20,25,31
group_widths: !byte 4,4,5,3,4,7
build_items = 5+2*desktop_hosted
group_offsets: !byte 0,5,8,8+build_items,10+build_items,18+build_items
group_sizes: !byte 5,3,build_items,2,8,2

!macro action .key, .command, .label {
    !byte .key,.command
    !scr .label,0
}
.file_open:    +action 'O',$89,"open source       f2"
.file_save_as: +action 'A',$8a,"save as           f4"
.file_update:  +action 'S',11,"save changes  ctrl-k"
.file_reload:  +action 'R',25,"reload        ctrl-y"
.file_clear:   +action 'C',$87,"clear source      f5"
.edit_open:    +action 'E',5,"editor        ctrl-e"
.edit_error:   +action 'G',7,"go to error   ctrl-g"
.edit_status:  +action 'S',4,"source status ctrl-d"
.build:        +action 'B',$85,"build unit        f1"
.build_basic:  +action 'P',desktop_app_basic,"export basic prg"
.build_ready:  +action 'R',desktop_app_readyos,"export readyos prg"
!if desktop_hosted {
.build_install: +action 'I',desktop_app_install,"install to slot"
}
.project_basic: +action 'J',desktop_project_basic,"project to basic"
.project_host:  +action 'H',desktop_project_readyos,"project to readyos"
!if desktop_hosted {
.project_slot:  +action 'S',desktop_project_install,"project to slot"
}
.run:          +action 'R',$86,"run selected      f3"
.run_export:   +action 'E',6,"run export    ctrl-f"
.unit_load:    +action 'O',9,"load dll      ctrl-i"
.unit_library: +action 'L',12,"load library  ctrl-l"
.unit_save:    +action 'S',15,"save dll      ctrl-o"
.unit_compact: +action 'C',16,"save compact  ctrl-p"
.unit_list:    +action 'W',23,"list dlls     ctrl-w"
.unit_next:    +action 'N',$8c,"next dll          f8"
.unit_release: +action 'R',18,"release dll   ctrl-r"
.unit_unload:  +action 'U',21,"unload dll    ctrl-u"
.all_release:  +action 'R',$8b,"release all       f6"
.session_quit: +action 'Q',$88,"quit              f7"
.session_host: +action 'L',2,"launcher      ctrl-b"

item_records:
    !word .file_open,.file_save_as,.file_update,.file_reload,.file_clear
    !word .edit_open,.edit_error,.edit_status,.build,.build_basic,.build_ready
!if desktop_hosted {
    !word .build_install
}
    !word .project_basic,.project_host
!if desktop_hosted {
    !word .project_slot
}
    !word .run,.run_export
    !word .unit_load,.unit_library,.unit_save,.unit_compact,.unit_list
    !word .unit_next,.unit_release,.unit_unload,.all_release,.session_quit,.session_host
!source "ui/filedialog.asm"
!source "ui/directory.asm"
!source "ui/app_mount.asm"
menu_end:
!if * > dir_names { !error "desktop menu overlaps its directory scratch" }
