; Export an already-linked C64 app image staged in one owned REU bank.
; Set rp_image_buffer to a free 256-byte CPU buffer in normal RAM.
; The image starts at CPU $1000. The caller selects its build profile
; and sets the extent, drive and PETSCII filename before rp_image_save.
; Enter with KERNAL and I/O mapped and the IEC channels closed.
; Returns carry clear and A=0, or carry set and A=rp_image_err_*.
; The parameters survive the call. A, X, Y and REU DMA registers may change.
; A compiler overlay can define rp_image_cpu_object as its page-aligned
; relocated object buffer. That build streams the header in rp_image_buffer
; followed by up to two object pages. Leave rp_image_offset zero in that mode.

rp_image_readyos = 0
rp_image_standalone = 1
rp_image_start = $1000
!ifdef rp_image_cpu_object {
    rp_image_max_size = $300
    !if (<rp_image_cpu_object) | (<rp_image_buffer) { !error "CPU image pages must be aligned" }
} else {
    rp_image_max_size = $b600       ; through $c5ff, before the ReadyOS shim
    rp_image_has_dma = 1
}
!ifdef rp_image_installer { rp_image_has_dma = 1 }
rp_image_err_extent = 1
rp_image_err_filename = 2
rp_image_err_reu = 3
rp_image_err_io = 4
rp_image_err_exists = 5

!zone rp_appimage

rp_image_command_channel = 14
rp_image_data_channel = 15
rp_image_max_name = 16

rp_image_save:
    php
    cld
    jsr rp_image_save_checked
    bcc .success
    plp
    sec
    rts
.success:
    plp
    clc
    rts

rp_image_save_checked:
    jsr rp_image_validate_extent
    bcs .return
    jsr rp_image_validate_filename
    bcs .return
!ifndef rp_image_cpu_object {
    jsr rp_image_probe_reu
    bcs .return
}
    lda #0
    sta rp_image_data_open
    jsr rp_image_open_command
    bcs .io
    jsr rp_image_open_data
    bcs .check_open
    inc rp_image_data_open
.check_open:
    jsr rp_image_check_dos
    bcs .close
    lda rp_image_data_open
    beq .failed_open
    ldx #rp_image_data_channel
    jsr $ffc9                      ; CHKOUT
    bcs .failed_open
    jsr rp_image_write
.close:
    pha
    jsr $ffcc                      ; CLRCHN
    lda rp_image_data_open
    beq +
    lda #rp_image_data_channel
    jsr $ffc3                      ; CLOSE
+   jsr rp_image_check_dos
    pha
    lda #rp_image_command_channel
    jsr $ffc3
    pla
    tax
    pla
    bne .error
    txa
    bne .error
    clc
    rts
.error:
    sec
    rts
.failed_open:
    lda #rp_image_err_io
    bne .close
.io:
    lda #rp_image_err_io
    sec
.return:
    rts

!zone rp_image_validate_extent
rp_image_validate_extent:
    lda rp_image_format
    cmp #rp_image_standalone+1
    bcs .bad
    lda rp_image_size
    ora rp_image_size+1
    beq .bad
    lda #<rp_image_max_size
    cmp rp_image_size
    lda #>rp_image_max_size
    sbc rp_image_size+1
    bcc .bad
!ifdef rp_image_cpu_object {
    lda rp_image_offset
    ora rp_image_offset+1
    bne .bad
} else {
    clc
    lda rp_image_offset
    adc rp_image_size
    tax
    lda rp_image_offset+1
    adc rp_image_size+1
    bcc .valid
    stx rp_image_scratch
    ora rp_image_scratch
    bne .bad
}
.valid:
    clc
    rts
.bad:
    lda #rp_image_err_extent
    sec
    rts

!zone rp_image_validate_filename
rp_image_validate_filename:
    lda rp_image_drive
    cmp #8
    bcc .bad
    cmp #31
    bcs .bad
    ldx rp_image_name_length
    beq .bad
    cpx #rp_image_max_name+1
    bcs .bad
.check:
    dex
    lda rp_image_name,x
    cmp #'A'
    bcc .punctuation
    cmp #'Z'+1
    bcc .next
    cmp #'_'                       ; PETSCII left arrow
    beq .next
    cmp #$c1
    bcc .bad
    cmp #$db                       ; shifted PETSCII uppercase
    bcs .bad
    bcc .next
.punctuation:
    cmp #'0'
    bcc +
    cmp #'9'+1
    bcc .next
+   cmp #'-'
    beq .next
    cmp #'.'
    bne .bad
.next:
    cpx #0
    bne .check
    clc
    rts
.bad:
    lda #rp_image_err_filename
    sec
    rts

!ifdef rp_image_has_dma {
!zone rp_image_probe_reu
rp_image_probe_reu:
    php
    sei
    ldx $df04
    lda #$55
    sta $df04
    cmp $df04
    bne .missing
    lda #$aa
    sta $df04
    cmp $df04
    bne .missing
    stx $df04
    plp
    clc
    rts
.missing:
    stx $df04
    plp
    lda #rp_image_err_reu
    sec
    rts
}

rp_image_open_command:
    lda #0
    jsr $ffbd                      ; SETNAM
    lda #rp_image_command_channel
    ldx rp_image_drive
    ldy #15
    jsr $ffba                      ; SETLFS
    jmp $ffc0                      ; OPEN

rp_image_open_data:
    lda #'P'
    ldy #'W'
rp_image_open_data_mode:
    ldx rp_image_name_length
    sta rp_image_name+1,x
    tya
    sta rp_image_name+3,x
    lda #','
    sta rp_image_name,x
    sta rp_image_name+2,x
    txa
    clc
    adc #4
    ldx #<rp_image_name
    ldy #>rp_image_name
    jsr $ffbd
    lda #rp_image_data_channel
    ldx rp_image_drive
    ldy #2
    jsr $ffba
    jmp $ffc0

; Drain through the terminating CR so the drive releases its talker.
!zone rp_image_check_dos
rp_image_check_dos:
    ldx #rp_image_command_channel
    jsr $ffc6                      ; CHKIN
    bcs .io
    jsr $ffcf                      ; CHRIN
    sta rp_image_dos_tens
    jsr $ffcf
    sta rp_image_dos_ones
    lda #80
    sta rp_image_scratch
.drain:
    jsr $ffcf
    pha
    jsr $ffb7                      ; READST
    and #$bf
    bne .drain_error
    pla
    cmp #13
    beq .code
    dec rp_image_scratch
    bne .drain
    beq .io
.drain_error:
    pla
.io:
    jsr $ffcc
    lda #rp_image_err_io
    sec
    rts
.code:
    jsr $ffcc
    lda rp_image_dos_tens
    cmp #'0'
    bne .exists
    lda rp_image_dos_ones
    cmp #'0'
    bne .io_code
    lda #0
    clc
    rts
.exists:
    cmp #'6'
    bne .io_code
    lda rp_image_dos_ones
    cmp #'3'
    bne .io_code
    lda #rp_image_err_exists
    sec
    rts
.io_code:
    lda #rp_image_err_io
    sec
    rts

!zone rp_image_write
rp_image_write:
    lda rp_image_format
    beq .hosted
    lda #0
    sta rp_image_index
.write_basic:
    ldx rp_image_index
    lda rp_image_basic,x
    jsr rp_image_write_byte
    bcs .done
    inc rp_image_index
    lda rp_image_index
    cmp #rp_image_basic_end-rp_image_basic
    bne .write_basic
    lda #<(rp_image_start-$080d)
    sta rp_image_remaining
    lda #>(rp_image_start-$080d)
    sta rp_image_remaining+1
.fill:
    lda #0
    jsr rp_image_write_byte
    bcs .done
    lda rp_image_remaining
    bne +
    dec rp_image_remaining+1
+   dec rp_image_remaining
    lda rp_image_remaining
    ora rp_image_remaining+1
    bne .fill
    beq .start_payload
.hosted:
    lda #<rp_image_start
    jsr rp_image_write_byte
    bcs .done
    lda #>rp_image_start
    jsr rp_image_write_byte
    bcs .done
.start_payload:
    jsr rp_image_reset_cursor
.next_chunk:
!ifdef rp_image_cpu_object {
    jsr rp_image_cpu_page
    sta .source+2
} else {
    jsr rp_image_fetch_page
    bcs .done
}
    lda #0
    sta rp_image_index
.next_byte:
    ldx rp_image_index
.source:
    lda rp_image_buffer,x
    jsr rp_image_write_byte
    bcs .done
    inc rp_image_index
    lda rp_image_index
    cmp rp_image_chunk
    bne .next_byte
    jsr rp_image_advance_page
    bne .next_chunk
.done:
    rts

!zone rp_image_write_byte
rp_image_write_byte:
    jsr $ffd2                      ; CHROUT
    jsr $ffb7
    beq .ok
    lda #rp_image_err_io
    sec
    rts
.ok:
    clc
    rts

rp_image_reset_cursor:
    lda rp_image_offset
    sta rp_image_cursor
    lda rp_image_offset+1
    sta rp_image_cursor+1
    lda rp_image_size
    sta rp_image_remaining
    lda rp_image_size+1
    sta rp_image_remaining+1
    rts

; Fetch min(remaining, 256) bytes. Chunk length 0 means a full page.
rp_image_page_size:
    lda #0
    ldx rp_image_remaining+1
    bne +
    lda rp_image_remaining
+   sta rp_image_chunk
    rts

!ifdef rp_image_cpu_object {
!zone rp_image_cpu_page
rp_image_cpu_page:
    jsr rp_image_page_size
    ldx rp_image_cursor+1
    lda .source_pages,x
    rts
.source_pages: !byte >rp_image_buffer, >rp_image_cpu_object, >(rp_image_cpu_object+$100)
}

!ifndef rp_image_cpu_object {
rp_image_fetch_page:
    jsr rp_image_page_size
    php
    sei
    lda rp_image_cursor
    sta $df04
    lda rp_image_cursor+1
    sta $df05
    lda rp_image_bank
    sta $df06
    lda #$91
    jsr rp_image_dma
    plp
    cmp #1
    rts
}

; Common page DMA. Caller provides registers $df04-$df06 and masks IRQs.
; Returns 0 on success or a nonzero error. The status read clears old flags.
!ifdef rp_image_has_dma {
!zone rp_image_dma
rp_image_dma:
    ldx #<rp_image_buffer
    ldy #>rp_image_buffer
rp_image_dma_at:
    pha
    lda $df00
    stx $df02
    sty $df03
    lda rp_image_chunk
    sta $df07
    lda #0
    ldx rp_image_chunk
    bne +
    lda #1
+   sta $df08
    lda #0
    sta $df09
    sta $df0a
    pla
    sta $df01
    lda $df00
    and #$40
    bne .ok
    lda #rp_image_err_reu
    rts
.ok:
    lda #0
    rts
}

; Only a whole page has a successor. Return Z set when exhausted.
!zone rp_image_advance_page
rp_image_advance_page:
    lda rp_image_chunk
    bne .final
    inc rp_image_cursor+1
    dec rp_image_remaining+1
    lda rp_image_remaining
    ora rp_image_remaining+1
    clc
    rts
.final:
    lda #0
    sta rp_image_remaining
    clc
    rts

rp_image_basic:
    !byte $01,$08,$0b,$08,$0a,$00,$9e
    !text "4096"
    !byte 0,0,0
rp_image_basic_end:

rp_image_offset: !word 0
rp_image_size: !word 0
rp_image_bank: !byte 0
rp_image_format: !byte rp_image_readyos
rp_image_drive: !byte 8
rp_image_name_length: !byte 0
rp_image_name: !fill rp_image_max_name+4
rp_image_data_open: !byte 0
rp_image_cursor: !word 0
rp_image_remaining: !word 0
rp_image_chunk: !byte 0
rp_image_index: !byte 0
rp_image_scratch: !byte 0
rp_image_dos_tens: !byte 0
rp_image_dos_ones: !byte 0
