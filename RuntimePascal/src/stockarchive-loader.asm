; Disposable cold loader, called before the session is marked ready.
; A = destination REU bank, X = IEC device, Y = archive profile.
; The caller owns the destination bank. Carry is clear only after exact
; EOF and the archive checksum have both been verified.
; Scratch screen RAM is disposable before the first prompt.
* = $0400
!ifndef ordinal_syntax { ordinal_syntax = 0 }
!zone load_stock_archive
    jmp load_stock_archive
    jmp mirror_record_stock
    jmp detect_reu_ceiling
!if ordinal_archives { jmp load_standalone_archives }
load_stock_archive:
    sta .bank
    stx .device
    sty .host
    cpy #3+2*ordinal_archives
    bcc +
    sec
    rts
+
    jsr .probe_bank
    bcc .open
    rts
.open:
!if ordinal_archives {
    lda .host
    cmp #3
    bcc .select
    lda .bank
    cmp #2
    bcc .bad_bank
    jsr detect_reu_ceiling
    cmp .bank
    bcc .bad_bank
    bne .select
.bad_bank:
    sec
    rts
.select:
}
    ldy .host
    ldx .name_low,y
    lda .name_high,y
    tay
    lda #8
    jsr $ffbd                   ; SETNAM
    lda #2
    ldx .device
    ldy #2
    jsr $ffba                   ; SETLFS
    jsr $ffc0                   ; OPEN
    bcc +
    jmp .failure
+
    ldx #2
    jsr $ffc6                   ; CHKIN
    bcc +
    jmp .failure
+

    lda #0
    sta .page
    sta .sum
    sta .rolling
    jsr .read_page
    bcs .early_failure
    cmp #0
    beq +
.early_failure:
    jmp .failure
+
    ldx #4
.header:
    lda boot_stock_buffer,x
    cmp .magic,x
    bne .early_failure
    dex
    bpl .header
    lda boot_stock_buffer+5
    cmp .host
    bne .early_failure
    lda boot_stock_buffer+6
    ldx .host
    cmp .expected_pages,x
    bne .early_failure
    sta .pages
    lda boot_stock_buffer+7
    cmp .expected_packets,x
    bne .early_failure
    lda boot_stock_buffer+mirror_bank_offset
    cmp #$ff
    bne .early_failure

    lda boot_stock_buffer+8
    sta .expected_sum
    lda boot_stock_buffer+9
    sta .expected_rolling
    lda #0
    sta boot_stock_buffer+8
    sta boot_stock_buffer+9
    jsr .check_page
    lda .expected_sum
    sta boot_stock_buffer+8
    lda .expected_rolling
    sta boot_stock_buffer+9
    jsr .send_page

.next_page:
    inc .page
    jsr .read_page
    bcs .failure
    ldx .page
    inx
    cpx .pages
    beq .last
    cmp #0
    bne .failure
    jsr .check_page
    jsr .send_page
    jmp .next_page

.last:
    cmp #$40
    bne .failure
    jsr .check_page
    lda .sum
    cmp .expected_sum
    bne .failure
    lda .rolling
    cmp .expected_rolling
    bne .failure
    jsr .send_page
!if ordinal_syntax { jsr .install_syntax }
    clc
    bcc .close
.failure:
    sec
.close:
    php
    jsr $ffcc                   ; CLRCHN
    lda #2
    jsr $ffc3                   ; CLOSE
    plp
    rts

!if ordinal_archives {
load_standalone_archives:
    jsr load_stock_archive
    bcs .done
    lda #3
    ldx .device
    ldy #3
    jmp load_stock_archive
.done:
    rts
}

!if ordinal_syntax {
; Install only the exchange trampoline past the fixed-array header.
; The workers remain in REU until a native syntax call borrows them.
.install_syntax:
    ldy .host
    cpy #3
    bcc .not_syntax
    php
    sei
    jsr .setup_transfer
    lda #$e0
    sta $df02
    sta $df04
    lda #$fe
    sta $df03
    lda .syntax_page-3,y
    clc
    adc #2
    sta $df05
    lda .bank
    sta $df06
    lda #32
    sta $df07
    lda #$91
    sta $df01
    lda .bank
    sta $fefd
    plp
.not_syntax:
    rts
.syntax_page: !byte standalone_ordinal_syntax_page,readyos_ordinal_syntax_page
}

.read_page:
    ldx #0
    stx .index
.read_byte:
    jsr $ffcf                   ; CHRIN
    ldx .index
    sta boot_stock_buffer,x
    jsr $ffb7                   ; READST
    inc .index
    beq .last_byte
    cmp #0
    beq .read_byte
.bad_page:
    sec
    rts
.last_byte:
    cmp #0
    beq .page_ready
    cmp #$40
    bne .bad_page
.page_ready:
    clc
    rts

.check_page:
    ldx #0
.check_byte:
    lda boot_stock_buffer,x
    clc
    adc .sum
    sta .sum
    clc
    adc .rolling
    sta .rolling
    inx
    bne .check_byte
    rts

.send_page:
    lda #$90
.transfer_page:
    php
    sei
    pha
    jsr .setup_transfer
    lda .page
    ldy .host
    clc
    adc .start_pages,y
    sta $df05
    lda .bank
    sta $df06
    lda #1
    sta $df08
    pla
    sta $df01
    plp
    rts

; A names the admitted stock bank, X the mirror bank, and Y the work bank.
; Publish the mirror identity only after checking against the linked product.
mirror_record_stock:
    sta .archive_bank
    sta .primary_bank
    stx .mirror_bank
    sty .work_bank
    cpx .primary_bank
    bne +
    sec
    rts
+   lda #1
    sta .host
    lda #record_nested_mirror_delta
    sta .mirror_delta+1
    lda #record_nested_first_page
    sta .page
    lda #record_nested_end_page
    jsr .copy_checked_pages
    lda .sum
    cmp #record_nested_sum
    bne .mirror_bad
    lda .rolling
    cmp #record_nested_rolling
    bne .mirror_bad
    lda #0
    sta .mirror_delta+1
    lda #record_first_page
    sta .page
    lda #record_end_page
    jsr .copy_checked_pages
    lda .sum
    cmp #record_payload_sum
    bne .mirror_bad
    lda .rolling
    cmp #record_payload_rolling
    bne .mirror_bad
    lda .work_bank
    cmp #$ff
    beq .publish_mirror
    cmp .mirror_bank
    beq .mirror_bad
    sta .primary_bank
    lda #record_work_page
    sta .page
    lda #record_work_end
    jsr .copy_checked_pages
    lda .sum
    ora .rolling
    bne .mirror_bad
    lda #record_array_page
    sta .page
    lda #record_array_end
    jsr .copy_checked_pages
    lda .sum
    ora .rolling
    bne .mirror_bad
.publish_mirror:
    lda .archive_bank
    sta .primary_bank
    lda #0
    sta .page
    jsr .read_primary_page
    lda .mirror_bank
    sta boot_stock_buffer+mirror_bank_offset
    jsr .send_page
    clc
    rts
.mirror_bad:
    sec
    rts
.copy_checked_pages:
    sta .end_page+1
    lda #0
    sta .sum
    sta .rolling
.mirror_page:
    jsr .read_primary_page
    jsr .check_page
    lda .mirror_bank
    sta .bank
    lda .page
    pha
    clc
.mirror_delta:
    adc #0
    sta .page
    jsr .send_page
    pla
    sta .page
    inc .page
    lda .page
.end_page:
    cmp #0
    bne .mirror_page
    rts
.read_primary_page:
    lda .primary_bank
    sta .bank
    lda #$91
    jmp .transfer_page

; Bank two mirrors bank zero on a 128 KiB REU. Check before writing the
; archive so a failed startup cannot damage the resident stock.
.probe_bank:
    lda #2
.probe_candidate:
    sta .probe_target
    php
    sei
    ldx #0
    ldy #$91
    jsr .probe_byte
    lda boot_probe_buffer
    sta .probe_original
    ldx .probe_target
    jsr .probe_byte
    lda boot_probe_buffer
    pha
    lda .probe_original
    eor #$ff
    sta boot_probe_buffer
    ldy #$90
    jsr .probe_byte
    ; Re-read backed RAM at a fixed address before VERIFY so an unbacked
    ; candidate cannot return the value left on the REU bus by the write.
    ldx #0
    ldy #$91
    jsr .probe_byte
    lda boot_probe_buffer
    eor .probe_original
    sta .probe_result
    lda .probe_original
    eor #$ff
    sta boot_probe_buffer
    ldx .probe_target
    ldy #$93
    jsr .probe_byte
    lda $df00
    and #$60
    eor #$40
    ora .probe_result
    sta .probe_result
    pla
    sta boot_probe_buffer
    ldx .probe_target
    ldy #$90
    jsr .probe_byte
    plp
    lda .probe_result
    cmp #1
    rts

; ReadyOS's type table may leave virtual banks free beyond physical REU.
; Stop at the first power of two that cannot retain a distinct byte.
detect_reu_ceiling:
    lda #2
.detect:
    jsr .probe_candidate
    lda .probe_target
    bcs .limit
    asl
    bne .detect
    lda #$ff                    ; bank 255 remains the allocator sentinel
.limit:
    rts

.setup_transfer:
    lda $df00
    lda #0
    sta $df09                   ; interrupt mask
    sta $df0a                   ; address control
    sta $df02
    sta $df04
    sta $df07
    lda #>boot_stock_buffer
    sta $df03
    rts

.probe_byte:
    jsr .setup_transfer
    lda #<boot_probe_buffer
    sta $df02
    lda #>boot_probe_buffer
    sta $df03
    stx $df06
    lda #0
    sta $df05
    sta $df08
    inc $df07
    lda #$40                    ; fix the REU address, including read prefetch
    sta $df0a
    sty $df01
    rts

.magic: !text "RPSC",1
!if standalone_archive_pages > 256 | readyos_archive_pages > 256 | readyos_assembly_archive_pages > 256 {
    !error "system archive exceeds an REU bank"
}
; The last-page comparison wraps X on page $ff.
.expected_pages: !byte standalone_archive_pages & 255, readyos_archive_pages & 255, readyos_assembly_archive_pages & 255
!if ordinal_archives { !byte standalone_ordinal_archive_pages & 255,readyos_ordinal_archive_pages & 255 }
.expected_packets: !byte standalone_archive_packets,readyos_archive_packets,readyos_assembly_archive_packets
!if ordinal_archives { !byte standalone_ordinal_archive_packets,readyos_ordinal_archive_packets }
.start_pages: !byte standalone_archive_start,readyos_archive_start,readyos_assembly_archive_start
!if ordinal_archives { !byte standalone_ordinal_archive_start,readyos_ordinal_archive_start }
.name_low: !byte <.standalone,<.readyos,<.readyos_assembly
!if ordinal_archives { !byte <.standalone_ordinal,<.readyos_ordinal }
.name_high: !byte >.standalone,>.readyos,>.readyos_assembly
!if ordinal_archives { !byte >.standalone_ordinal,>.readyos_ordinal }
.standalone: !text "RPSTKS,S"
.readyos: !text "RPSTKH,S"
.readyos_assembly: !text "RPASMH,S"
!if ordinal_archives {
.standalone_ordinal: !text "RPORDS,S"
.readyos_ordinal: !text "RPORDH,S"
}
.bank: !byte 0
.device: !byte 0
.host: !byte 0
.page: !byte 0
.pages: !byte 0
.index: !byte 0
.sum: !byte 0
.rolling: !byte 0
.expected_sum: !byte 0
.expected_rolling: !byte 0
.probe_original: !byte 0
.probe_result: !byte 0
.probe_target: !byte 0
.primary_bank: !byte 0
.archive_bank: !byte 0
.mirror_bank: !byte 0
.work_bank: !byte 0

; Both cold launchers reset the editor before displaying the prompt.
boot_stock_buffer = $8000
; The bank ceiling can be checked before the launcher reads its own seeds.
boot_probe_buffer = $07ff
!if * > boot_probe_buffer-1 { !error "stock archive loader exceeds disposable screen RAM" }
