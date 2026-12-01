; Plan contiguous modules inside a caller-owned REU bank. The same span
; is the input to rp_image_save. Source bytes can be written as soon as
; a module has been registered. Cross-module relocations carry 16-bit
; source and target offsets and are applied directly to staged code.
; Enter with I/O mapped. Claim the physical bank before calling Reset.

rp_wide_slots = 8
rp_wide_total_slots = rp_wide_slots+1
rp_wide_err_size = 1
rp_wide_err_slots = 2
rp_wide_err_offset = 3
rp_wide_err_dma = 4
rp_wide_low = 0
rp_wide_high = 1
rp_wide_word = 2
rp_wide_runtime_error = rp_image_start+$f3
rp_wide_runtime_work = rp_wide_runtime_error+1

!zone rp_wide_link

; A is the physical bank returned by the app's ownership API.
rp_wide_reset:
    sta rp_wide_bank
    lda #0
    sta rp_wide_count
    sta rp_wide_size
    sta rp_wide_size+1
    sta rp_wide_runtime
    sta rp_wide_runtime+1
    rts

; Reserve the launch page without consuming a module slot.
rp_wide_begin_app:
    jsr rp_wide_reset
    inc rp_wide_size+1
    rts

; Input: rp_wide_length, nonzero. Return A=slot and rp_wide_offset
; relative to the start of the REU bank. Load address is $1000 + offset.
rp_wide_add:
    php
    cld
    ldx rp_wide_count
    cpx #rp_wide_slots
    bcs .full
    bcc .size

; The bundled runtime library is appended after the user modules.
rp_wide_add_provider:
    php
    cld
    ldx rp_wide_count
    cpx #rp_wide_total_slots
    bcs .full
.size:
    lda rp_wide_length
    ora rp_wide_length+1
    beq .bad_size
    clc
    lda rp_wide_size
    adc rp_wide_length
    tay
    lda rp_wide_size+1
    adc rp_wide_length+1
    bcs .bad_size
    cmp #>rp_image_max_size
    bcc .register
    bne .bad_size
    cpy #<rp_image_max_size
    bne .bad_size
.register:
    pha
    lda rp_wide_size
    sta rp_wide_module_lo,x
    sta rp_wide_offset
    lda rp_wide_size+1
    sta rp_wide_module_hi,x
    sta rp_wide_offset+1
    lda rp_wide_length
    sta rp_wide_module_length_lo,x
    lda rp_wide_length+1
    sta rp_wide_module_length_hi,x
    sty rp_wide_size
    pla
    sta rp_wide_size+1
    inc rp_wide_count
    txa
    plp
    clc
    rts
.full:
    lda #rp_wide_err_slots
    plp
    sec
    rts
.bad_size:
    lda #rp_wide_err_size
    plp
    sec
    rts

!zone rp_wide_relocate
.slot_error:
    lda #rp_wide_err_slots
    plp
    sec
    rts
.offset_error:
    lda #rp_wide_err_offset
    plp
    sec
    rts

; X = source slot, Y = target slot. rp_wide_operand names the little-endian
; word to replace in the source. rp_wide_symbol names the byte in the
; target. Success and failures clobber A/X/Y and leave the arena intact
; for all rejected parameters.
rp_wide_relocate:
    php
    lda #rp_wide_word
    bne .kind

; Same operands as rp_wide_relocate. A selects a low byte, high byte or word.
rp_wide_relocate_kind:
    php
.kind:
    cld
    cmp #rp_wide_word+1
    bcs .offset_error
    sta rp_wide_patch_kind
    cpx rp_wide_count
    bcs .slot_error
    cpy rp_wide_count
    bcs .slot_error
    ; Validate the last byte of the operand against the source extent.
    cmp #rp_wide_word            ; carry adds exactly one for word operands
    lda rp_wide_operand
    adc #0
    sta rp_wide_second
    lda rp_wide_operand+1
    adc #0
    bcs .offset_error
    cmp rp_wide_module_length_hi,x
    bcc .source_ok
    bne .offset_error
    lda rp_wide_second
    cmp rp_wide_module_length_lo,x
    bcs .offset_error
.source_ok:
    lda rp_wide_symbol+1
    cmp rp_wide_module_length_hi,y
    bcc .target_ok
    bne .offset_error
    lda rp_wide_symbol
    cmp rp_wide_module_length_lo,y
    bcs .offset_error
.target_ok:
    sei
    lda rp_wide_module_lo,y
    clc
    adc rp_wide_symbol
    sta rp_wide_patch
    lda rp_wide_module_hi,y
    adc rp_wide_symbol+1
    clc
    adc #>rp_image_start
    sta rp_wide_patch+1

    lda rp_wide_module_lo,x
    clc
    adc rp_wide_operand
    sta $df04
    lda rp_wide_module_hi,x
    adc rp_wide_operand+1
    sta $df05
    lda rp_wide_bank
    sta $df06
    ldx #1
    lda rp_wide_patch_kind
    cmp #rp_wide_word
    bne .part
    inx
.part:
    cmp #rp_wide_high
    bne .address
    lda rp_wide_patch+1
    sta rp_wide_patch
.address:
    lda #<rp_wide_patch
    sta $df02
    lda #>rp_wide_patch
    sta $df03
    stx $df07
    lda #0
    sta $df08
    sta $df09
    sta $df0a
    lda #$90
    sta $df01
    lda $df00
    and #$40
    beq .dma_error
    plp
    clc
    rts
.dma_error:
    plp
    lda #rp_wide_err_dma
    sec
    rts
rp_wide_length: !word 0
rp_wide_offset: !word 0
rp_wide_size: !word 0
rp_wide_runtime: !word 0        ; native Pascal helpers, if a module needed them
rp_wide_operand: !word 0
rp_wide_symbol: !word 0
rp_wide_count: !byte 0
rp_wide_bank: !byte 0
rp_wide_second: !byte 0
rp_wide_patch: !word 0
rp_wide_patch_kind: !byte 0
rp_wide_module_lo: !fill rp_wide_total_slots,0
rp_wide_module_hi: !fill rp_wide_total_slots,0
rp_wide_module_length_lo: !fill rp_wide_total_slots,0
rp_wide_module_length_hi: !fill rp_wide_total_slots,0
rp_wide_link_data_end:
