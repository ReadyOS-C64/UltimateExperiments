; These entry addresses stay visible with KERNAL on. The four worker
; jump vectors share a page so the port scope needs one call operand.
!macro array_value_bank_entry .vector {
    sta array_value_saved_low
    lda #<.vector
    sta array_value_bank_target
    jmp call_banked_array_value
}

array_value_snapshot_entry:
    +array_value_bank_entry array_value_worker_ram
array_value_reserve_result_entry:
    +array_value_bank_entry array_value_worker_ram+3
array_value_copy_result_entry:
    +array_value_bank_entry array_value_worker_ram+6
array_value_index_entry:
    +array_value_bank_entry array_value_worker_ram+9

!zone call_banked_array_value
call_banked_array_value:
    stx .extent_high+1
    tsx
    cpx #$18
    bcc .stack
    php
    sei
    lda $01
    pha
    and #$fd
    ora #1                      ; keep I/O visible with both ROMs out
    sta $01
.input:
    lda #0
.extent_high:
    ldx #0
.call:
    jsr array_value_worker_ram
    sta .output+1
    pla
    sta $01
    bcs .fault
    plp
    clc
.output:
    lda #0
    rts
.fault:
    plp
    sec
    lda .output+1
    rts
.stack:
    lda #err_stack
    sec
    jmp runtime_value_error

array_value_saved_low = .input+1
array_value_bank_target = .call+1
!if array_value_run_stack_bias <> 4 {
    !error "Fixed-array Run veneers require four stack bytes"
}
