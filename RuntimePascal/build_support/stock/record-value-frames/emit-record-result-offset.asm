!zone emit_nonlocal_frame_slot
emit_nonlocal_frame_slot:
    cmp #local_result_id
    bcs .other
    and #max_routine_locals-1
    sec
    adc emit_arity
    !if max_routine_locals+parameter_kind_slots >= $80 {
        !error "nonlocal Record frame offsets must fit seven bits"
    }
    sec
    rol
    bne .offset
.other:
    beq .saved
!if hosted {
    jmp regular_local_offset
} else {
    and #$1f                     ; by-value formal leaves are positive indices
    jmp parameter_stack_offset
}
.saved:
    lda #1
.offset:
    jmp frame_offset_add_temps
