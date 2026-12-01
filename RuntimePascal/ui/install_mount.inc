!source "appimage/rp_install_layout.inc"
!ifndef desktop_installer { desktop_installer = $e000 }
!ifndef desktop_installer_nmi { desktop_installer_nmi = desktop_installer+3 }

!zone desktop_install_app
desktop_install_app:
    jsr host_source_drive
    stx rp_image_drive
    +desktop_read_companion desktop_installer, desktop_install_size, desktop_install_sum, .file, .file_end, 12, .run, .unavailable
.run:
    +desktop_project_bank_in desktop_installer_nmi
    jsr desktop_installer
    +desktop_project_bank_out
    cmp #1
    rts
.unavailable:
    lda #rp_image_err_io
    sec
    rts
.file:
!if desktop_install_project { !text "RPINPH,S,R" } else { !text "RPINSH,S,R" }
.file_end:
