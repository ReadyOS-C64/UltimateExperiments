; Mounted over the menu after the file form has closed. The canonical DLL
; reader in Disk still owns $5600-$58ff and the relocated reader uses $5500.
!source "ui/app_actions.inc"
!if hosted {
    !source "ui/companion.inc"
    !source "ui/project_banking.inc"
}

rp_image_buffer = $5900
rp_image_cpu_object = object
!if hosted {
    rp_image_installer = 1
    rp_image_control_buffer = $5a00
}

* = $4900
!zone desktop_export_application
    sta .action
    ldx name_length
    beq .io
    cpx #rp_image_max_name+1
    bcs .io
    stx rp_image_name_length
-   dex
    lda disk_name,x
    sta rp_image_name,x
    txa
    bne -
!if hosted {
    lda .action
    cmp #desktop_app_install
    beq .install
}
    jsr host_source_drive
    stx rp_image_drive
    ldy #rp_image_standalone
    lda .action
    cmp #desktop_app_basic
    beq +
    ldy #rp_image_readyos
+   tya
    jsr rp_image_export_named
    cmp #0
    beq .saved
    cmp #rp_image_err_module
    beq .bad_module
    cmp #rp_image_err_exists
    beq .exists
.io:
    ldx #<.io_message
    ldy #>.io_message
    bne .say
.saved:
    ldx #<.saved_message
    ldy #>.saved_message
    bne .say
.bad_module:
    ldx #<.module_message
    ldy #>.module_message
    bne .say
.exists:
    ldx #<.existing_message
    ldy #>.existing_message
.say:
    jsr say
    lda #desktop_app_consumed
    rts

!if hosted {
.install:
    lda #rp_image_readyos
    jsr rp_image_prepare_named
    bcs .install_result
    jsr desktop_install_app
    bcc .installed
.install_result:
    cmp #rp_image_err_module
    beq .bad_module
    cmp #rp_image_err_slot
    beq .slot
    cmp #rp_image_err_space
    beq .space
    cmp #rp_image_err_resources
    beq .dependent
    cmp #rp_image_err_catalog_full
    beq .full
    ldx #<.install_error_message
    ldy #>.install_error_message
    bne .say
.slot:
    ldx #<.slot_message
    ldy #>.slot_message
    bne .say
.space:
    ldx #<.space_message
    ldy #>.space_message
    bne .say
.dependent:
    ldx #<.dependency_message
    ldy #>.dependency_message
    bne .say
.full:
    ldx #<.full_message
    ldy #>.full_message
    bne .say
.installed:
    ldx #<.installed_message
    ldy #>.installed_message
    bne .say
.installed_message: !text 13,"READYOS APP INSTALLED",13,0
.slot_message: !text 13,"APP NAME OR SLOT IS INVALID",13,0
.full_message: !text 13,"READYOS APP CATALOG IS FULL",13,0
.space_message: !text 13,"NO FREE READYOS SNAPSHOT BANK",13,0
.dependency_message: !text 13,"APP SLOT HAS DEPENDENCIES",13,0
.install_error_message: !text 13,"READYOS INSTALL ERROR",13,0
}

.action: !byte 0
.saved_message: !text 13,"APP PRG SAVED",13,0
.module_message: !text 13,"APP NEEDS A SELF-CONTAINED MAIN",13,0
.existing_message: !text 13,"APP FILE EXISTS",13,0
.io_message: !text 13,"APP WRITE ERROR",13,0

!source "appimage/rp_appimage.asm"
!source "appimage/rp_export_legacy.asm"
!if hosted {
    desktop_install_project = 0
    !source "ui/install_mount.inc"
}
!if * > $5500 { !error "Application exporter overlaps its relocated reader" }
