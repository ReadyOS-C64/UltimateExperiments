; X is the unsigned tape index. Save it across KERNAL I/O calls.
cow_char:
    stx cow_io_index
    lda cow_tape,x
    beq cow_char_in
    cmp #10                     ; COW's newline is the C64 screen editor's RETURN.
    bne +
    lda #13
+
    jsr $ffd2
    ldx cow_io_index
    rts
cow_char_in:
    jsr $ffcf
    ldx cow_io_index
    cmp #13
    bne cow_char_store
    lda #10
    sta cow_tape,x
    rts
cow_char_store:
    sta cow_tape,x
cow_char_rest:
    jsr $ffcf
    cmp #13
    bne cow_char_rest
    ldx cow_io_index
    rts

cow_save:
    lda cow_saved_valid
    beq cow_save_store
    lda cow_saved
    sta cow_tape,x
    lda #0
    sta cow_saved_valid
    rts
cow_save_store:
    lda cow_tape,x
    sta cow_saved
    inc cow_saved_valid
    rts

cow_saved: !byte 0
cow_saved_valid: !byte 0
cow_io_index: !byte 0
cow_tape: !fill 256, 0
