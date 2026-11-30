; A packed child offset is relative to the root. The copied width and
; word counts belong to the child, while its first slot uses the root mask.
!zone describe_record_copy_frame
describe_record_copy_frame:
    jsr describe_frame_record
    ldy copy_side
    sta copy_bound,y
    txa
    sta copy_widths,y
record_copy_root_widths = *+1
    lda #0
    ldy record_offset
    jsr frame_record_ordinal
    txa
    ldy copy_side
    clc
    adc copy_owner,y
    sta copy_owner,y
    ; The adjusted local or formal slot is below $100, so carry stays clear.
    rts

; A raw span starts at the high byte of the last word. The Emit path
; adds locals and temporary pushes to this displacement. Positive
; ordinals also cross the explicit arguments, JSR address and packed locals.
!zone raw_record_copy_offset
raw_record_copy_offset:
    lda copy_owner,x
    clc
    adc copy_bound,x
    asl
    eor #$ff
    bcc .formal
    adc #0
    bcc .done                  ; a local span contains at least one word
.formal:
record_copy_formal_bias = *+1
    adc #0                      ; 2*argument words + packed bytes + 3
.done:
    tax
    rts
!if max_packed_frame_bytes+2*max_args*max_routine_locals+3 > $ff {
    !error "Record copy bias no longer fits in one byte"
}
