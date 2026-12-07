; Numeric COW I/O. All addresses, data, and raster lines are supplied by COW.
; The shim keeps no screen layout, sprite definitions, or game state.
io_source = $fb
io_destination = $fd

cow_device_init:
    lda #0
    sta io_pending
    sta io_selected
    sta io_peek_pending
    sta io_stream_count
    sta io_stream_count+1
    rts

cow_print:
    lda io_stream_count
    ora io_stream_count+1
    beq +
    jmp io_upload_byte
+
    lda io_pending
    bne io_argument
    lda cow_tape,x
    cmp #io_command_count
    bcs io_ignored
    sta io_command
    tay
    lda io_argument_counts,y
    sta io_pending
    beq io_dispatch
    lda #0
    sta io_argument_index
io_ignored:
    rts
io_argument:
    ldy io_argument_index
    lda cow_tape,x
    sta io_args,y
    inc io_argument_index
    dec io_pending
    bne io_ignored
io_dispatch:
    stx io_tape_x
    jsr io_invoke
    ldx io_tape_x
    rts
io_invoke:
    lda io_command
    asl
    tay
    lda io_handlers+1,y
    pha
    lda io_handlers,y
    pha
    rts

io_clear:
    lda #147
    jmp $ffd2
io_border:
    lda io_args
    and #15
    sta $d020
    rts
io_background:
    lda io_args
    and #15
    sta $d021
    rts
io_character:
    lda io_args
    jmp $ffd2
io_wait:
    ldy #249
    jsr io_wait_raster
-   cpy $d012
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

io_poke:
    jsr io_load_source
    lda io_args+2
    sta (io_source),y
    rts
io_peek:
    lda #1
    sta io_peek_pending
    lda io_args
    sta io_peek_address
    lda io_args+1
    sta io_peek_address+1
    lda io_args+2
    sta io_peek_mask
    rts
io_upload:
    lda io_args
    sta io_stream_address
    lda io_args+1
    sta io_stream_address+1
    lda io_args+2
    sta io_stream_count
    lda io_args+3
    sta io_stream_count+1
    rts
io_upload_byte:
    lda io_stream_address
    sta io_source
    lda io_stream_address+1
    sta io_source+1
    ldy #0
    lda cow_tape,x
    sta (io_source),y
    inc io_stream_address
    bne +
    inc io_stream_address+1
+   lda io_stream_count
    bne +
    dec io_stream_count+1
+   dec io_stream_count
    rts

; Copy a rectangle of bytes, left to right and top to bottom. Strides are
; independent, so the source and destination need not share a screen layout.
io_copy:
    lda io_args+4
    beq io_copy_done
    and #$fc
    sta io_copy_bulk_width
    ldx io_args+5
    beq io_copy_done
    jsr io_load_source
    lda io_args+2
    sta io_destination
    lda io_args+3
    sta io_destination+1
io_copy_row:
    ldy #0
    lda io_copy_bulk_width
    beq io_copy_tail
io_copy_bulk:
    lda (io_source),y
    sta (io_destination),y
    iny
    lda (io_source),y
    sta (io_destination),y
    iny
    lda (io_source),y
    sta (io_destination),y
    iny
    lda (io_source),y
    sta (io_destination),y
    iny
    cpy io_copy_bulk_width
    bne io_copy_bulk
io_copy_tail:
    cpy io_args+4
    beq io_copy_next_row
io_copy_byte:
    lda (io_source),y
    sta (io_destination),y
    iny
    cpy io_args+4
    bne io_copy_byte
io_copy_next_row:
    dex
    beq io_copy_done
    clc
    lda io_source
    adc io_args+6
    sta io_source
    bcc +
    inc io_source+1
+   clc
    lda io_destination
    adc io_args+7
    sta io_destination
    bcc io_copy_row
    inc io_destination+1
    bcs io_copy_row
io_copy_done:
    rts

io_fill:
    jsr io_load_source
    lda io_args+2
-   sta (io_source),y
    iny
    cpy io_args+3
    bne -
    rts
io_line:
    ldy io_args
io_wait_raster:
    cpy $d012
    bne io_wait_raster
    bit $d011
    bmi io_wait_raster
    rts

; Preload two addresses, then write both bytes at the requested raster line.
io_raster_pair:
    lda io_args+1
    sta io_source
    lda io_args+2
    sta io_source+1
    lda io_args+4
    sta io_destination
    lda io_args+5
    sta io_destination+1
    ldy io_args
    jsr io_wait_raster
    ldy #0
    lda io_args+3
    sta (io_source),y
    lda io_args+6
    sta (io_destination),y
io_raster_write_done:
    rts

; Place three decimal digits at any address. Screen codes and PETSCII share
; the digit range, so the result works in a screen row or a text buffer.
io_decimal:
    jsr io_load_source
    lda io_args+2
    ldx #48
-   cmp #100
    bcc +
    sbc #100
    inx
    bne -
+   pha
    txa
    sta (io_source),y
    iny
    pla
    ldx #48
-   cmp #10
    bcc +
    sbc #10
    inx
    bne -
+   pha
    txa
    sta (io_source),y
    iny
    pla
    ora #48
    sta (io_source),y
    rts
io_load_source:
    lda io_args
    sta io_source
    lda io_args+1
    sta io_source+1
    ldy #0
    rts

cow_read:
    stx io_tape_x
    lda io_peek_pending
    bne io_read_memory
    lda io_selected
    bne io_read_joystick
    jsr $ffe4
    jmp io_store
io_read_joystick:
    lda $dc00
    eor #255
    and #31
    jmp io_store
io_read_memory:
    dec io_peek_pending
    lda io_peek_address
    sta io_source
    lda io_peek_address+1
    sta io_source+1
    ldy #0
    lda (io_source),y
    and io_peek_mask
io_store:
    ldx io_tape_x
    sta cow_tape,x
    rts

io_argument_counts: !byte 0,1,1,1,0,0,0,3,3,4,8,4,1,3,7
io_command_count = *-io_argument_counts
io_handlers:
    !word io_clear-1,io_border-1,io_background-1,io_character-1
    !word io_wait-1,io_keyboard-1,io_joystick-1,io_poke-1
    !word io_peek-1,io_upload-1,io_copy-1,io_fill-1
    !word io_line-1,io_decimal-1,io_raster_pair-1
io_copy_bulk_width: !byte 0
io_pending: !byte 0
io_argument_index: !byte 0
io_command: !byte 0
io_args: !fill 8, 0
io_selected: !byte 0
io_tape_x: !byte 0
io_peek_pending: !byte 0
io_peek_address: !word 0
io_peek_mask: !byte 0
io_stream_address: !word 0
io_stream_count: !word 0
