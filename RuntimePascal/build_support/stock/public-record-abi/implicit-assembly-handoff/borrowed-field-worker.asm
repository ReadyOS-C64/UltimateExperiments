    ldx #field_worker_end-field_worker-1
-   lda field_worker,x
    sta asm_field_worker_ram,x
    dex
    cpx #$ff
    bne -
    jmp asm_graph_return_tail

!source "asm-borrowed-dispatch.asm"
