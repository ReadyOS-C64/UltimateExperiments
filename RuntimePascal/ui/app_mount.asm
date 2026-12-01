desktop_app_reader = $5500
!if $4900+desktop_app_size > desktop_app_reader { !error "App tools cross their reader" }

!zone desktop_app_mount
desktop_mount_app:
    pha
    ldx #0
.copy:
    lda desktop_app_reader_seed,x
    sta desktop_app_reader,x
    inx
    cpx #desktop_app_reader_end-desktop_app_reader
    bne .copy
    ldx file_drive
    jmp desktop_app_reader

desktop_app_reader_seed:
!pseudopc desktop_app_reader {
    pla
    sta .action
    +desktop_read_companion $4900, desktop_app_size, desktop_app_sum, .filename, .filename_end, 12, .ready, .unavailable
.ready:
    lda .action
    jmp $4900
.unavailable:
    ldx #0
-   lda .message,x
    beq +
    jsr $ffd2
    inx
    bne -
+   rts
.filename:
!if desktop_hosted {
    !text "RPEXPH,S,R"
} else {
    !text "RPEXPS,S,R"
}
.filename_end:
.message: !text 13,"APP EXPORT TOOLS UNAVAILABLE",13,0
.action: !byte 0
desktop_app_reader_end:
}
!if desktop_app_reader_end-desktop_app_reader > $ff { !error "App reader grew past one page" }
