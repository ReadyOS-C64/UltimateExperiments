; The importing DLL owns the buffer, including when another DLL called it.
; Run-only gates supply the slot's buffer page in Y and keep the word stack ABI.
!zone buffer_gate_address
buffer_gate_address:
    txa
    sec
    sbc #8
    cmp #4
    bcc .buffer
    sbc #4
    cmp #4
    bcc +
    lda #4
+   ldx #<array_gates
    ldy #>array_gates
    asl
    asl
    asl
    clc
    adc pending_slot
    sta gate_index
    asl
    asl
    adc gate_index               ; 5 * index fits in a byte
    stx gate_index
    adc gate_index
    bcc +
    iny
+   clc
    rts
.buffer:
    asl
    asl
    asl
    ora pending_slot
    asl
    asl
    ldy #>buffer_gates
    clc
    rts

!zone reset_unit_buffer
reset_unit_buffer:
    lda pending_providers
    and #provider_array
    beq .buffer
    lda pending_slot
    ora #>array_data_ram
    ldx #1
    jsr clear_ram_pages
    jsr clear_wide_array
    lda magic+2
    cmp #object_array_initial
    bcc .buffer
    jsr copy_array_initial
.buffer:
    lda pending_providers
    and #provider_buffer+provider_buffer_transfer
    beq .done
    lda pending_slot
    asl
    adc #>buffer_ram
!if hosted {
    ldx parser_helpers_bank
    inx
    beq .resident
}
    tay
    cpy buffer_owner
    bne +
    lda #$ff
    sta buffer_owner
+   jsr describe_buffer_backing
    jmp dma_zero_reu
!if hosted {
.resident:
    ldx #buffer_pages
    jmp clear_ram_pages
}
.done:
    rts

!zone transfer_unit_buffer
transfer_unit_buffer:
    jsr check_heap_transfer
    bcs .done
    ldy dma_c64+1
    jsr select_unit_buffer
    sty dma_c64+1
    jmp copy_heap_transfer
.done:
    rts

; Y identifies the slot's old fixed page even when it uses REU backing.
; Return the selected physical page in Y. Only valid, dirty owners are saved.
!zone select_unit_buffer
select_unit_buffer:
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    beq .done
}
    cpy buffer_owner
    beq .ready
    tya
    pha
    lda dma_len
    sta buffer_saved_length
    lda dma_len+1
    sta buffer_saved_length+1
    lda buffer_dirty
    beq .load
    ldy buffer_owner
    bmi .load
    jsr describe_buffer_backing
    lda #$90
    jsr dma
.load:
    pla
    tay
    sty buffer_owner
    lda #0
    sta buffer_dirty
    jsr describe_buffer_backing
    lda #$91
    jsr dma
    lda buffer_saved_length
    sta dma_len
    lda buffer_saved_length+1
    sta dma_len+1
.ready:
    ldy #>buffer_ram
.done:
    rts

describe_buffer_backing:
    tya
    clc
    adc #((>buffer_backing_reu)-(>buffer_ram)) & $ff
    sta dma_reu+1
!if hosted {
    lda parser_helpers_bank
} else {
    lda #0
}
    sta dma_reu+2
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    lda #>buffer_ram
    sta dma_c64+1
    lda #buffer_pages
    sta dma_len+1
    rts

buffer_owner: !byte $ff
buffer_dirty: !byte 0
buffer_saved_length: !word 0

; A is the destination page and X is a nonzero count of full pages.
clear_ram_pages:
    sta dma_c64+1
    lda #0
    sta dma_c64
    sta dma_len
    stx dma_len+1
    lda #<zero_seed_offset
    sta dma_reu
    lda host_reu_page
    clc
    adc #>zero_seed_offset
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    jmp dma_fill_ram

buffer_range:
    lda #err_buffer_range
    jmp runtime_value_error
; Y is the high-byte offset including the return address of this helper.
read_word_arg:
    tsx
    stx word_arg_sp
    tya
    clc
    adc word_arg_sp
    tax
    lda $0100,x
    tay
    inx
    lda $0100,x
    pha
    tya
    tax
    pla
    rts

word_arg_sp: !byte 0


; Native word providers return zero and preserve the first error for Run.
runtime_value_error:
    ldx last_error
    bne +
    sta last_error
+   lda #0
    tax
    rts
