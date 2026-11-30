; A value selector belongs to scalar comparison. A bare result uses
; its handle representation.
!zone probe_saved_pointer_equation_impl
probe_saved_pointer_equation_impl:
    jsr find_saved_pointer_type
    bcs .ordinary
!ifdef native_record_result_fields {
    ; The odd result types are values. The non-pointer even type is Word.
    ; These exits, including the caret check below, already set carry.
    lsr
    bcs .ordinary
    lsr
    beq .ordinary
} else {
    and #signature_arity_mask
    beq .ordinary
}
    jsr indexed_parse_compare
    cmp #'^'
    beq .ordinary
    clc
    rts
.ordinary:
!ifdef native_record_result_fields {
    jmp rewind_name
} else {
    jsr rewind_name
    sec
    rts
}
