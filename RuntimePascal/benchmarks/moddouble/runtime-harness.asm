; The benchmark driver includes the application's symbols before this file.
* = $033c
benchmark_start:
    cld
    jsr host_reu_claim
    jsr runtime_init
    bcs benchmark_failed
benchmark_load_source:
    jsr build_current
    bcs benchmark_failed
    ; Stage the exact object and checksum that the disk writer uses.
    lda #phase_disk
    jsr overlay_load
    lda #0
    sta disk_prefix
    jsr stage_saved_object
    bcs benchmark_failed
benchmark_built:
    ldx benchmark_more_sources  ; monitor clears this after the last Build
    bne benchmark_load_source
benchmark_warm:
    jsr run_current
    bcs benchmark_failed
    jsr benchmark_save_result
benchmark_measure:
    jsr run_current
    bcs benchmark_failed
    jsr benchmark_save_result
benchmark_finished:
    jmp benchmark_finished
benchmark_failed:
    jmp benchmark_failed

benchmark_save_result:
    sta benchmark_result
    stx benchmark_result+1
    rts
benchmark_result: !word 0
benchmark_more_sources: !byte 0
