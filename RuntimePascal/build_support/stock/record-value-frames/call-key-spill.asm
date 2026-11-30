; The parser's term keys stay virtual. Only overflow records use REU.
; The worker survives both Parse and Emit in the diagnostic compiler loan.
!ifndef call_spill_ram { call_spill_ram = module_ram }
!ifndef call_spill_split { call_spill_split = 0 }
!ifdef readyos_token {
    call_spill_backing = call_key_spill_reu
} else {
    call_spill_backing = asm_macro_library_reu
}
!if <call_spill_backing <> 0 { !error "call-key backing must be page aligned" }
!if overflow_call_end-module_ram > $300 { !error "call-key backing exceeds three pages" }
!if ((call_key_size & 1) = 0) | (max_call_keys-primary_call_keys >= $100) {
    !error "overflow keys would repeat a low byte before reaching the limit"
}

!ifndef native_record_values { !source "call-key-open.asm" }

* = call_spill_ram
!if call_spill_split = 0 { +open_call_spill }

stage_spill_key:
!ifdef native_pascal_record_results {
    sta spill_saved_low+1
    sty spill_saved_high+1
} else {
    sta spill_cursor
    sty spill_cursor+1
}
    lda #<spill_buffer
    sta call_write+1
    lda #>spill_buffer
    sta call_write+2
spill_commit_done:
    rts

!zone commit_spill_key
commit_spill_key:
    ldy call_write+2
    cpy #>spill_buffer
!ifdef native_pascal_record_results {
    bne spill_commit_done
    lda call_write+1
    bpl spill_commit_done
spill_saved_low:
    lda #0
spill_saved_high:
    ldy #0
} else {
    bne .done
    lda spill_cursor
    ldy spill_cursor+1
}
    sta call_write+1
    sty call_write+2
    ldx #call_key_size-1
    jsr spill_descriptor
!ifdef readyos_token {
    ; The next native build must restore the overwritten stock before use.
    lda qualifier_native_dirty
    ora #call_key_spill_dirty
    sta qualifier_native_dirty
}
    lda #$90
    jmp dma
!ifndef native_pascal_record_results {
.done:
    rts
}

!zone sign_spill_key
sign_spill_key:
    ldx #call_key_size-1
    lda call_key_type+2
    cmp #>module_ram
    bcs .spill
    lda actual_signature
    jmp call_key_type
.spill:
    tya
    pha
    lda actual_signature
    sta spill_buffer
    lda call_key_type+1
    ldy call_key_type+2
    clc
    adc #call_key_size-1
    bcc +
    iny
+   ldx #1
    jsr spill_descriptor
    lda #$90
    jsr dma
    ldx #call_key_size-1
    pla
    tay
    lda #term_external
    rts

!zone read_spill_key
read_spill_key:
    cpy #>module_ram
    bcc .decode
    stx .restore_x+1
    ldx #call_key_size
    jsr spill_descriptor
    lda #$91
    jsr dma
.restore_x:
    ldx #0
    lda #<spill_buffer
    ldy #>spill_buffer
.decode:
    sta unpack_call_key_get+1
!ifdef native_record_values {
    jmp resume_unpack_call_key
} else {
    jmp unpack_call_key+3
}

spill_descriptor:
    sta dma_reu
    tya
    clc
    adc #((>call_spill_backing)-(>module_ram))&$ff
    sta dma_reu+1
!ifdef readyos_token {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
    lda #<spill_buffer
    sta dma_c64
    lda #>spill_buffer
    sta dma_c64+1
    stx dma_len
    lda #0
    sta dma_len+1
    rts

call_spill_end:
!ifdef native_pascal_record_results {
    ; The 12 encoded name bytes expand to 16. Input starting four
    ; bytes into the decode row stays ahead of the stores. The
    ; signature byte at the end reads and writes the same address.
    !if call_key_size <> 13 { !error "unexpected in-place call-key layout" }
    spill_buffer = decoded_call_key+4
    call_spill_work_end = call_spill_end
    !if (<compiler_key_ram > $80) | (<spill_buffer < $80) | (>spill_buffer <> >compiler_key_ram) | (>spill_buffer <> >(spill_buffer+call_key_size-1)) | (>spill_buffer >= >module_ram) {
        !error "in-place call-key input overlaps primary or virtual keys"
    }
} else {
spill_cursor = call_spill_end
spill_buffer = spill_cursor+2
call_spill_work_end = spill_buffer+call_key_size
}
!ifdef parameter_kind_scratch {
    !if call_spill_work_end > parameter_kinds { !error "call-key scratch overlaps the parameter kind row" }
}

!if call_spill_split {
    !if call_spill_work_end > module_ram+$300 { !error "combined workers exceed the three-page loan" }
    !ifndef native_record_values {
        !pseudopc prepare_call_key_space { +open_call_spill }
    }
    !if *-call_spill_end > parse_comparison-prepare_call_key_space {
        !error "spill reservation gateway crosses the next Parse helper"
    }
} else {
    !if call_spill_work_end > module_ram+$100 { !error "call-key worker exceeds the diagnostic page" }
}
