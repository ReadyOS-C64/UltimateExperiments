; The fixed-array worker handles its own tags first when it is loaded.
; Its fallback and the frame fallback are both absolute JMP operands.
!zone patch_record_index_dispatch
arm_record_index_dispatch:
    lda #<dispatch_banked_record_bound
    ldx #>dispatch_banked_record_bound
    bne .patch
release_record_index_dispatch:
    lda #<classify_wide_bound
    ldx #>classify_wide_bound
.patch:
    php
    sei
    pha
    lda array_value_bound_dispatch
    cmp #<dispatch_array_value_bound
    bne .frame
    lda array_value_bound_dispatch+1
    cmp #>dispatch_array_value_bound
    bne .frame
    pla
    sta array_value_ordinary_dispatch
    stx array_value_ordinary_dispatch+1
    plp
    rts
.frame:
    pla
    sta array_value_bound_dispatch
    stx array_value_bound_dispatch+1
    plp
    rts
