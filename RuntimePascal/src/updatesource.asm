; Resident code called with the disk overlay active. Write a new SEQ
; file before changing the current source's directory entry.
!zone update_source
update_source:
    lda source_filename
    bne +
    lda #err_source_untitled
    jmp fail
+   lda edit_length
    ora edit_length+1
    bne +
    lda #err_source_text
    jmp fail
+   ; The recovery namespace uses a character the filename prompt rejects.
    jsr open_disk_command
    bcc +
    jmp open_disk_error
+
    ldx #temp_name_end-temp_name
    stx name_length
-   lda temp_name-1,x
    sta disk_name-1,x
    dex
    bne -
    jsr open_disk_file
    bcs .close_file
    jsr save_text
.close_file:
    jsr close_disk_file
    lda last_error
    bne .finish
    ; R:+RP.BAK=original, then R:original=+RP.NEW.
    ldx #rename_backup-update_names
    jsr append_update_name
    jsr append_source_name
    jsr send_update_command
    bcc +
    lda last_error
    cmp #err_source_exists        ; occupied backup name, original was untouched
    bne .finish
    ldx #scratch_temp_name-update_names
    jsr append_update_name
    jsr send_update_command
    lda #err_source_exists
    sta last_error
    bne .finish
+
    ldx #rename_prefix-update_names
    jsr append_update_name
    jsr append_source_name
    ldx #from_temp-update_names
    jsr append_update_tail
    jsr send_update_command
    bcc .remove_backup
    ; Attempt to restore the original name. Preserve the first error.
    lda last_error
    pha
    ldx #rename_prefix-update_names
    jsr append_update_name
    jsr append_source_name
    ldx #from_backup-update_names
    jsr append_update_tail
    jsr send_update_command
    pla
    sta last_error
    jmp .finish
.remove_backup:
    lda #0
    sta source_changed
    ldx #scratch_backup-update_names
    jsr append_update_name
    jsr send_update_command
.finish:
    jsr close_disk_command
    lda last_error
    cmp #1                       ; carry set for any error
    rts
; Commands can be longer than disk_name. Use idle text load staging.
append_update_name:
    ldy #0
append_update_tail:
    lda update_names,x
    beq .done
    sta load_stage,y
    inx
    iny
    bne append_update_tail
.done:
    tya
    tax
    rts

append_source_name:
    ldx #0
-   lda source_filename,x
    beq +
    sta load_stage,y
    inx
    iny
    bne -
+   rts

send_update_command:
    lda load_stage
    cmp #'S'
    bne +
    inc accept_scratch_status
+
    sty disk_char
    ldx #lf_command
    jsr $ffc9                    ; CHKOUT command channel
    bcs .error
    ldx #0
.next:
    stx display_index
    lda load_stage,x
    jsr $ffd2
    jsr $ffb7
    bne .error
    ldx display_index
    inx
    cpx disk_char
    bcc .next
    jsr $ffcc                    ; UNLISTEN executes the queued command
    jmp check_dos
.error:
    jsr $ffcc
    jmp open_disk_error

update_names:
rename_backup: !text "R:+RP.BAK=",0
rename_prefix: !text "R:",0
from_backup: !text "=+RP.BAK",0
from_temp: !text "="
temp_name: !text "+RP.NEW"
temp_name_end: !byte 0
scratch_backup: !text "S:+RP.BAK",0
scratch_temp_name: !text "S:+RP.NEW",0
