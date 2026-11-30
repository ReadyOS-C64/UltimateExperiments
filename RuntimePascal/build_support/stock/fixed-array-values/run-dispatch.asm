; Update the frame worker's existing fallback, whose ReadyOS neighbor
; starts immediately after it. Zero restores the ordinary dispatcher.
!zone set_array_value_bound_dispatch
set_array_value_bound_dispatch:
    cmp #0
    beq .ordinary
    lda #<dispatch_array_value_bound
    ldx #>dispatch_array_value_bound
    bne .install
.ordinary:
    lda #<classify_wide_bound
    ldx #>classify_wide_bound
.install:
    php
    sei
    sta array_value_bound_dispatch
    stx array_value_bound_dispatch+1
    plp
    rts

!zone dispatch_array_value_bound
dispatch_array_value_bound:
    cpx #array_value_bound_tag
    bcc .ordinary
    cpx #array_value_bound_tag+2
    bcs .ordinary
    jmp array_value_index_entry
.ordinary:
array_value_ordinary_dispatch = *+1
    jmp classify_wide_bound

!ifdef native_fixed_array_admission {
; The checked installer temporarily replaced the runner's STX. Preserve
; both return registers and restore every code byte before it snapshots.
finish_array_value_run:
    stx run_high
    php
    sei
    pha
    lda #<classify_wide_bound
    sta array_value_bound_dispatch
!ifdef record_aggregate_run_loan {
    sta array_value_ordinary_dispatch
}
    lda #>classify_wide_bound
    sta array_value_bound_dispatch+1
!ifdef record_aggregate_run_loan {
    sta array_value_ordinary_dispatch+1
}
    lda #$8e                    ; STX absolute
    sta fixed_array_run_return_patch
    lda #<run_high
    sta fixed_array_run_return_patch+1
    lda #>run_high
    sta fixed_array_run_return_patch+2
    pla
    plp
    rts
}
