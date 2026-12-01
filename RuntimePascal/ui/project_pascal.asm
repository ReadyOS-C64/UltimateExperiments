!source "ui/project_layout.inc"
!source "ui/project_banking.inc"

rp_image_buffer = desktop_project_pascal_buffer
rp_wide_metadata = desktop_project_pascal_metadata
!source "appimage/rp_appimage_layout.inc"

* = desktop_project_pascal
    jmp desktop_compile_pascal
!if * <> desktop_project_pascal_nmi { !error "Project NMI entry moved" }
    +desktop_project_nmi

!zone desktop_compile_pascal
desktop_compile_pascal:
    ldx #rp_wide_link_data_end-rp_wide_length-1
-   lda desktop_main_link,x
    sta rp_wide_length,x
    dex
    bpl -
    ldx #rp_wide_name_data_end-rp_wide_reference_count-1
-   lda desktop_main_names,x
    sta rp_wide_reference_count,x
    dex
    bpl -

    lda $01
    and #$f8                     ; expose the second copy beneath I/O
    sta $01
    lda #>desktop_project_worker
    ldy #>desktop_project_worker_backup
    jsr .copy_pages
    lda $01
    ora #5
    sta $01
    lda #>desktop_project_compiler_backup
    ldy #>desktop_project_worker
    jsr .copy_pages

    ldy #2
-   lda overlay_load,y
    sta .load_entry,y
    dey
    bpl -
    lda #$4c
    sta overlay_load
    lda #<.load_phase
    sta overlay_load+1
    lda #>.load_phase
    sta overlay_load+2
    lda #0
    sta term_paging
    sta source_diagnostic
    sta last_error
    lda #phase_parse
    jsr compile_candidate
    sta .status
    jsr .restore_loader
    lda #0
    sta term_paging
    lda #$ff
    sta active_overlay

    lda $01
    and #$f8
    sta $01
    lda #>desktop_project_worker_backup
    ldy #>desktop_project_worker
    jsr .copy_pages
    lda $01
    ora #5
    sta $01

    ldx #rp_wide_link_data_end-rp_wide_length-1
-   lda rp_wide_length,x
    sta desktop_main_link,x
    dex
    bpl -
    ldx #rp_wide_name_data_end-rp_wide_reference_count-1
-   lda rp_wide_reference_count,x
    sta desktop_main_names,x
    dex
    bpl -

    ; The caller's next instruction is in the controller that Parse
    ; and Emit just overwrote. Reload it before returning to that code.
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    lda #>desktop_project_control
    sta dma_c64+1
    lda #>desktop_project_control_reu
    sta dma_reu+1
    lda rp_wide_bank
    sta dma_reu+2
    lda #>(desktop_project_control_end-desktop_project_control)
    sta dma_len+1
    lda #$91
    jsr dma
    lda .status
    rts

; The usual candidate path installs all the stock Parse and Emit loans.
; Intercept only the handoff to the assembled Emit entry, after its load.
.load_phase:
    cmp #phase_emit
    beq .load_emit
    cmp active_overlay
    jmp overlay_load+3
.load_emit:
    jsr .restore_loader
    lda #phase_emit
    jsr overlay_load
    bcs .load_done
    ldy #2
-   lda window,y
    sta .emit_entry,y
    dey
    bpl -
    lda #$4c
    sta window
    lda #<.emit
    sta window+1
    lda #>.emit
    sta window+2
    clc
.load_done:
    rts
.emit:
    ldy #2
-   lda .emit_entry,y
    sta window,y
    dey
    bpl -
    jmp rp_wide_pascal_emit
.restore_loader:
    ldy #2
-   lda .load_entry,y
    sta overlay_load,y
    dey
    bpl -
    rts

.copy_pages:
    sta .from
    sty .to
    +desktop_project_copy_workspace ~.from, ~.to

.load_entry: !fill 3,0
.emit_entry: !fill 3,0
.status: !byte 0

rp_image_chunk: !byte 0
!source "appimage/rp_appimage_dma.asm"
!source "appimage/rp_wide_link.asm"
!source "appimage/rp_wide_names.asm"
!source "appimage/rp_wide_pascal.asm"
!if * > desktop_project_pascal_end { !error "Pascal worker exceeds its RAM under KERNAL" }
