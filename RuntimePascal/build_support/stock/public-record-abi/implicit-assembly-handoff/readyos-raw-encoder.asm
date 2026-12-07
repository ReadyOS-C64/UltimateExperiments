; The graph has passed its linked check. Copy the gate before the signed
; worker returns the graph page. Emit still owns the native map loan.
!zone stage_readyos_asm_encoder
    ldx #.wire_end-.wire-1
.copy:
    lda .wire,x
    sta load_readyos_asm_encoder,x
    dex
    bpl .copy
    jmp macro_graph_commit
.wire:
!pseudopc load_readyos_asm_encoder {
!source "src/readyos-encoder-reader.asm"
    !if * > string_assignment_delimiter { !error "encoder gate exceeds the native map loan" }
}
.wire_end:
!if load_readyos_asm_encoder < asm_macro_map_ram+asm_macro_map_size {
    !error "encoder gate overlaps the macro diagnostic map"
}
