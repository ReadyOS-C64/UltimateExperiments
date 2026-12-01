; Add a launch header to a project started by rp_wide_begin_app. A selects
; BASIC or ReadyOS. The first module exports Main and optional ReadyOS
; callbacks Resume and Suspend. Success sets the rp_image_save fields.
!source "applib/rp_app.inc"

rp_wide_main_jump = rp_image_start+$e0
rp_wide_resume_jump = rp_image_start+$e3
rp_wide_suspend_jump = rp_image_start+$e6
rp_wide_no_callback = rp_image_start+$e9
rp_wide_suspend_entry = rp_image_start+$f0
!if rp_wide_suspend_entry+3 > rp_wide_runtime_error | rp_wide_runtime_work+7 > rp_image_start+$100 { !error "Native app runtime workspace overlaps launch code" }

!zone rp_wide_prepare_app
rp_wide_prepare_app:
    php
    cld
    jsr .prepare
    bcs .fail
    plp
    clc
    rts
.fail:
    plp
    sec
    rts

.prepare:
    cmp #rp_image_standalone+1
    bcs .extent
    sta rp_image_format
    lda rp_wide_count
    beq .extent
    lda rp_wide_module_lo
    bne .extent
    lda rp_wide_module_hi
    cmp #1
    beq .callbacks
.extent:
    lda #rp_wide_err_size
    sec
    rts
.callbacks:
    lda #<.main
    ldy #>.main
    jsr .callback
    bcs .done
    sta .main_address
    sty .main_address+1
    lda rp_image_format
    bne .bind
    lda #<.resume
    ldy #>.resume
    jsr .optional
    bcs .done
    sta .resume_address
    sty .resume_address+1
    lda #<.suspend
    ldy #>.suspend
    jsr .optional
    bcs .done
    sta .suspend_address
    sty .suspend_address+1
.bind:
    jsr rp_wide_bind_named
    bcs .done
    jsr .header
    jmp .stage
.done:
    rts

.optional:
    jsr .callback
    bcc .found
    cmp #rp_wide_err_symbol
    bne .found
    lda #<rp_wide_no_callback
    ldy #>rp_wide_no_callback
    clc
.found:
    rts
.callback:
    sta .name+1
    sty .name+2
    ldx #7
.read_name:
.name:
    lda .main,x
    sta rp_wide_query_symbol,x
    dex
    bpl .read_name
    lda #0
    sta rp_wide_query_slot
    jsr rp_wide_find_export
    bcs .absent
    lda rp_wide_export_signature+1
    beq .address                 ; Assembly supplies the entry contract.
    cmp #$40                     ; byte, word or procedure result
    bcs .bad_signature
    and #$0f                    ; third parameter
    ora rp_wide_export_signature ; first and second parameters
    bne .bad_signature
.address:
    lda rp_wide_symbol+1
    clc
    adc #>(rp_image_start+$100)
    tay
    lda rp_wide_symbol
    clc
.absent:
    rts
.bad_signature:
    lda #rp_wide_err_signature
    sec
    rts

.header:
    ldx #0
    txa
-   sta rp_image_buffer,x
    inx
    bne -
    lda #$4c
    sta rp_image_buffer+rp_wide_main_jump-rp_image_start
    lda .main_address
    sta rp_image_buffer+rp_wide_main_jump+1-rp_image_start
    lda .main_address+1
    sta rp_image_buffer+rp_wide_main_jump+2-rp_image_start
    lda rp_image_format
    beq .readyos_header

    ; BASIC receives its original memory map on RTS. A suspend request
    ; returns carry set under BASIC, as it does in the Assembly library.
    lda #$38
    sta rp_image_buffer+rp_wide_suspend_entry-rp_image_start
    lda #$60
    sta rp_image_buffer+rp_wide_suspend_entry+1-rp_image_start
    ldx #rp_wide_basic_end-rp_wide_basic_start-1
-   lda rp_wide_basic_start,x
    sta rp_image_buffer,x
    dex
    bpl -
    rts

.readyos_header:
    lda #$60
    sta rp_image_buffer+rp_wide_no_callback-rp_image_start
    lda #$4c
    sta rp_image_buffer+rp_wide_resume_jump-rp_image_start
    sta rp_image_buffer+rp_wide_suspend_jump-rp_image_start
    sta rp_image_buffer+rp_wide_suspend_entry-rp_image_start
    lda .resume_address
    sta rp_image_buffer+rp_wide_resume_jump+1-rp_image_start
    lda .resume_address+1
    sta rp_image_buffer+rp_wide_resume_jump+2-rp_image_start
    lda .suspend_address
    sta rp_image_buffer+rp_wide_suspend_jump+1-rp_image_start
    lda .suspend_address+1
    sta rp_image_buffer+rp_wide_suspend_jump+2-rp_image_start
    lda #<rp_wide_readyos_suspend
    sta rp_image_buffer+rp_wide_suspend_entry+1-rp_image_start
    lda #>rp_wide_readyos_suspend
    sta rp_image_buffer+rp_wide_suspend_entry+2-rp_image_start
    ldx #rp_wide_readyos_end-rp_wide_readyos_start-1
-   lda rp_wide_readyos_start,x
    sta rp_image_buffer,x
    dex
    bpl -
    rts

.stage:
    lda #0
    sta rp_image_offset
    sta rp_image_offset+1
    sta rp_image_chunk
    lda rp_wide_size
    sta rp_image_size
    lda rp_wide_size+1
    sta rp_image_size+1
    lda rp_wide_bank
    sta rp_image_bank
    php
    sei
    lda #0
    sta $df04
    sta $df05
    lda rp_wide_bank
    sta $df06
    lda #$90
    jsr rp_image_dma
    plp
    cmp #0
    beq .staged
    lda #rp_wide_err_dma
    sec
    rts
.staged:
    clc
    rts

.main: !text "main",0,0,0,0
.resume: !text "resume",0,0
.suspend: !text "suspend",0
.main_address: !word 0
.resume_address: !word 0
.suspend_address: !word 0

rp_wide_basic_start:
!pseudopc rp_image_start {
    +rp_app_standalone_entry rp_wide_main_jump
    !if * > rp_wide_main_jump { !error "BASIC entry overlaps wide jump table" }
}
rp_wide_basic_end:
rp_wide_readyos_start:
!pseudopc rp_image_start {
    +rp_app_readyos_entry rp_wide_main_jump, rp_wide_resume_jump, rp_wide_suspend_jump, ~rp_wide_readyos_suspend, ~rp_wide_readyos_no_host, ~rp_wide_readyos_cookie
    !if * > rp_wide_main_jump { !error "ReadyOS entry overlaps wide jump table" }
}
rp_wide_readyos_end:
!if (rp_wide_basic_end-rp_wide_basic_start)>128 | (rp_wide_readyos_end-rp_wide_readyos_start)>128 { !error "Wide launcher exceeds byte copy loop" }
