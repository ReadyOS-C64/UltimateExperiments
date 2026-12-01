; Read a normalized manifest at source into bounded filename records. The
; first entry is the main module. Each nonempty line is a disk SEQ name.
!zone desktop_project_manifest
desktop_project_parse_manifest:
    lda #0
    sta .count
    sta desktop_project_reu_requested
    lda #>source
    sta ptr+1
    ldx #0
    stx ptr
    ldy #0
.line:
    lda (ptr),y
    bne +
    jmp .done
+
    cmp #13
    beq .newline
    cmp #'@'
    beq .library
    lda .count
    cmp #rp_wide_slots
    bcs .invalid
    tay
    txa
    sta .offsets,y
    ldy #0
    lda #0
    sta .length
.char:
    lda (ptr),y
    beq .end_name
    cmp #13
    beq .end_name
    cmp #'a'
    bcc .append
    cmp #'z'+1
    bcs .append
    and #$df
.append:
    sta .names,x
    inx
    inc .length
    lda .length
    cmp #rp_image_max_name+1
    bcs .invalid
    jsr .advance
    jmp .char
.end_name:
    lda #0
    sta .names,x
    inx
    inc .count
    jmp .line
.newline:
    jsr .advance
    jmp .line
.library:
    lda desktop_project_reu_requested
    bne .invalid
    ldy #1
-   lda (ptr),y
    and #$df
    cmp .reu_name-1,y
    bne .invalid
    iny
    cpy #4
    bcc -
    lda (ptr),y
    beq .enable_library
    cmp #13
    bne .invalid
.enable_library:
    inc desktop_project_reu_requested
    tya
    clc
    adc ptr
    sta ptr
    bcc +
    inc ptr+1
+   ldy #0
    jmp .line
.done:
    lda .count
    beq .invalid
    clc
    rts
.invalid:
    sec
    rts
.advance:
    inc ptr
    bne +
    inc ptr+1
+   rts

desktop_project_read_next:
    ldx rp_wide_count
    cpx .count
    bcs .eof
    ldy .offsets,x
    ldx #0
-   lda .names,y
    beq .read
    sta rp_image_name,x
    iny
    inx
    bne -
.read:
    stx rp_image_name_length
    jsr rp_wide_load_source
    bcc .done_read
    lda #desktop_project_bad_input
.done_read:
    rts
.eof:
    lda #desktop_project_eof
    rts

.length: !byte 0
.reu_name: !text "REU"
desktop_project_reu_requested: !byte 0
.count: !byte 0
.offsets: !fill rp_wide_slots,0
.names: !fill rp_wide_slots*(rp_image_max_name+1),0
