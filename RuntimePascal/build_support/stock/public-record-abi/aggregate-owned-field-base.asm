; The frame and unit Record layouts share packed field offsets. The
; unit descriptor combines that offset with the already selected arena.
!zone add_owned_record_field_offset
add_owned_record_field_offset:
    ldx array_reference_id
    lda array_base_by_var,x
    clc
    adc record_offset
    sta value
    bcc .done
    inc value+1
.done:
    rts
