; A compact extension owns one half-page. A full extension owns both.
; Exclude the old generation while choosing its replacement. Nothing is
; written to REU until the candidate has passed binding and validation.
!zone choose_extension
choose_extension:
    lda #0
    sta extension_used
    ldx #max_modules-1
.slot:
    cpx pending_slot
    beq .next_slot
    ldy module_extensions,x
    beq .next_slot
    bmi .next_slot              ; the overflow page is private to its slot
    lda module_compact_size,x
    bne .half
    lda pair_bits-1,y
    bne .mark
.half:
    lda slot_bits-1,y
.mark:
    ora extension_used
    sta extension_used
.next_slot:
    dex
    bpl .slot
    ldy #0
    lda pending_compact_size
    beq .full
.compact:
    lda slot_bits,y
    bit extension_used
    beq .found
    iny
    cpy #cache_extension_halves
    bcc .compact
    rts
.full:
    lda pair_bits,y
    bit extension_used
    beq .found
    iny
    iny
    cpy #cache_extension_halves
    bcc .full
    jmp plan_extension_move
.found:
    iny
    clc
    rts
extension_used: !byte 0
