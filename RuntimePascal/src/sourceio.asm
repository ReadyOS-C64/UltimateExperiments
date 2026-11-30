; Disk overlay for SEQ text and compiled objects. Text staging aliases
; compiler scratch and is committed only after EOF and DOS status checks.
!zone source_disk
    jmp source_disk
lf_source = 2
lf_command = 15

source_disk:
    lda #0
    sta last_error
    sta link_error_name
    sta library_file_error
    sta error_at
    sta error_at+1
    sta data_open
    sta command_open
    sta disk_prefix
    sta accept_scratch_status
    lda source_action
    cmp #key_update_source
    bne +
    jmp update_source
+
    cmp #key_run_export
    bne +
    jmp select_run_export
+
    cmp #key_save_compact
    bne +
    inc disk_prefix              ; stage_saved_object replaces this with the length
    lda #key_save_dll
    sta source_action
+
    cmp #key_reload_source
    beq .reload
    jsr prompt_filename
    bcc +
    clc
    rts
+   lda source_action
    cmp #key_load_library
    bne +
    jsr load_library
    bcc .dll_loaded
    rts
+   cmp #key_save_dll
    bne .check_text
    ldx current_slot
    bmi +
    jsr stage_saved_object
    bcc .open
    rts
+   lda #err_empty
    jmp fail
.reload:
    jsr confirm_reload
    bcc .open
    lda last_error
    beq +
    sec
    rts
+   clc
    rts
.check_text:
    cmp #$8a
    bne .open
    lda edit_length
    ora edit_length+1
    bne .open
    lda #err_source_text
    jmp fail
.open:
    jsr open_source
    bcs .cleanup
    lda source_action
    cmp #$89
    beq .read_text
    cmp #key_reload_source
    bne .binary
.read_text:
    jsr load_text
    jmp .cleanup
.binary:
    cmp #key_load_dll
    bne .write
    jsr read_object
    jmp .cleanup
.write:
    cmp #key_save_dll
    bne .save
    jsr write_object
    jmp .cleanup
.save:
    jsr save_text
.cleanup:
    jsr close_source
    lda last_error
    bne .fail
    lda source_action
    cmp #$89
    beq .loaded
    cmp #key_reload_source
    beq .loaded
    cmp #key_load_dll
    bne .saved
    ldx #publish_disk
    jsr link_with_saved_zp
    bcs .fail
.dll_loaded:
    ldx #<dll_ready
    ldy #>dll_ready
    jsr say
    jsr say_selected
    clc
    rts
.loaded:
    jsr commit_text
    jsr forget_source_build
    jsr remember_source_filename
    ldx #<loaded_text
    ldy #>loaded_text
    bne .message
.saved:
    cmp #key_save_dll
    bne +
    ldx #<dll_saved
    ldy #>dll_saved
    bne .message
+   jsr remember_source_filename
    ldx #<saved_text
    ldy #>saved_text
.message:
    jsr say
    clc
    rts
.fail:
    sec
    rts

; Called after successful CLOSE, with DOS status checked.
remember_source_filename:
    ldx name_length
    lda #0
    sta source_changed
    sta source_filename,x
-   dex
    bmi +
    lda disk_name,x
    sta source_filename,x
    jmp -
+   rts

!zone confirm_reload
confirm_reload:
    lda source_filename
    bne +
    lda #err_source_untitled
    jmp fail
+   lda source_changed
    beq copy_source_filename
    ldx #<discard_prompt
    ldy #>discard_prompt
    jsr say
.key:
    jsr $ffe4
    cmp #'Y'
    beq .reply
    cmp #'N'
    beq .reply
    cmp #3
    bne .key
.reply:
    pha
    lda #13
    jsr $ffd2
    pla
    cmp #'Y'
    beq copy_source_filename
    sec
    rts
copy_source_filename:
    ldx #0
-   lda source_filename,x
    beq +
    sta disk_name,x
    inx
    bne -
+   stx name_length
    clc
    rts

discard_prompt: !text 13,"DISCARD ",msg_source," EDITS (Y/N)? ",0

!zone prompt_filename
prompt_filename:
    ldx #<disk_prompt
    ldy #>disk_prompt
prompt_name:
    lda #0
    sta name_length
    jsr say
.key:
    jsr $ffe4                    ; GETIN
    beq .key
    cmp #3                       ; RUN/STOP
    beq .cancel
    cmp #13
    beq .end
    cmp #$14
    beq .delete
    ldx name_length
    cpx #max_filename
    beq .key
    cmp #'0'
    bcc .punct
    cmp #'9'+1
    bcc .append
    cmp #'_'                     ; PETSCII left-arrow key
    beq .append
    cmp #'A'
    bcc .key
    cmp #'Z'+1
    bcs .key
    bcc .append
.punct:
    cmp #'.'
    beq .append
    cmp #'-'
    bne .key
.append:
    sta disk_name,x
    inc name_length
    jsr $ffd2
    jmp .key
.delete:
    lda name_length
    beq .key
    dec name_length
    lda #$14
    jsr $ffd2
    jmp .key
.end:
    lda name_length
    beq .cancel
    lda #13
    jsr $ffd2
    clc
    rts
.cancel:
    lda #13
    jsr $ffd2
    sec
    rts

!zone open_source
open_source:
    jsr open_disk_command
    bcs open_disk_error
open_disk_file:
    ldx name_length
    lda #','
    sta disk_name,x
    sta disk_name+2,x
    lda #'S'
    sta disk_name+1,x
    lda #'R'
    ldy source_action
    cpy #$89
    beq +
    cpy #key_reload_source
    beq +
    cpy #key_load_dll
    beq +
    cpy #key_load_library
    beq +
    lda #'W'
+   sta disk_name+3,x
    txa
    clc
    adc #4
    ldx #<disk_name
    ldy #>disk_name
    jsr $ffbd
    lda #lf_source
    ldx disk_drive
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcs open_disk_error
    inc data_open
    jmp check_dos
open_disk_error:
    lda #err_source_io
    jmp fail

open_disk_command:
    jsr host_source_drive
    stx disk_drive
    lda #lf_command
    ldy #15
    jsr $ffba                    ; SETLFS
    lda #0
    jsr $ffbd                    ; SETNAM
    jsr $ffc0                    ; OPEN
    bcs +
    inc command_open
+   rts

; Read the DOS status through the first CR to release the talker properly.
; A DOS error can be reported even when IEC OPEN and CLOSE return success.
!zone check_dos
check_dos:
    ldx #lf_command
    jsr $ffc6                    ; CHKIN
    bcs .channel_error
    jsr $ffcf                    ; CHRIN
    sta dos_tens
    jsr $ffcf
    sta dos_ones
    ldx #80
    stx dos_remaining
.next:
    jsr $ffcf
    pha
    jsr $ffb7                    ; READST
    and #$bf
    bne .read_error
    pla
    cmp #13
    beq .finish
    dec dos_remaining
    bne .next
    beq .channel_error
.read_error:
    pla
.channel_error:
    jsr $ffcc                    ; CLRCHN
    lda #err_source_io
    jmp fail
.finish:
    jsr $ffcc
    lda dos_tens
    cmp #'0'
    bne .dos_error
    lda dos_ones
    cmp #'0'
    beq .ok
    cmp #'1'
    bne .dos_error
    lda accept_scratch_status
    beq .dos_error
.ok:
    clc
    rts
.dos_error:
    lda dos_tens
    cmp #'6'
    bne .channel_error
    lda dos_ones
    cmp #'3'
    bne .channel_error
    lda #err_source_exists
    jmp fail

!zone close_source
close_source:
    jsr close_disk_file
close_disk_command:
    lda command_open
    beq +
    lda #lf_command
    jmp $ffc3
+   rts

close_disk_file:
    jsr $ffcc
    lda data_open
    beq .done
    lda #lf_source
    jsr $ffc3                    ; CLOSE flushes the SEQ write channel
    lda last_error
    bne .done
    jmp check_dos
.done:
    rts

!zone load_text
load_io_error:
    lda #err_source_io
    jmp fail

load_text:
    ldx #lf_source
    jsr $ffc6
    bcs load_io_error
    lda #0
    sta source_io_length
    sta source_io_length+1
    sta skip_lf
    lda #>load_stage
    sta stage_store+2
.next:
    jsr $ffcf
    sta disk_char
    jsr $ffb7
    sta disk_status
    and #$bf
    bne load_io_error
    lda disk_char
    cmp #10
    bne .non_lf
    ldx skip_lf
    bne .end_byte
    lda #13                       ; LF and CRLF normalize to C64 CR
    bne .store
.non_lf:
    ldx #0
    stx skip_lf
    cmp #13
    bne .tab
    inc skip_lf
    bne .store
.tab:
    cmp #9
    bne .printable
    lda #32
.printable:
    cmp #32
    bcc .invalid
    cmp #127
    bcs .invalid
.store:
    ; Only the last index in the last page is reserved for the NUL.
    ldx source_io_length
    cpx #<source_limit
    bne .put
    ldy source_io_length+1
    cpy source_limit_page
    beq .full
.put:
    jsr stage_put
    inc source_io_length
    bne .end_byte
    inc source_io_length+1
    inc stage_store+2
    lda stage_store+2
    cmp #>source_stage_end
    bne .end_byte
    ; Only a session with REU-backed bulk buffers can reach this segment.
    lda #>source_stage_extension
    sta stage_store+2
.end_byte:
    lda disk_status
    and #$40
    beq .next
    lda #0
    ldx source_io_length
    jmp stage_put
.full:
    lda #err_limit
    jmp fail
.invalid:
    lda #err_source_text
    jmp fail
stage_put:
stage_store:
    sta load_stage,x
    rts

!zone save_text
save_text:
    ldx #lf_source
    jsr $ffc9                    ; CHKOUT
    bcs .error
    lda #0
    sta source_io_length
    lda #>source
    sta save_read+2
.next:
    ldx source_io_length
save_read:
    lda source,x
    beq .done
    jsr $ffd2                    ; CHROUT
    jsr $ffb7                    ; READST
    bne .error
    inc source_io_length
    bne .next
    inc save_read+2
    jmp .next
.done:
    rts
.error:
    jmp load_io_error

!zone commit_text
commit_text:
    lda source_io_length+1
    cmp #source_cpu_pages
    bcc .copy_low
    jsr park_source_pairs
    ; The old source is live in CPU RAM until the disk read succeeds.
    ; Use its REU extent to copy the validated candidate into place.
    lda #>source_extension_reu
    jsr source_reu_setup
    lda #>source_stage_extension
    sta dma_c64+1
    lda source_io_length+1
    sec
    sbc #source_cpu_pages-1
    sta dma_len+1
    lda #$90
    jsr dma
    lda #>source_extension
    sta dma_c64+1
    lda #$91
    jsr dma
.copy_low:
    ; The extension already includes the NUL for a long source file.
    lda #>load_stage
    sta .read+2
    lda #>source
    sta .write+2
    ldy source_io_length+1
    cpy #source_cpu_pages
    bcc +
    ldy #source_cpu_pages
+   tya
    beq .tail
    ldx #0
.copy:
.read:
    lda load_stage,x
.write:
    sta source,x
    inx
    bne .copy
    inc .read+2
    inc .write+2
    dey
    bne .copy
    lda source_io_length+1
    cmp #source_cpu_pages
    bcs .committed
.tail:
    lda .read+2
    sta .tail_read+2
    lda .write+2
    sta .tail_write+2
    ldx source_io_length
.tail_copy:
.tail_read:
    lda load_stage,x
.tail_write:
    sta source,x
    dex
    cpx #$ff
    bne .tail_copy
.committed:
    lda source_io_length
    sta edit_length
    sta edit_cursor
    lda source_io_length+1
    sta edit_length+1
    sta edit_cursor+1
    ; Display the loaded source so the editor shows the tail being edited.
    lda #>source
    sta display_read+2
    ldx #0
.display:
display_read:
    lda source,x
    beq .done
    stx display_index
    cmp #'a'
    bcc +
    cmp #'z'+1
    bcs +
    and #$df
+   jsr $ffd2
    ldx display_index
    inx
    bne .display
    inc display_read+2
    jmp .display
.done:
    rts

name_length = phase_scratch
disk_name = name_length+1
disk_drive = disk_name+max_filename+4
data_open = disk_drive+1
command_open = data_open+1
dos_tens = command_open+1
dos_ones = dos_tens+1
dos_remaining = dos_ones+1
source_io_length = dos_remaining+1
disk_char = source_io_length+2
disk_status = disk_char+1
skip_lf = disk_status+1
display_index = skip_lf+1
object_index = display_index+1
disk_sum = object_index+1
disk_prefix = disk_sum+2
disk_compact_size = disk_prefix+1
accept_scratch_status = disk_compact_size+1
disk_scratch_end = accept_scratch_status+1
disk_prompt: !text 13,"NAME",msg_cancel,0
dll_ready: !text 13,msg_dll,msg_load,msg_ed,0
loaded_text: !text 13,msg_source," ",msg_load,msg_ed,13,0
saved_text: !text 13,msg_source," SAV",msg_ed,13,0

; Reuse the keyboard prompt without opening a disk channel.
!zone select_run_export
select_run_export:
    ldx #<export_prompt
    ldy #>export_prompt
    jsr prompt_name
    bcc .lookup
.cancel:
    lda #$ff
    sta run_export_index
    clc
    rts
.missing:
    lda #err_run_export
    jmp fail
.lookup:
    lda name_length
    cmp #9
    bcs .missing
    ldy #7
.name:
    lda #0
    cpy name_length
    bcs .store
    lda disk_name,y
    cmp #'A'
    bcc .store
    cmp #'Z'+1
    bcs .store
    ora #$20
.store:
    sta expanded_key+8,y
    dey
    bpl .name
    lda aux
    pha
    lda aux+1
    pha
    lda #<expanded_key
    sta aux
    lda #>expanded_key
    sta aux+1
    ldx current_slot
    jsr lookup_export_name
    tay
    pla
    sta aux+1
    pla
    sta aux
    bcs .missing
    txa
    and #max_exports-1
    sta run_export_index
    tya
    and #signature_array|signature_pointer
    bne .bad_argument
    tya
    lsr
    and #(max_args*2)             ; arity bits encode twice the word count
    sta run_arg_bytes
    beq .ready
    lda #0
    sta disk_char
.next:
    ldx #<argument_prompt
    ldy #>argument_prompt
    jsr prompt_name
    bcs .cancel
    lda name_length
    cmp #5
    bcs .bad_argument
    lda #0
    sta source_io_length
    sta source_io_length+1
    ldx #0
.digit:
    lda disk_name,x
    sec
    sbc #'0'
    cmp #10
    bcc .nibble
    cmp #'A'-'0'
    bcc .bad_argument
    cmp #'G'-'0'
    bcs .bad_argument
    sec
    sbc #'A'-'0'-10
.nibble:
    ldy #4
-   asl source_io_length
    rol source_io_length+1
    dey
    bne -
    ora source_io_length
    sta source_io_length
    inx
    cpx name_length
    bne .digit
    ldy disk_char
    lda source_io_length
    sta run_arguments,y
    lda source_io_length+1
    sta run_arguments+1,y
    iny
    iny
    sty disk_char
    cpy run_arg_bytes
    bne .next
.ready:
    clc
    rts
.bad_argument:
    lda #err_arguments
    jmp fail

export_prompt: !text 13,"EX",msg_port,msg_cancel,0
argument_prompt: !text "ARG HEX",msg_cancel,0
