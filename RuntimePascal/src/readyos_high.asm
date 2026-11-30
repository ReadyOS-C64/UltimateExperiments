; KERNAL and the ReadyOS shim leave this code inside the app snapshot.
; On handoff, the parser and linker are idle, so their staging pages
; can carry the app-managed high RAM through the ordinary snapshot.
suspend_host:
    jsr park_library
    jsr invalidate_run_providers
    ; Repopulate the contiguous tool seeds before the host snapshots RAM.
    lda #>asm_abi_snapshot_ram
    ldy #>(host_high_stage-asm_abi_snapshot_ram)
    jsr stage_compiler_seeds
    lda #>asm_record_snapshot_ram
    ldy #>(asm_validate_snapshot_ram+asm_validate_token_bytes-asm_record_snapshot_ram)
    jsr stage_compiler_seeds
    jsr stage_macro_control_seed
    lda #>app_high_ram
    jsr copy_high_helpers
    jmp host_leave

; After parking the library, its execution pages also carry tool seeds.
stage_compiler_seeds:
    sta dma_c64+1
    sec
    sbc #$10
    jsr source_reu_setup
    lda host_reu_bank
    sta dma_reu+2
    sty dma_len+1
    lda #$91
    jmp dma

restore_high_helpers:
    lda #>host_high_stage
!zone copy_high_helpers
copy_high_helpers:
    sta .read+2
    eor #(>app_high_ram) XOR (>host_high_stage)
    sta .write+2
    ldx #app_high_pages
    ldy #0
.read:
    lda app_high_ram,y
.write:
    sta host_high_stage,y
    iny
    bne .read
    inc .read+2
    inc .write+2
    dex
    bne .read
    rts
