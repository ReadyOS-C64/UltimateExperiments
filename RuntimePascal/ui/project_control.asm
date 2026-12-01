!source "ui/app_actions.inc"
!source "ui/project_layout.inc"
!source "ui/companion.inc"
!source "ui/project_banking.inc"

rp_app_hosted = hosted
rp_reu_slots = 1
rp_reu_first_local_bank = 2       ; compiler overlays occupy physical banks 0 and 1

* = desktop_project_control
    jmp desktop_project_start
    jmp desktop_project_read_next
    jmp desktop_project_complete
    jmp desktop_project_select_compiler

!zone desktop_project_start
desktop_project_start:
    sta project_action
    ldx name_length
    beq .bad_name
    cpx #rp_image_max_name+1
    bcs .bad_name
    stx project_output_length
-   dex
    lda disk_name,x
    sta project_output,x
    txa
    bne -
    ldx desktop_project_name_length
    beq .bad_name
    cpx #rp_image_max_name+1
    bcs .bad_name
    stx project_manifest_length
-   dex
    lda desktop_project_name,x
    sta project_manifest,x
    txa
    bne -
    jsr desktop_project_save_compiler
    jsr host_source_drive
    jmp .read_worker
.bad_name:
    lda #desktop_app_consumed
    rts
.read_worker:
    +desktop_read_companion desktop_project_worker, desktop_worker_size, desktop_worker_sum, .worker_name, .worker_name_end, 12, .mounted, .unavailable
.mounted:
    jsr rp_reu_init
    bcs .no_bank
    lda #0
    jsr rp_reu_claim
    bcs .no_bank
    jsr rp_wide_begin_app
    jsr desktop_project_save_editor
    bne .backup_failed
    jsr host_source_drive
    stx rp_image_drive
    ldx project_manifest_length
    stx rp_image_name_length
-   dex
    lda project_manifest,x
    sta rp_image_name,x
    txa
    bne -
    jsr rp_wide_load_source
    bcc .manifest_read
    lda #desktop_project_bad_input
    jmp desktop_project_complete
.manifest_read:
    jsr desktop_project_parse_manifest
    bcs .bad_list
    jmp desktop_project_worker
.bad_list:
    lda #desktop_project_bad_list
    jmp desktop_project_complete
.backup_failed:
    lda #desktop_project_bad_dma
    jmp desktop_project_release
.unavailable:
    ldx #<.unavailable_text
    ldy #>.unavailable_text
    bne desktop_project_message
.no_bank:
    ldx #<.bank_text
    ldy #>.bank_text
    bne desktop_project_message
.worker_name:
!if hosted { !text "RPWORKH,S,R" } else { !text "RPWORKS,S,R" }
.worker_name_end:
.unavailable_text: !text 13,"PROJECT WORKER UNAVAILABLE",13,0
.bank_text: !text 13,"PROJECT NEEDS A FREE REU BANK",13,0

desktop_project_message:
    jsr say
desktop_project_done:
    jsr desktop_project_restore_compiler
    lda #desktop_app_consumed
    rts

!zone desktop_project_complete
desktop_project_complete:
    pha
    jsr desktop_project_restore_editor
    tax
    pla
    cpx #0
    beq +
    lda #desktop_project_bad_dma
+   cmp #0
    bne desktop_project_release
    lda desktop_project_reu_requested
    beq .format
    jsr desktop_project_stage_reu
    beq .format
    cmp #rp_wide_err_size
    bne +
    lda #desktop_project_reu_library_full
    bne desktop_project_release
+   lda #desktop_project_bad_reu_library
    bne desktop_project_release
.format:
    lda #rp_image_readyos
    ldx project_action
    cpx #desktop_project_basic
    bne +
    lda #rp_image_standalone
+   jsr rp_wide_prepare_app
    bcc .linked
    cmp #rp_wide_err_signature
    bne +
    lda #desktop_project_bad_signature
    bne desktop_project_release
+
    lda #desktop_project_bad_link
    bne desktop_project_release
.linked:
    ldx project_output_length
    stx rp_image_name_length
-   dex
    lda project_output,x
    sta rp_image_name,x
    txa
    bne -
!if hosted {
    lda project_action
    cmp #desktop_project_install
    bne .save
    jsr desktop_install_app
    jmp desktop_project_release
.save:
}
    jsr rp_image_save
desktop_project_release:
    pha
    lda #0
    jsr rp_reu_release
    bcc +
    pla
    lda #desktop_project_bad_dma
    bne .report
+   pla
.report:
    cmp #desktop_project_bad_input
    beq .show_filename
    cmp #desktop_project_bad_code
    beq .show_filename
    tax
    cmp #desktop_project_bad_list
    bcc .ordinary
    sec
    sbc #desktop_project_bad_list
    tax
    lda .project_failures_lo,x
    ldy .project_failures_hi,x
    tax
    jmp desktop_project_message
.ordinary:
    cpx #.outputs_end-.outputs_lo
    bcc +
    ldx #rp_image_err_io
+   lda .outputs_lo,x
    ldy .outputs_hi,x
    tax
    jmp desktop_project_message
.show_filename:
    cmp #desktop_project_bad_input
    beq .show_input
    jsr desktop_project_is_pascal
    bne .show_assembly
    ldx #<.pascal_error
    ldy #>.pascal_error
    bne .show_error
.show_assembly:
    ldx #<.code_error
    ldy #>.code_error
    bne .show_error
.show_input:
    ldx #<.input_error
    ldy #>.input_error
.show_error:
    jsr say
    lda #0
    ldx rp_image_name_length
    sta rp_image_name,x
    ldx #<rp_image_name
    ldy #>rp_image_name
    jsr say
    lda #13
    jsr $ffd2
    jmp desktop_project_done

.project_failures_lo: !byte <.bad_list,<.input_error,<.code_error,<.link_error,<.dma_error,<.signature_error,<.reu_library_error,<.reu_library_full
.project_failures_hi: !byte >.bad_list,>.input_error,>.code_error,>.link_error,>.dma_error,>.signature_error,>.reu_library_error,>.reu_library_full
; Disk writer status numbers. Success is shared with the installer.
.outputs_lo: !byte <.success,<.write_error,<.write_error,<.dma_error,<.write_error,<.exists
!if hosted { !byte <.slot,<.space,<.resources,<.write_error,<.full }
.outputs_end:
.outputs_hi: !byte >.success,>.write_error,>.write_error,>.dma_error,>.write_error,>.exists
!if hosted { !byte >.slot,>.space,>.resources,>.write_error,>.full }
.bad_list: !text 13,"PROJECT NEEDS 1-8 FILENAMES",13,0
.input_error: !text 13,"CANNOT READ PROJECT FILE ",0
.code_error: !text 13,"ASSEMBLY ERROR IN ",0
.pascal_error: !text 13,"PASCAL ERROR IN ",0
.link_error: !text 13,"PROJECT NEEDS MAIN AND ALL IMPORTS",13,0
.dma_error: !text 13,"PROJECT REU TRANSFER ERROR",13,0
.signature_error: !text 13,"PROJECT CALL SIGNATURE MISMATCH",13,0
.reu_library_error: !text 13,"PROJECT REU LIBRARY UNAVAILABLE",13,0
.reu_library_full: !text 13,"PROJECT REU LIBRARY DOES NOT FIT",13,0
.write_error: !text 13,"PROJECT PRG WRITE ERROR",13,0
.exists: !text 13,"APP FILE EXISTS",13,0
.success: !text 13,"PROJECT BUILD COMPLETE",13,0
!if hosted {
.slot: !text 13,"APP NAME OR SLOT IS INVALID",13,0
.full: !text 13,"READYOS APP CATALOG IS FULL",13,0
.space: !text 13,"NO FREE READYOS SNAPSHOT BANK",13,0
.resources: !text 13,"APP SLOT HAS DEPENDENCIES",13,0
}

!zone desktop_project_editor
diagnostic_bytes = source_error_offset+2-last_error
desktop_project_save_editor:
    ldx #phase_disk
    jsr sync_source_extension
    ldx #3
-   lda ptr,x
    sta .saved_zp,x
    dex
    bpl -
    lda edit_length
    sta .saved_length
    lda edit_length+1
    sta .saved_length+1
    tax
    inx                         ; include the NUL, including on a page boundary
    stx desktop_project_source_pages
    ldx #diagnostic_bytes-1
-   lda last_error,x
    sta .saved_diagnostics,x
    dex
    bpl -
    lda source_paging_hint
    sta .saved_hint
    lda #$90
    bne .transfer
desktop_project_restore_editor:
    lda .saved_length+1
    cmp #source_cpu_pages
    bcc +
    jsr park_source_pairs
+   lda #$91
    jsr .transfer
    pha
    lda #0
    sta source_parked
    lda .saved_length
    sta edit_length
    lda .saved_length+1
    sta edit_length+1
    ldx #diagnostic_bytes-1
-   lda .saved_diagnostics,x
    sta last_error,x
    dex
    bpl -
    lda .saved_hint
    sta source_paging_hint
    ldx #3
-   lda .saved_zp,x
    sta ptr,x
    dex
    bpl -
    pla
    rts
.transfer:
    ldx #>source
    ldy #>desktop_project_source_reu
    sec
    jmp desktop_project_dma
.saved_length: !word 0
.saved_diagnostics: !fill diagnostic_bytes,0
.saved_hint: !byte 0
.saved_zp: !fill 4,0

!zone desktop_project_compilers
desktop_project_select_compiler:
    jsr desktop_project_is_pascal
    beq .pascal
    jmp rp_wide_assemble
.pascal:
    jsr host_source_drive
    +desktop_read_companion desktop_project_pascal, desktop_pascal_size, desktop_pascal_sum, .file, .file_end, 12, .run, .unavailable
.run:
    +desktop_project_bank_in desktop_project_pascal_nmi
    jsr desktop_project_pascal
    +desktop_project_bank_out
    rts
.unavailable:
    lda #err_source_io
    rts
.file:
!if hosted { !text "RPPASCH,S,R" } else { !text "RPPASCS,S,R" }
.file_end:
desktop_project_is_pascal:
    ldx rp_image_name_length
    cpx #5
    bcc .other
    lda rp_image_name-4,x
    cmp #'.'
    bne .other
    lda rp_image_name-3,x
    cmp #'P'
    bne .other
    lda rp_image_name-2,x
    cmp #'A'
    bne .other
    lda rp_image_name-1,x
    cmp #'S'
    rts
.other:
    lda #1
    rts

!zone desktop_project_stage_reu
desktop_project_stage_reu:
    jsr host_source_drive
    lda project_action
    cmp #desktop_project_basic
    beq .read
    lda #<.hosted_file
    sta .file_low
    lda #>.hosted_file
    sta .file_high
    lda #<(desktop_project_pascal+desktop_reu_host_size)
    sta .limit_low
    lda #>(desktop_project_pascal+desktop_reu_host_size)
    sta .limit_high
    lda #desktop_reu_host_sum
    sta .expected_sum
.read:
    +desktop_read_companion_patchable desktop_project_pascal, desktop_reu_basic_size, desktop_reu_basic_sum, .basic_file, .basic_end, 12, .run, .unavailable, ~.file_low, ~.file_high, ~.limit_low, ~.limit_high, ~.expected_sum
.run:
    +desktop_project_bank_in desktop_project_pascal_nmi
    jsr desktop_project_pascal
    +desktop_project_bank_out
    cmp #0
    rts
.unavailable:
    lda #err_source_io
    rts
.basic_file:
!if hosted { !text "RPREUBH,S,R" } else { !text "RPREUBS,S,R" }
.basic_end:
.hosted_file:
!if hosted { !text "RPREUHH,S,R" } else { !text "RPREUHS,S,R" }

desktop_project_save_compiler:
    lda #>desktop_project_worker
    ldy #>desktop_project_compiler_backup
    bne .copy_pages
desktop_project_restore_compiler:
    +desktop_project_bank_in .nmi
    lda #>desktop_project_compiler_backup
    ldy #>desktop_project_worker
    jsr .copy_pages
    +desktop_project_bank_out
    rts
.copy_pages:
    sta .from
    sty .to
    +desktop_project_copy_workspace ~.from, ~.to
.nmi:
    +desktop_project_nmi

!source "appimage/rp_wide_project.asm"
!source "appimage/rp_wide_source.asm"
!source "appimage/rp_wide_app.asm"
!source "applib/rp_reu.asm"
!if hosted {
    desktop_install_project = 1
    !source "ui/install_mount.inc"
}

project_action: !byte 0
project_output_length: !byte 0
project_output: !fill rp_image_max_name,0
project_manifest_length: !byte 0
project_manifest: !fill rp_image_max_name,0
!if * > desktop_project_control_end { !error "Project controller overlaps its disk reader" }
