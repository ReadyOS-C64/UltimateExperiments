; This code is present in the packed shell tail at launcher handoff.
!if parse_cache_reu+parser_size > named_string_owned_reu {
    !error "Named string worker overlaps the backed Parse image"
}
!if named_string_owned_reu+named_string_worker_bytes > edit_cache_reu {
    !error "Named string worker overlaps the backed Edit image"
}
!if source_reu_setup < host_dispatch_end | source_reu_setup >= host_resident_begin {
    !error "Named string handoff requires resident REU setup before shell restore"
}
!if dma < host_dispatch_end | dma >= host_resident_begin {
    !error "Named string handoff requires resident DMA before shell restore"
}

* = save_named_strings_for_launcher
!zone save_named_strings
    ldx parser_helpers_bank
    inx
    beq .leave
    lda #$90
    jsr transfer_named_strings_worker
.leave:
    jmp host_leave
    !fill restore_named_strings_on_resume-*,0

!zone restore_named_strings
    ldx parser_helpers_bank
    inx
    beq .invalidate
    lda #$91
    jsr transfer_named_strings_worker
    jsr check_named_strings_worker
    beq .restore_shell
.invalidate:
    lsr named_strings_available
.restore_shell:
    jmp restore_library_helpers

!zone transfer_named_strings_worker
transfer_named_strings_worker:
    pha
    lda #>named_string_owned_reu
    jsr source_reu_setup
    lda #<named_string_worker_ram
    sta dma_c64
    lda #>named_string_worker_ram
    sta dma_c64+1
    lda #named_string_worker_bytes
    sta dma_len
    pla
    jmp dma

; Match both sums against the packaged worker, including its readiness
; byte. The transfer command and the launcher can freely change RAM.
!zone check_named_strings_worker
check_named_strings_worker:
!ifdef readyos_string_header_stock {
    ; The resumed app has mounted its high helpers. Supply the pinned
    ; footer locally, outside the fetched worker, and reuse their checker.
    !if named_string_worker_ram+named_string_worker_bytes <> $3fe {
        !error "Named string worker must end before its pinned footer"
    }
    lda #named_string_sum_low
    sta $3fe
    lda #named_string_sum_rolling
    sta $3ff
    ldx #4
    jmp checksum_through_page
} else {
    ldx #256-named_string_worker_bytes
    lda #0
    sta ptr                     ; the shell decoder reloads this pointer
.next:
    clc
    adc named_string_worker_ram+named_string_worker_bytes-256,x
    pha
    clc
    adc ptr
    sta ptr
    pla
    inx
    bne .next
    cmp #named_string_sum_low
    bne .done
    lda ptr
    cmp #named_string_sum_rolling
.done:
    rts
}

!if * > save_named_strings_for_launcher+named_string_handoff_bytes {
    !error "Named string handoff exceeds packed shell padding"
}
