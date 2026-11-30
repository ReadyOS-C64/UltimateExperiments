!zone standalone_shell
entry:
    cld
    lda #142
    jsr $ffd2
    jsr host_reu_claim
    bcs .startup_failed
!if hosted {
    lda resume_cookie
    cmp #$a7
    beq .resume
}
    jsr runtime_init
    bcc .start
.startup_failed:
    ldx #<no_reu
    ldy #>no_reu
    jsr say
    jmp host_leave
.start:
!if hosted {
    lda #$a7
    sta resume_cookie
}
    lda #0
    sta editor_find_length
    ldx #<banner
    ldy #>banner
!if hosted {
    jmp .welcome
.resume:
    jsr restore_high_helpers
    lda #$ff
    sta active_overlay
    ldx #<resumed
    ldy #>resumed
.welcome:
}
    jsr say
    ldx #shell_help_descriptor
    jsr overlay_descriptor
    lda #<shell_help_packed_ram
    sta dma_c64
    lda #>shell_help_packed_ram
    sta dma_c64+1
    lda #$91
    jsr dma
    jsr unpack_staged_block
    ldx #<load_stage
    ldy #>load_stage
    jsr say
shell_poll:
    jsr $ffe4                    ; GETIN
    beq shell_poll
.dispatch:
    jsr find_shell_command
    bcc .edit_key
    tay
    lda shell_actions+1,x
    sta dispatch_command+1
    lda shell_actions+2,x
    sta dispatch_command+2
    tya
dispatch_command:
    jmp $ffff
.edit_key:
    cmp #key_edit
    beq .edit
    cmp #key_edit_error
    beq .edit
    cmp #$14
    beq .edit
    cmp #13
    beq .edit
    cmp #32
    bcc shell_poll
    cmp #$60
    bcs shell_poll
.edit:
    pha
    lda #phase_edit
    jsr overlay_load
    pla
    jsr window
    cmp #$85
    beq .editor_build
    cmp #$86
    beq .editor_run
    cmp #key_update_source
    beq .editor_save
    cmp #0
    bne .dispatch               ; A modal editor command returns here.
    jmp shell_poll
.editor_build:
    jsr build_editor_source
    lda #0                      ; reopen the editor with the build result
    beq .edit
.editor_run:
    jsr run_current
    sta editor_run_low
    lda #$86                    ; restore editor code and repaint the footer
    bne .edit
.editor_save:
    jsr disk_current
    lda #key_update_source       ; reopen with the save result and same caret
    bne .edit
.status:
    jsr show_status
    jmp shell_poll
.list:
    jsr show_library
    jmp shell_poll
.leave:
!if hosted {
    jmp suspend_host
} else {
    jmp host_leave
}
.disk:
    jsr disk_current
    bcc +
    jmp .error
+   cpy #key_update_source
    bne +
    ldx #<saved_text
    ldy #>saved_text
    jsr say
+   jmp shell_poll

disk_current:
    sta source_action
    lda #phase_disk
    jsr overlay_call
    ldy source_action
    ldx #0
    stx source_action
    rts
.clear:
    jsr reset_source_buffer
    ldx #<cleared
    ldy #>cleared
    jsr say
    jmp shell_poll
reset_source_buffer:
    lda #0
    sta source
    sta source_parked
    sta edit_length
    sta edit_length+1
    sta edit_cursor
    sta edit_cursor+1
    sta source_filename
    sta source_changed
forget_source_build:
    lda #0
    sta source_diagnostic
    sta source_paging_hint
    rts
.park:
    jsr park_library
    jmp .park_message
.park_one:
    jsr park_current
    bcc +
    jmp .error
+
    ldx #<parked_one
    ldy #>parked_one
    bne .say_parked
.park_message:
    ldx #<parked
    ldy #>parked
.say_parked:
    jsr say
    jmp shell_poll
.select:
    jsr select_next
    bmi .nothing
    jsr say_selected
    jmp shell_poll
.unload:
    jsr unload_current
    bcc +
    jmp .error
+
    ldx #<unloaded
    ldy #>unloaded
    jsr say
    lda current_slot
    bmi +
    jsr say_selected
+   jmp shell_poll
.nothing:
    lda #err_empty
    sta last_error
    lda #0
    sta error_at
    sta error_at+1
    jmp .error
.build:
    jsr build_editor_source
    bcs .error
    ldx #<published
    ldy #>published
    jsr say
    jsr say_selected
    jmp shell_poll
.run:
    jsr run_current
    jmp .run_report
.run_named:
    ldx current_slot
    bmi .run
    lda #key_run_export
    jsr disk_current
    bcs .error
    lda run_export_index
    bmi .cancel_run
    jsr run_export
.run_report:
    bcs .error
    ldx run_type
    cpx #type_procedure
    bne +
    ldx #<procedure_done
    ldy #>procedure_done
    jsr say
    jmp .newline
+   pha
    ldx #<result
    ldy #>result
    jsr say
    lda run_type
    cmp #type_word
    bne +
    lda run_high
    jsr print_byte
+   pla
    jsr print_byte
    jmp .newline
.cancel_run:
    jmp shell_poll
.error:
    ldx #<error_text
    ldy #>error_text
    jsr say
    lda last_error
    jsr print_byte
    lda #32
    jsr $ffd2
    lda error_at+1
    jsr print_byte
    lda error_at
    jsr print_byte
    lda last_error
    cmp #err_ambiguous_use
    beq .uses_ambiguous
    cmp #err_used_unit
    beq .uses_missing
    cmp #err_link
    bne .newline
    lda link_error_name
    beq .newline
    lda link_error_reason
    cmp #export_name_changed
    bcs .export
    ldx #<import_error_text
    ldy #>import_error_text
    bcc .show_name
.export:
    ldx #<expected_export_text
    ldy #>expected_export_text
.show_name:
    jsr say
    ldx #<link_error_name
    ldy #>link_error_name
    jsr say
    lda #13
    jsr $ffd2
    ldx link_error_reason
    ldy link_reason_hi,x
    lda link_reason_lo,x
    tax
    jsr say
.newline:
    lda library_file_error
    beq .finish_error
    lda #0
    sta library_file_error
    ldx #<library_file_text
    ldy #>library_file_text
    jsr say
    ldx library_filename_offset
    ldy #>library_filenames
    jsr say
.finish_error:
    lda #13
    jsr $ffd2
    jmp shell_poll
.uses_ambiguous:
    ldx #<uses_ambiguous_text
    ldy #>uses_ambiguous_text
    bne .uses_message
.uses_missing:
    ldx #<uses_missing_text
    ldy #>uses_missing_text
.uses_message:
    jsr say
    jmp .newline

; Both the shell and modal editor use this command table.
; Carry is set when X is the matching record offset. A retains the key.
find_shell_command:
    ldx #0
-   cmp shell_actions,x
    beq .found
    inx
    inx
    inx
    cpx #shell_actions_end-shell_actions
    bcc -
    clc
    rts
.found:
    sec
    rts

shell_actions:
    !byte $85
    !word .build
    !byte $86
    !word .run
    !byte key_run_export
    !word .run_named
    !byte $89
    !word .disk
    !byte key_reload_source
    !word .disk
    !byte key_update_source
    !word .disk
    !byte $8a
    !word .disk
    !byte key_load_dll
    !word .disk
    !byte key_load_library
    !word .disk
    !byte key_save_dll
    !word .disk
    !byte key_save_compact
    !word .disk
    !byte $87
    !word .clear
    !byte $8b
    !word .park
    !byte $8c
    !word .select
    !byte key_unload_dll
    !word .unload
    !byte key_park_dll
    !word .park_one
    !byte key_status
    !word .status
    !byte key_list_dlls
    !word .list
    !byte $88
    !word .leave
!if hosted {
    !byte 2
    !word .leave
}
shell_actions_end:

; Report the source buffer and the selected compiled DLL independently.
show_status:
    ldx #<source_status
    ldy #>source_status
    jsr say
    ldx #<source_filename
    ldy #>source_filename
    lda source_filename
    bne +
    ldx #<untitled
    ldy #>untitled
+   jsr say
    lda source_changed
    beq +
    ldx #<edited
    ldy #>edited
    jsr say
+   lda current_slot
    bpl +
    ldx #<no_selection
    ldy #>no_selection
    jmp say
+   jmp say_selected

say_selected:
    ldx #<selected
    ldy #>selected
    jsr say
    ldx current_slot
    jsr say_module_name
    lda #13
    jmp $ffd2

; The registry stores names in lowercase, eight bytes per slot.
say_module_name:
    txa
    asl
    asl
    asl
    sta msg_index
    clc
    adc #8
    sta name_end
.next:
    ldy msg_index
    lda module_names,y
    beq .end
    cmp #'a'
    bcc +
    and #$df                     ; canonical lowercase to keyboard PETSCII
+   jsr $ffd2
    inc msg_index
    lda msg_index
    cmp name_end
    bne .next
.end:
    rts

!zone show_library
show_library:
    lda module_slots
    bne +
    ldx #<empty_library
    ldy #>empty_library
    jmp say
+   ldx #<library_title
    ldy #>library_title
    jsr say
    lda #0
    sta listed_slot
.next:
    ldx listed_slot
    lda slot_bits,x
    and module_slots
    beq .advance
    lda #' '
    cpx current_slot
    bne +
    lda #'>'
+   jsr $ffd2
    ldx listed_slot
    jsr say_module_name
    ldx listed_slot
    lda module_pages,x
    beq .released
    ldx #<resident_dll
    ldy #>resident_dll
    bne .status
.released:
    ldx #<parked_dll
    ldy #>parked_dll
.status:
    jsr say
.advance:
    inc listed_slot
    lda listed_slot
    cmp #max_modules
    bcc .next
    rts

!zone shell_output
say:
    stx .get+1
    sty .get+2
    ldy #0
.get:
    lda $ffff,y
    beq .done
    sty msg_index
    bmi .fragment
    jsr $ffd2
.next:
    ldy msg_index
    iny
    bne .get
.done:
    rts
.fragment:
    and #$7f
    tax
.letter:
    lda message_fragments,x
    beq .next
    stx .fragment_position+1
    jsr $ffd2
.fragment_position:
    ldx #0
    inx
    bne .letter

print_byte:
    pha
    lsr
    lsr
    lsr
    lsr
    jsr print_nibble
    pla
    and #15
print_nibble:
    cmp #10
    bcc +
    adc #6
+   adc #'0'
    jmp $ffd2

edit_length: !word 0
edit_cursor: !word 0
editor_find_length: !byte 0
editor_find_text: !fill 16,0
editor_find_capacity = *-editor_find_text
source_changed: !byte 0
source_action: !byte 0
library_file_error: !byte 0
library_filename_offset: !byte 0
msg_index: !byte 0
name_end: !byte 0
listed_slot: !byte 0
!source "src/shellmessages.asm"

!if hosted {
    !source "src/readyos.asm"
} else {
    host_reu_claim = standalone_claim
standalone_claim:
    lda #0
    sta host_reu_page
    sta host_reu_bank
    clc
    rts
host_source_drive:
    ldx #8
    rts
host_leave:
    rts
}
