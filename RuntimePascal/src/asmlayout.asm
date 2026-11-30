; The first layout uses two bytes at every relaxable branch. Each
; subsequent layout retains widening decisions made against one complete
; previous layout. The final pass checks and emits the stable widths.
asm_max_relaxable = 40
relax_modes = asm_layout_workspace
relax_bodies = relax_modes+asm_max_relaxable
relax_source_lo = relax_bodies+asm_max_relaxable
relax_source_hi = relax_source_lo+asm_max_relaxable
relax_pc_lo = relax_source_hi+asm_max_relaxable
relax_pc_hi = relax_pc_lo+asm_max_relaxable
!if relax_pc_hi+asm_max_relaxable > asm_layout_end { !error "assembler branch records overlap live metadata" }

!zone asm_relaxable
asm_relaxable:
    ldy #7
.find:
    lda asm_name+1
    cmp .branch_mid,y
    bne .next
    lda asm_name+2
    cmp .branch_end,y
    beq .opcode
.next:
    dey
    bpl .find
    jmp asm_symbol_syntax
.opcode:
    lda .branch_opcodes,y
    sta .opcode_byte
    ldx asm_relax_index
    cpx #asm_max_relaxable
    bcc +
    jmp emit_limit
+
    jsr asm_space
    lda asm_pass
    bne .read
    lda asm_cursor
    sta relax_source_lo,x
    lda asm_cursor+1
    sta relax_source_hi,x
    lda body_index
    sta relax_bodies,x
    lda scratch_offset
    sta relax_pc_lo,x
    lda code_page
    sta relax_pc_hi,x
.read:
    jsr asm_read_name
    lda asm_name_length
    beq .undefined
    ldx asm_relax_index
    inc asm_relax_index
    lda relax_modes,x
    sta .long
    lda #0
    sta asm_fixup
    sta asm_number_low
    sta asm_number_high
    lda asm_pass
    beq .layout
    jsr asm_find_label
    bcs .undefined
    jsr asm_check_branch
    lda .long
    bne .absolute
    jsr asm_branch_delta
    bcs .undefined
    sta asm_number_low
    jmp .short
.absolute:
    lda asm_label_lo,x
    sta asm_number_low
    lda asm_label_hi,x
    sta asm_number_high
    lda #rel_image_word
    sta asm_fixup
.layout:
    lda .long
    bne .emit_long
.short:
    lda .opcode_byte
    jsr asm_put
    lda asm_number_low
    jmp asm_put
.emit_long:
    lda .opcode_byte
    eor #$20
    jsr asm_put
    lda #3
    jsr asm_put
    lda #$4c
    jsr asm_put
    jsr asm_write_low
    jmp asm_write_high
.undefined:
    jmp asm_symbol_syntax
.branch_mid: !text "ccemnpvv"
.branch_end: !text "csqielcs"
.branch_opcodes: !byte $90,$b0,$f0,$30,$d0,$10,$50,$70
.opcode_byte: !byte 0
.long: !byte 0

!zone asm_assess_branches
asm_assess_branches:
    lda asm_replay_needed
    beq +
    dec asm_replay_needed
    sec
    rts
+   lda #0
    sta .index
    sta .grew
.next:
    ldy .index
    cpy asm_relax_index
    beq .done
    lda relax_modes,y
    bne .continue
    ldx relax_bodies,y
    stx body_index
    jsr asm_select_body_source
    ldy .index
    lda relax_source_lo,y
    sta asm_cursor
    lda relax_source_hi,y
    sta asm_cursor+1
    lda relax_pc_lo,y
    sta scratch_offset
    lda relax_pc_hi,y
    sta code_page
    jsr asm_read_name
    jsr asm_find_label
    bcc +
    jmp asm_symbol_syntax
+   jsr asm_branch_delta
    bcc .continue
    ldy .index
    lda #1
    sta relax_modes,y
    sta .grew
.continue:
    inc .index
    bne .next
.done:
    lda .grew
    lsr
    rts
.index: !byte 0
.grew: !byte 0

!zone start_asm_abi
start_asm_abi:
!if hosted {
    lda parser_helpers_bank
    cmp #$ff
    bne +
    lda #$90
    jsr transfer_asm_buffers
    inc asm_buffer_loan
+
}
    ldx #3
    jmp load_asm_seed

!if hosted {
; The app snapshot is inactive until the launcher suspends this task.
; Keep bankless per-slot CPU buffers here while the assembler uses them.
transfer_asm_buffers:
    pha
    lda #>(asm_abi_ram-$1000)
    jsr source_reu_setup
    lda #>asm_abi_ram
    sta dma_c64+1
    lda host_reu_bank
    sta dma_reu+2
    lda #>(asm_abi_end-asm_abi_ram)
    sta dma_len+1
    pla
    jmp dma

}

!zone asm_extended_directive
asm_extended_directive:
    lda asm_name_length
    cmp #3
    bne .abi
    lda asm_name
    cmp #'b'
    bne .abi
    lda #1
    sta asm_needs_symbols
    jsr asm_before_code
    jmp asm_relaxable
.abi:
    jsr asm_require_abi
    jmp asm_abi_directive

asm_layout_routine_value:
    jsr asm_require_abi
    jmp abi_routine_value

asm_require_abi:
    lda asm_abi_loaded
    bne +
    jsr start_asm_abi
    jsr asm_install_abi_hooks
    inc asm_abi_loaded
+   rts

prepare_asm_state:
    ldx #17*max_vars-1
-   lda variable_imports,x
    sta asm_state_keys,x
    dex
    cpx #$ff
    bne -
    jsr asm_clear_relaxations
    jsr start_asm_abi
    inc asm_abi_loaded
    rts

asm_clear_relaxations:
    lda #0
    ldx #asm_max_relaxable-1
-   sta relax_modes,x
    dex
    bpl -
    rts

asm_abi_loaded: !byte 0
asm_replay_needed: !byte 0

; The packed layout input is dead before this page receives Parse's keys.
asm_state_keys = asm_layout_workspace-17*max_vars
!if asm_state_keys+17*max_vars > asm_layout_workspace { !error "assembly state keys overlap branch records" }


; The source extension has already moved to REU for Emit. Protect the
; Run pair before decoding another one of the assembler's tools there.
!zone load_asm_owned
abi_begin_record_address:
    txa
    pha
    ldx #2
    jsr .load
    pla
    tax
    jmp abi_record_index_address

restore_asm_loans:
    bit asm_buffer_loan
    bpl .pointer
    ldx #2
    jsr .transfer
.pointer:
    bit asm_buffer_loan
    bvc .private
    ldx #1
    jsr .transfer
.private:
!if hosted {
    lda asm_buffer_loan
    lsr
    bcc .done
    lda #$91
    jmp transfer_asm_buffers
}
    rts

load_asm_pointer:
    jsr load_asm_owned
    ldx #1
    bne .load
load_asm_owned:
    ldx #0
.load:
    lda .loaded,x
    bne .done
    cpx #0
    bne +
    lda #>asm_owned_ram
    ldy #>asm_owned_end
    jsr park_execution_range
+   jsr .transfer
    jsr verify_asm_owned_exchange
    cpx #0
    beq .decode
    lda .loan_flags-1,x
    ora asm_buffer_loan
    sta asm_buffer_loan
.done:
    rts

.decode:
    ; Return the temporary input as soon as the owned tool is decoded.
    jsr unpack_staged_block
    lda #$92
    jmp dma

.transfer:
    lda .source_hi,x
    clc
    adc host_reu_page
    jsr source_reu_setup
    lda .source_lo,x
    sta dma_reu
    lda .target_hi,x
    sta dma_c64+1
!if hosted {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
    lda .length_lo,x
    sta dma_len
    lda .length_hi,x
    sta dma_len+1
    inc .loaded,x
    lda #$92
    jmp dma
.loaded: !byte 0,0,0
.source_lo: !byte <asm_owned_reu,<asm_pointer_reu,<asm_record_reu
.source_hi: !byte >asm_owned_reu,>asm_pointer_reu,>asm_record_reu
.target_hi: !byte >asm_owned_packed_ram,>asm_pointer_ram,>asm_record_ram
.loan_flags: !byte $40,$80
.length_lo: !byte <asm_owned_token_bytes,<asm_pointer_size,<asm_record_size
.length_hi: !byte >asm_owned_token_bytes,>asm_pointer_size,>asm_record_size

