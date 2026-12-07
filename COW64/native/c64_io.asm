; General C64 numeric I/O adapter. OOM emits a command and, where required,
; a byte argument. oom reads GETIN or the active-high port 2 joystick mask.
cow_device_init:
    lda #0
    sta io_pending
    sta io_selected
    rts
cow_print:
    stx io_tape_x
    lda io_pending
    beq io_command
    ldy #0
    sty io_pending
    cmp #1
    beq io_border
    cmp #2
    beq io_background
    lda cow_tape,x
    jmp io_character
io_border:
    lda cow_tape,x
    and #15
    sta $d020
    rts
io_background:
    lda cow_tape,x
    and #15
    sta $d021
    rts
io_command:
    lda cow_tape,x
    beq io_clear
    cmp #4
    bcc io_argument
    beq io_wait
    cmp #5
    beq io_keyboard
    cmp #6
    beq io_joystick
    rts
io_argument:
    sta io_pending
    rts
io_clear:
    lda #147
io_character:
    jsr $ffd2
    ldx io_tape_x
    rts
io_wait:
-   lda $d012
    cmp #249
    bne -
-   lda $d012
    cmp #249
    beq -
    rts
io_keyboard:
    lda #0
    sta io_selected
    rts
io_joystick:
    lda #1
    sta io_selected
    rts
cow_read:
    stx io_tape_x
    lda io_selected
    bne io_read_joystick
    jsr $ffe4
    jmp io_store
io_read_joystick:
    lda $dc00
    eor #255
    and #31
io_store:
    ldx io_tape_x
    sta cow_tape,x
    rts
io_pending: !byte 0
io_selected: !byte 0
io_tape_x: !byte 0
