; Build and select a legacy DLL, load phase_disk, and select an owned REU
; extent in rp_image_bank/rp_image_offset. Pass the Main ordinal in A.
; ReadyOS accepts optional Resume and Suspend ordinals in the fields below.
; All callbacks are parameterless. Return status follows rp_image_save.

!source "applib/rp_app.inc"

rp_image_err_module = 9
rp_image_legacy_code = rp_image_start+$100
rp_image_legacy_state = rp_image_legacy_code-state_width

; Look up Main and any ReadyOS lifecycle callbacks in the selected unit.
; A selects the output format. Keep the ordinal entry points for callers
; that already selected an export through the shell.
!zone rp_image_named
rp_image_export_named:
    jsr rp_image_prepare_named
    bcc .save
    rts
.save:
    jmp rp_image_save

rp_image_prepare_named:
    php
    cld
    jsr rp_image_link_named
    bcs .rejected
    plp
    clc
    rts
.rejected:
    plp
    sec
    rts

rp_image_link_named:
    cmp #rp_image_standalone+1
    bcs .bad_format
    sta rp_image_format
    ldx current_slot
    cpx #max_modules
    bcs .missing_main
    lda module_export_counts,x
    beq .missing_main
    cmp #max_exports+1
    bcs .missing_main
    lda aux
    pha
    lda aux+1
    pha
    ldx #<(.main-8)
    ldy #>(.main-8)
    jsr .lookup
    bcs .restore
    sta rp_image_legacy_entry
    lda rp_image_format
    bne .restore
    ldx #<(.resume-8)
    ldy #>(.resume-8)
    jsr .lookup
    sta rp_image_legacy_resume
    ldx #<(.suspend-8)
    ldy #>(.suspend-8)
    jsr .lookup
    sta rp_image_legacy_suspend
    clc
.restore:
    pla
    sta aux+1
    pla
    sta aux
    bcs .missing_main
    lda rp_image_legacy_entry
    ldy rp_image_format
    bne .standalone
    jmp rp_image_prepare_legacy_readyos
.standalone:
    jmp rp_image_prepare_legacy
.bad_format:
    lda #rp_image_err_extent
    rts
.missing_main:
    lda #rp_image_err_module
    sec
    rts
.lookup:
    stx aux
    sty aux+1
    ldx current_slot
    jsr lookup_export_name
    bcs .absent
    txa
    and #max_exports-1
    rts
.absent:
    lda #$ff
    rts
.main: !text "main",0,0,0,0
.resume: !text "resume",0,0
.suspend: !text "suspend",0

!zone rp_image_export_legacy
rp_image_export_legacy_readyos:
    jsr rp_image_prepare_legacy_readyos
    bcc .write
    rts
rp_image_export_legacy:
    jsr rp_image_prepare_legacy
    bcs .error
.write:
    jmp rp_image_save
.error:
    rts

; Stage just the independent image when a caller already owns disk I/O.
rp_image_prepare_legacy_readyos:
    ldx #rp_image_readyos
    beq .prepare
rp_image_prepare_legacy:
    ldx #rp_image_standalone
.prepare:
    stx rp_image_format
    php
    cld
    jsr rp_image_link_legacy
    bcs .rejected
    plp
    clc
    rts
.rejected:
    plp
    sec
    rts

!zone rp_image_link_legacy
rp_image_link_legacy:
    sta rp_image_legacy_entry
    lda current_slot
    cmp #max_modules
    bcc +
    jmp .invalid
+   lda #0
    sta disk_prefix
    jsr stage_saved_object
    bcs .invalid
    lda m_imports
    bne .invalid
    ; Versions 7-12 cover the original scalar and procedure contracts.
    lda magic+2
    cmp #7
    bcc .invalid
    cmp #object_procedure+2
    bcs .invalid
    lda rp_image_legacy_entry
    jsr rp_image_legacy_target_address
    bcs .invalid
    sta rp_image_legacy_target
    sty rp_image_legacy_target+1
    lda rp_image_format
    bne .size
    lda rp_image_legacy_resume
    jsr rp_image_legacy_optional_target
    bcs .invalid
    sta rp_image_legacy_resume_target
    sty rp_image_legacy_resume_target+1
    lda rp_image_legacy_suspend
    jsr rp_image_legacy_optional_target
    bcs .invalid
    sta rp_image_legacy_suspend_target
    sty rp_image_legacy_suspend_target+1

    ; One header page plus the object's optional second code page.
.size:
    ldx magic+2
    dex
    txa
    and #1
    clc
    adc #1
    sta rp_image_size+1
    lda m_size
    sta rp_image_size
    jsr rp_image_validate_extent
    bcs .done
!ifndef rp_image_cpu_object {
    jsr rp_image_probe_reu
    bcs .done
}
    jsr load_relocations
    bcs .invalid
    jsr rp_image_legacy_validate_fixups
    bcs .invalid
    jsr rp_image_legacy_fixup
    jmp rp_image_legacy_stage
.invalid:
    lda #rp_image_err_module
    sec
.done:
    rts

!zone rp_image_legacy_target_address
rp_image_legacy_optional_target:
    cmp #$ff
    bne rp_image_legacy_target_address
    lda #<rp_image_legacy_noop
    ldy #>rp_image_legacy_noop
    clc
    rts

rp_image_legacy_target_address:
    cmp m_exports
    bcs .invalid
    tay
    ldx .export_offsets,y
    lda exports+8,x
    cmp #type_byte
    beq .entry
    cmp #type_word
    beq .entry
    cmp #type_procedure
    bne .invalid
.entry:
    lda m_entry_pages
    and slot_bits,y
    beq +
    lda #1
+   clc
    adc #>rp_image_legacy_code
    tay
    lda exports+9,x
    rts
.invalid:
    sec
    rts
.export_offsets:
!for rp_image_export_ordinal, 0, max_exports-1 { !byte 10*rp_image_export_ordinal }

!zone rp_image_legacy_validate_fixups
rp_image_legacy_validate_fixups:
    ldx #0
.next:
    cpx relocation_end
    beq .valid
    lda reloc_work+1,x
    and #$ff-rel_second_page
    beq .advance
    cmp #rel_local_call
    beq .advance
    cmp #rel_jump
    beq .advance
    cmp #rel_image_word
    beq .advance
    cmp #rel_near_var
    beq .advance
    cmp #rel_word_inc
    beq .advance
    cmp #rel_image_high
    bne .invalid
.advance:
    inx
    inx
    bne .next
.valid:
    clc
    rts
.invalid:
    sec
    rts

!zone rp_image_legacy_fixup
rp_image_legacy_fixup:
    lda ptr
    pha
    lda ptr+1
    pha
    ldx #0
.next:
    cpx relocation_end
    beq .done
    lda reloc_work,x
    sta ptr
    lda reloc_work+1,x
    and #rel_second_page
    beq .first
    lda #>object_extension
    bne .page
.first:
    lda #>object
.page:
    sta ptr+1
    ldy #0
    lda reloc_work+1,x
    and #$ff-rel_second_page
    cmp #rel_image_high
    beq .high
    cmp #rel_near_var
    beq .near
    cmp #rel_word_inc
    beq .word_inc
    iny
.high:
    lda (ptr),y
    clc
    adc #>rp_image_legacy_code
    sta (ptr),y
.advance:
    inx
    inx
    jmp .next
.word_inc:
    lda (ptr),y
    clc
    adc #<rp_image_legacy_state+1
    ldy #5
    sta (ptr),y
    iny
    lda #>rp_image_legacy_state
    sta (ptr),y
    ldy #0
.near:
    lda (ptr),y
    clc
    adc #<rp_image_legacy_state
    sta (ptr),y
    iny
    lda #>rp_image_legacy_state
    sta (ptr),y
    jmp .advance
.done:
    pla
    sta ptr+1
    pla
    sta ptr
    rts

!zone rp_image_legacy_stage
rp_image_legacy_stage:
    jsr rp_image_reset_cursor
    ldx #0
    txa
.clear:
    sta rp_image_buffer,x
    inx
    bne .clear
    sta rp_image_chunk
    lda rp_image_format
    beq .readyos
    lda #$d8                       ; CLD before entering compiled code
    sta rp_image_buffer
    lda #$4c                       ; tail call preserves BASIC's return
    sta rp_image_buffer+1
    lda rp_image_legacy_target
    sta rp_image_buffer+2
    lda rp_image_legacy_target+1
    sta rp_image_buffer+3
    jmp .header_done
.readyos:
    ldx #0
.copy_entry:
    lda rp_image_legacy_readyos_start,x
    sta rp_image_buffer,x
    inx
    cpx #rp_image_legacy_readyos_end-rp_image_legacy_readyos_start
    bne .copy_entry
    lda rp_image_legacy_target
    sta rp_image_buffer+rp_image_legacy_call_main+1-rp_image_start
    lda rp_image_legacy_target+1
    sta rp_image_buffer+rp_image_legacy_call_main+2-rp_image_start
    lda rp_image_legacy_resume_target
    sta rp_image_buffer+rp_image_legacy_call_resume+1-rp_image_start
    lda rp_image_legacy_resume_target+1
    sta rp_image_buffer+rp_image_legacy_call_resume+2-rp_image_start
    lda rp_image_legacy_suspend_target
    sta rp_image_buffer+rp_image_legacy_call_suspend+1-rp_image_start
    lda rp_image_legacy_suspend_target+1
    sta rp_image_buffer+rp_image_legacy_call_suspend+2-rp_image_start
.header_done:
!ifdef rp_image_cpu_object {
    !if (rp_image_cpu_object <> object) | (object_extension <> object+$100) { !error "CPU export must use the relocated object pages" }
    clc
    rts
} else {
    jsr rp_image_legacy_stash
    bcs .done
    jsr rp_image_advance_page
    lda #>object
    sta .load+2
.next_page:
    jsr rp_image_page_size
    ldx #0
.copy:
.load:
    lda object,x
    sta rp_image_buffer,x
    inx
    cpx rp_image_chunk
    bne .copy
    jsr rp_image_legacy_stash
    bcs .done
    inc .load+2
    jsr rp_image_advance_page
    bne .next_page
.done:
    rts

rp_image_legacy_stash:
    php
    sei
    lda rp_image_cursor
    sta $df04
    lda rp_image_cursor+1
    sta $df05
    lda rp_image_bank
    sta $df06
    lda #$90
    jsr rp_image_dma
    plp
    cmp #1
    rts
}

rp_image_legacy_entry: !byte 0
rp_image_legacy_resume: !byte $ff
rp_image_legacy_suspend: !byte $ff
rp_image_legacy_target: !word 0
rp_image_legacy_resume_target: !word 0
rp_image_legacy_suspend_target: !word 0

rp_image_legacy_readyos_start:
!pseudopc rp_image_start {
    +rp_app_readyos_entry rp_image_legacy_call_main, rp_image_legacy_call_resume, rp_image_legacy_call_suspend, ~rp_image_legacy_return, ~rp_image_legacy_no_host, ~rp_image_legacy_cookie
rp_image_legacy_call_main:
    jmp $ffff
rp_image_legacy_call_resume:
    jmp $ffff
rp_image_legacy_call_suspend:
    jmp $ffff
rp_image_legacy_noop:
    rts
    !if * > rp_image_legacy_state { !error "ReadyOS entry overlaps Pascal state" }
}
rp_image_legacy_readyos_end:
