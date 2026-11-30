; The checked indexed bundle installs this entry before the loader scratch
; at $5900 and above is available. The seed carries two transient loaders.
!zone checkout_record_run_seed
checkout_record_run_seed:
    lda required_heap_providers
    and #provider_array_value
    bne .read
    clc
    rts
.read:
    jsr read_run_stock
    bcs .io
    lda run_stock_end-2
    cmp #<record_run_seed_seal
    bne .damaged
    lda run_stock_end-1
    cmp #>record_run_seed_seal
    bne .damaged
    lda run_stock_start
    cmp #<checkout_array_value_worker
    bne .damaged
    lda run_stock_start+1
    cmp #>checkout_array_value_worker
    bne .damaged
    lda run_stock_start+record_run_seed_second
    cmp #<mount_record_index_worker
    bne .damaged
    lda run_stock_start+record_run_seed_second+1
    cmp #>mount_record_index_worker
    bne .damaged
    lda #<run_stock_start
    sta dma_c64
    lda #>run_stock_start
    sta dma_c64+1
    ldx #>run_stock_end
    jsr checksum_through_page
    bne .damaged
    jsr unpack_two_staged_blocks
    ldx #max_modules-1
.scan_closure:
    lda slot_bits,x
    bit required_slots
    beq .next_slot
    lda module_heap_providers,x
    and #provider_string_value|provider_array_value
    cmp #provider_array_value
    beq .record                   ; the aggregate version's slot encoding
.next_slot:
    dex
    bpl .scan_closure
    jmp checkout_array_value_worker
.record:
    jsr checkout_array_value_worker
    bcs .done
    ldx #$ff                      ; disk-backed Record stock on both hosts
    jsr mount_record_index_worker
    bcs .rollback
    bit string_concat_page        ; the Run closure holds a transient lease
.done:
    rts
.rollback:
    ldx run_high
    jsr finish_array_value_run
    jmp fail
.io:
    lda #err_source_io
    bne .failed
.damaged:
    lda #err_reu
.failed:
    jmp fail
