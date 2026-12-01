; Read a disk SEQ file into the compiler source buffer for rp_wide_assemble.
; Use rp_image_name, rp_image_name_length, and rp_image_drive. Returns
; A=0/carry clear or a compiler error with carry set. Once reading starts,
; a failure leaves an empty source buffer. The caller owns editor state.
!zone rp_wide_load_source
.data_error:
    jsr .close_data
.open_error:
    lda #err_source_io
.close_command:
    pha
    lda #rp_image_command_channel
    jsr $ffc3                     ; CLOSE
    pla
    cmp #1
    rts
.io:
    lda #err_source_io
    sec
    rts

rp_wide_load_source:
    jsr rp_image_validate_filename
    bcs .io
    jsr rp_image_open_command
    bcs .io
    lda #'S'
    ldy #'R'
    jsr rp_image_open_data_mode
    bcs .open_error
    jsr rp_image_check_dos
    bcs .data_error
    ldx #rp_image_data_channel
    jsr $ffc6                     ; CHKIN
    bcs .data_error

    jsr .clear_source
    sta .skip_lf
    lda #>source
    sta .write+2
.next:
    jsr $ffcf                     ; CHRIN
    pha
    jsr $ffb7                     ; READST
    sta .status
    and #$bf
    bne .read_error
    pla
    cmp #10
    bne .non_lf
    ldx .skip_lf
    bne .done_byte
    lda #13
    bne .store
.non_lf:
    ldx #0
    stx .skip_lf
    cmp #13
    bne .tab
    inc .skip_lf
    bne .store
.tab:
    cmp #9
    bne +
    lda #32
+   cmp #32
    bcc .invalid
    cmp #127
    bcs .invalid
.store:
    ldx edit_length
    cpx #$ff
    bne .put
    ldy edit_length+1
    cpy source_limit_page
    beq .full
.put:
    jsr .put_byte
    inc edit_length
    bne .done_byte
    inc edit_length+1
    inc .write+2
    lda .write+2
    cmp #>source_extension
    bne .done_byte
    jsr park_source_pairs
.done_byte:
    bit .status
    bvc .next
    ldx edit_length
    lda #0
    jsr .put_byte
    jsr .close_data
    jsr rp_image_check_dos
    bcs +
    jmp .close_command
+
    lda #err_source_io
    bne .clear_failed
.read_error:
    pla
    lda #err_source_io
    bne .abort_read
.invalid:
    lda #err_source_text
    bne .abort_read
.full:
    lda #err_limit
.abort_read:
    pha
    jsr .close_data
    pla
.clear_failed:
    pha
    jsr .clear_source
    pla
    jmp .close_command

.put_byte:
.write:
    sta source,x
    rts
.clear_source:
    lda #0
    sta source
    sta source_parked
    sta edit_length
    sta edit_length+1
    rts
.close_data:
    jsr $ffcc                     ; CLRCHN
    lda #rp_image_data_channel
    jmp $ffc3

.skip_lf: !byte 0
.status: !byte 0
