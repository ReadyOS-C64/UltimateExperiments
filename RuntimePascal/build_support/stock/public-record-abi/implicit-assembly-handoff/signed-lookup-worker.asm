mount_signed_worker:
!ifdef asm_value_worker_ram {
    lda #>asm_signed_roots_low
} else {
    lda #>asm_field_worker_ram
}
!ifdef asm_value_worker_ram {
    ldy #>asm_value_packet_end
} else {
    ldy #>asm_owned_ram
}
    jsr park_execution_range
!if hosted {
    ; Parse cleared bit zero and this worker mounts once per Build.
    ; Set that bit while keeping the type-packet loan in bit seven.
    inc asm_graph_helpers_dirty
}
!ifdef asm_value_worker_ram {
    !source "asm-value-stock-loader.asm"
} else {
    ldx #signed_worker_end-signed_worker-1
-   lda signed_worker,x
    sta asm_signed_worker_ram,x
    dex
    cpx #$ff
    bne -
    jmp asm_graph_field_seed
    !source "asm-signed-dispatch.asm"
}
