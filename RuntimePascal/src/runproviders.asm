; A phase switch evicts the heap and buffer code in the Run window.
; Keep provider state and invalidate only roots that used that code.
!zone invalidate_run_providers
invalidate_run_providers:
    lda active_heap_providers
    and #heap_window_providers
    bne .clear
    lda active_providers
    and #provider_buffer|provider_buffer_transfer
    beq .done
.clear:
    lda active_heap_providers
    and #$ff-heap_window_providers
    sta active_heap_providers
    lda active_providers
    and #$ff-provider_buffer-provider_buffer_transfer
    sta active_providers
    txa
    pha
    ldx #max_modules-1
.owner:
    lda module_heap_providers,x
    and #heap_window_providers
    bne .invalidate
    lda module_providers,x
    and #provider_buffer|provider_buffer_transfer
    beq .next
.invalidate:
    jsr invalidate_runnable
.next:
    dex
    bpl .owner
    pla
    tax
.done:
    rts
