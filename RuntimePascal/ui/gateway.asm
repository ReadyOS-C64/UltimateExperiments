; The Desktop build installs this bounded loader in the tape work area
; through the existing cold/resume shell-help descriptor.
desktop_entry = $033c
desktop_overlay = $4900

!zone desktop_gateway
desktop_command:
    cmp #$01
    bne +
    jsr desktop_menu
+   jmp find_shell_command

desktop_editor_window:
    jsr window
    cmp #$01
    bne .return
    jsr desktop_menu
    tax
    beq .reopen
    cpx #$ff                     ; the disk companion reported its result
    beq .return
    lda #147
    jsr $ffd2
    txa
.return:
    rts
.reopen:
    pla                          ; replace this call to the modal editor
    pla
    lda #$01
    jmp desktop_edit_again

desktop_menu:
    lda #phase_disk
    jsr overlay_load
    jsr host_source_drive
    lda #10
    ldy #2
    jsr $ffba
    lda #.filename_end-.filename
    ldx #<.filename
    ldy #>.filename
    jsr $ffbd
    jsr $ffc0
    bcs .unavailable
    ldx #10
    jsr $ffc6
    bcs .failed
    lda #>desktop_overlay
    sta .store+2
    lda #0
    sta .store+1
    sta .sum+1
.read:
    jsr $ffcf
    ldx $90
    beq .store
    cpx #$40
    bne .failed
.store:
    sta desktop_overlay
    clc
.sum:
    adc #0
    sta .sum+1
    inc .store+1
    bne +
    inc .store+2
+   lda .store+1
    cmp #<(desktop_overlay+desktop_overlay_size)
    bne .more
    lda .store+2
    cmp #>(desktop_overlay+desktop_overlay_size)
    bne .more
    cpx #$40
    bne .failed
    lda .sum+1
    cmp #desktop_overlay_sum
    bne .failed
    jsr .close
    lda #hosted
    ldx #<prompt_filename
    ldy #>prompt_filename
    jmp desktop_overlay
.more:
    txa
    beq .read
.failed:
    jsr .close
.unavailable:
    lda #0
    rts
.close:
    jsr $ffcc
    lda #10
    jmp $ffc3
.filename:
!if hosted {
    !text "RPMENH,S,R"
} else {
    !text "RPMENU,S,R"
}
.filename_end:
desktop_ready: !text "CTRL-A",0
desktop_editor_top: !word 0
desktop_editor_result: !byte 0
