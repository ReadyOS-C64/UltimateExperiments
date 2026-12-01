; The original Disk filename ABI. The build checks both field addresses.
disk_name_length = $5eb8
disk_name = $5eb9
filename_limit = 16

!zone desktop_file_dialog
maybe_file_dialog:
    cmp #desktop_project_basic
    bcc filename_dialog
    pha
    lda #desktop_project_basic
    jsr filename_dialog
    beq .stop_project
    ldx file_name_length
    stx project_name_length
-   dex
    lda file_name,x
    sta project_name,x
    txa
    bne -
    pla
    pha
    sec
    sbc #desktop_project_basic-desktop_app_basic
    jsr filename_dialog
    beq .stop_project
    pla
    rts
.stop_project:
    pla
    lda #0
    rts

filename_dialog:
    ldx #0
-   cmp .file_commands,x
    beq .open
    inx
    cpx #.titles-.file_commands
    bcc -
    rts
.open:
    sta file_action
    txa
    asl
    tax
    lda .titles,x
    sta .heading+1
    lda .titles+1,x
    sta .heading+2
    jsr restore_desktop
    jsr draw_bar
    jsr .draw_dialog
    lda #0
    sta file_name_length
.edit:
    jsr .draw_field
.key:
    jsr getin
    beq .key
    cmp #3
    beq .stop
    cmp #$1b
    bne .command
.stop:
    jmp .cancel
.command:
    cmp #$85
    beq .browse
    cmp #13
    beq .accept
    cmp #$14
    beq .delete
    ldx file_name_length
    cpx #filename_limit
    beq .key
    cmp #'A'
    bcc .punctuation
    cmp #'Z'+1
    bcc .append
    cmp #'_'
    beq .append
    bne .key
.punctuation:
    cmp #'.'
    beq .append
    cmp #'-'
    beq .append
    cmp #'0'
    bcc .key
    cmp #'9'+1
    bcs .key
.append:
    sta file_name,x
    inc file_name_length
    bne .edit
.delete:
    lda file_name_length
    beq .key
    dec file_name_length
    jmp .edit
.browse:
!if desktop_hosted {
    lda file_action
    cmp #desktop_app_install
    beq .key
}
    jsr browse_directory
    jsr restore_desktop
    jsr draw_bar
    jsr .draw_dialog
    jmp .edit
.accept:
    lda file_name_length
    beq .cancel
    lda file_action
    cmp #desktop_project_basic
    beq .action
    cmp #desktop_app_basic
    beq .app_name
    cmp #desktop_app_readyos
    beq .app_name
!if desktop_hosted {
    cmp #desktop_app_install
    beq .app_name
}
    jsr .arm
    bcs .cancel
.action:
    lda file_action
    rts
.app_name:
    jsr .store_name
    jmp .action
.cancel:
    lda #0
    rts

.draw_dialog:
    lda #6
    jsr draw_dialog_frame
    jsr draw_file_heading
    lda #<.help
    ldy #>.help
!if desktop_hosted {
    ldx file_action
    cpx #desktop_app_install
    bne .regular_help
    lda #<.slot_help
    ldy #>.slot_help
.regular_help:
}
    sta .help_text+1
    sty .help_text+2
    ldx #31
.help_text:
-   lda .help,x
    sta screen+40*6+4,x
    lda #gray
    sta color+40*6+4,x
    dex
    bpl -
    rts

draw_file_heading:
    ldx #19
.heading:
-   lda .open_title,x
    sta screen+40*2+4,x
    lda #yellow
    sta color+40*2+4,x
    dex
    bpl -
    rts

.draw_field:
    ldx #filename_limit
-   lda #32
    cpx file_name_length
    bcs +
    lda file_name,x
    and #$3f
+   ora #reverse
    sta screen+40*4+4,x
    lda #light_blue
    cpx file_name_length
    bne +
    lda #cyan
    sta color+40*4+4,x
    lda #$5f
    sta screen+40*4+4,x
    bne .next_cell
+   sta color+40*4+4,x
.next_cell:
    dex
    bpl -
    rts

; Dispatch immediately enters the still-mounted Disk phase. Replace its
; prompt for this one call, then restore all three bytes before IEC I/O.
.arm:
    lda prompt_lo
    sta text
    sta .restore+1
    lda prompt_hi
    sta text+1
    sta .restore+2
    ldy #0
    lda (text),y
    cmp #$a2                    ; LDX #<disk_prompt
    bne .unavailable
    ldy #2
    lda (text),y
    cmp #$a0                    ; LDY #>disk_prompt
    bne .unavailable
-   lda (text),y
    sta .original,y
    lda .redirect,y
    sta (text),y
    dey
    bpl -
    clc
    rts
.unavailable:
    sec
    rts
.provide:
    ldx #2
-   lda .original,x
.restore:
    sta $ffff,x
    dex
    bpl -
.store_name:
    ldx file_name_length
    stx disk_name_length
-   dex
    lda file_name,x
    sta disk_name,x
    txa
    bne -
    clc
    rts

.file_commands: !byte $89,$8a,9,12,15,16,desktop_app_basic,desktop_app_readyos,desktop_project_basic
!if desktop_hosted { !byte desktop_app_install }
.titles: !word .open_title,.save_title,.load_dll,.load_library,.save_dll,.save_dll
    !word .basic_app,.readyos_app,.project_title
!if desktop_hosted { !word .install_app }
.open_title:   !scr " open pascal source "
.save_title:   !scr " save source as     "
.load_dll:     !scr " load dll           "
.load_library: !scr " load dll library   "
.save_dll:     !scr " save dll as        "
.basic_app:    !scr " save basic prg     "
.readyos_app:  !scr " save readyos prg   "
.project_title: !scr " open project       "
!if desktop_hosted {
.install_app: !scr " replace readyos app"
.slot_help:   !scr " prg name  return: replace      "
}
.help: !scr " f1: browse  return: ok  stop: x"
.redirect: !byte $4c
    !word .provide
file_action: !byte 0
file_name_length: !byte 0
file_name: !fill filename_limit,0
project_name_length: !byte 0
project_name: !fill filename_limit,0
.original: !fill 3,0
prompt_lo: !byte 0
prompt_hi: !byte 0
