!source "ui/app_actions.inc"
!source "ui/project_layout.inc"

rp_image_buffer = $7d00
rp_wide_metadata = $7ce0

* = desktop_project_worker
!zone desktop_project_compile
    lda #$90
    jsr .transfer_controller
    beq .next
    lda #desktop_project_bad_dma
    bne .finish
.next:
    jsr desktop_project_next
    cmp #desktop_project_eof
    beq .finished
    cmp #0
    bne .finish
    jsr desktop_project_compile_module
    pha
    lda #$91
    jsr .transfer_controller
    tax
    pla
    cpx #0
    bne .dma_error
    cmp #0
    beq .next
    lda #desktop_project_bad_code
    bne .finish
.finished:
    lda #0
.finish:
    jmp desktop_project_finish
.dma_error:
    ; A valid lease and in-bank extent guarantee the fetch on working REU
    ; hardware. If that fails, the controller in CPU RAM may be gone.
    ldx #<.transfer_error
    ldy #>.transfer_error
    jsr say
    lda #desktop_app_consumed
    rts
.transfer_error: !text 13,"PROJECT REU TRANSFER ERROR",13,0

.transfer_controller:
    ldx #>desktop_project_control
    ldy #>desktop_project_control_reu
    clc
    jmp desktop_project_dma

; A is the REU command, X/Y the CPU/REU page, C=0 selects the controller
; extent. C=1 uses desktop_project_source_pages in the source extent.
desktop_project_dma:
    pha
    stx dma_c64+1
    sty dma_reu+1
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    lda rp_wide_bank
    sta dma_reu+2
    lda #>(desktop_project_control_end-desktop_project_control)
    bcc +
    lda desktop_project_source_pages
+   sta dma_len+1
    pla
    jsr dma
    lda $df00
    and #$40
    eor #$40
    rts

desktop_project_source_pages: !byte 0

!source "appimage/rp_appimage.asm"
!source "appimage/rp_wide_link.asm"
!source "appimage/rp_wide_asm.asm"
!if * > rp_wide_metadata { !error "Project worker overlaps its metadata" }
!if rp_wide_reference_base+rp_wide_reference_limit*32 > desktop_project_source_reu { !error "Saved source overlaps linker records" }
!if desktop_project_source_reu+source_pages*$100 > desktop_project_control_reu { !error "Saved source overlaps controller" }
!if desktop_project_control_reu+desktop_project_control_end-desktop_project_control > rp_wide_provider_exports { !error "Saved controller overlaps library exports" }
