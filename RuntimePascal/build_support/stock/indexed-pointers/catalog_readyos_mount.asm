; The existing decoder installs this trampoline in the six-page Link loan.
; Both old validator entry offsets stay valid. Move the driver to Buffer
; before the new validator can overwrite this staging area.
* = link_validator_ram
!fill validate_code_at_overlay-*,0
    ldy #<validate_code_at_overlay
    bne mount_catalog_driver
!fill validate_code_end_overlay-*,0
    ldy #<validate_code_end_overlay

mount_catalog_driver:
    pha
    txa
    pha
    tya
    pha
    jsr prepare_catalog_buffer-catalog_native_link_ram+catalog_boot_image
    lda #$90
    jsr dma
    ldx #0
-   lda catalog_boot_image,x
    sta catalog_native_link_ram,x
    lda catalog_boot_image+$100,x
    sta catalog_native_link_ram+$100,x
    inx
    bne -
    pla
    tay
    pla
    tax
    pla
    jmp catalog_native_link_ram

!fill link_validator_ram+$100-*,0
catalog_boot_image:
!pseudopc catalog_native_link_ram {
    jsr catalog_native_link
    php
    pha
    jsr prepare_catalog_buffer
    ; DMA overwrites this code. Return through the resident PLA/PLP/RTS
    ; before the ordinary Link wrapper restores its six pages.
    lda #>(restore_overlay_result-1)
    pha
    lda #<(restore_overlay_result-1)
    pha
    lda #$91
    jmp dma

prepare_catalog_buffer:
    lda #>catalog_native_link_ram
    sta dma_c64+1
    lda #>catalog_buffer_backup_reu
    ldy #2
    jmp prepare_snapshot_pages

    !source "catalog_native_link.asm"
    !source "catalog_dispatch.asm"
    !if * > catalog_native_link_limit { !error "catalog driver exceeds the Buffer loan" }
    !fill catalog_native_link_limit-*,0
}
