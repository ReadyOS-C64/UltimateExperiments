!source "ui/project_banking.inc"
* = desktop_installer
    jmp rp_image_install_named
!if * <> desktop_installer_nmi { !error "Installer NMI entry moved" }
    +desktop_project_nmi
!ifdef rp_app_api { !source "applib/rp_check_shim.inc" }
!source "appimage/rp_install_readyos.asm"
!if * > $ec00 { !error "Installer exceeds its RAM under KERNAL" }
