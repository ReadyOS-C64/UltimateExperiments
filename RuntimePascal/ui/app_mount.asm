desktop_app_reader = desktop_project_control_end
!if $4900+desktop_app_size > desktop_app_reader { !error "App tools cross their reader" }
!if $4900+desktop_project_size > desktop_app_reader { !error "Project tools cross their reader" }

!zone desktop_app_mount
desktop_mount_app:
    pha
    cmp #desktop_project_basic
    bcc .copy_reader
    ldx project_name_length
    stx desktop_project_name_length
-   dex
    lda project_name,x
    sta desktop_project_name,x
    txa
    bne -
.copy_reader:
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
    cmp #desktop_project_basic
    bcc .read
    lda #<.project_file
    sta .file_low
    lda #>.project_file
    sta .file_high
    lda #<($4900+desktop_project_size)
    sta .limit_low
    lda #>($4900+desktop_project_size)
    sta .limit_high
    lda #desktop_project_sum
    sta .expected_sum
.read:
    +desktop_read_companion_patchable $4900, desktop_app_size, desktop_app_sum, .filename, .filename_end, 12, .ready, .unavailable, ~.file_low, ~.file_high, ~.limit_low, ~.limit_high, ~.expected_sum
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
+   lda #desktop_app_consumed
    rts
.filename:
!if desktop_hosted {
    !text "RPEXPH,S,R"
} else {
    !text "RPEXPS,S,R"
}
.filename_end:
.project_file:
!if desktop_hosted { !text "RPPRJH,S,R" } else { !text "RPPRJS,S,R" }
!if *-.project_file <> .filename_end-.filename { !error "App companion names must have equal length" }
.message: !text 13,"APP EXPORT TOOLS UNAVAILABLE",13,0
.action: !byte 0
desktop_app_reader_end:
}
!if desktop_app_reader_end-desktop_app_reader > $ff { !error "App reader grew past one page" }
