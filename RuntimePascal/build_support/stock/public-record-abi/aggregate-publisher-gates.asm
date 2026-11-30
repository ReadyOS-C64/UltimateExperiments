; Each entry keeps the argument and processor status while selecting
; the banked worker. The worker's carry is the gate's result.
!macro publisher_gate .target {
    php
    pha
    lda #<.target
    sta banked_publisher_target
    lda #>.target
    bne call_banked_publisher
}
open_bounded_wire_header:
    +publisher_gate read_bounded_wire_header
fix_bounded_wire_offsets:
    +publisher_gate fix_signature_root_offsets
check_bounded_import_capacity:
    +publisher_gate compare_bounded_import_capacity

!zone call_banked_publisher
call_banked_publisher:
    sta banked_publisher_target+1
    pla
    sta .argument+1
    sei
    lda $01
    pha
    and #$fd
    sta $01
.argument:
    lda #0
banked_publisher_target = *+1
    jsr $ffff
    pla
    sta $01
    bcs .failed
    plp
    clc
    rts
.failed:
    plp
    sec
    rts
