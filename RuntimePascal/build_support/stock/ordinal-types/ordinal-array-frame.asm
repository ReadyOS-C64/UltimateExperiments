; These short continuations execute only during the current routine's
; Parse. The callback tail is rebuilt before each routine. It can then
; call the normal translator after the coordinator loan is returned.
!zone mount_nominal_frame_callbacks
mount_nominal_frame_callbacks:
    ldx #nested_frame_callbacks_end-nested_frame_callbacks_seed-1
.copy:
    lda nested_frame_callbacks_seed,x
    sta ordinal_frame_callback_ram,x
    dex
    bpl .copy
    ldx #max_routine_locals-1
    lda #0
.clear:
    sta ordinal_array_frame_axes,x
    dex
    bpl .clear
    sta routine_packed_bytes
    clc
    rts

nested_frame_callbacks_seed:
!pseudopc ordinal_frame_callback_ram {
!zone finish_nominal_local_type
finish_nominal_local_type:
    bcc +
    jsr pointer_named_kind
+   dec ordinal_array_context
    rts

!if * <> ordinal_frame_callback_ram+9 {
    !error "Frame-bound callback entry moved"
}
!zone read_checked_frame_origin
read_checked_frame_origin:
    lda ordinal_array_frame_axes,x
    beq .numeric
    pla                           ; discard the checked-origin helper return
    pla
    txa
    tay
    lda #array_frame_index
    jmp ordinal_array_action
.numeric:
    ldy routine_local_record_first,x
    rts

!if * <> ordinal_frame_callback_ram+27 {
    !error "Frame-copy callback entry moved"
}
prepare_checked_frame_copy:
    jsr guard_nominal_frame_copy
    tay
    txa
    ora #frame_string_slot
    tax
    tya
    rts
!if * <> ordinal_frame_callback_ram+37 {
    !error "Nominal array-copy guard entry moved"
}
!zone guard_nominal_frame_copy
guard_nominal_frame_copy:
    ldy ordinal_array_frame_axes,x
    bne .bad
    rts
.bad:
    jmp syntax_at_name

!if * <> ordinal_frame_callback_ram+46 | * > branch_mode+max_statements {
    !error "Frame callbacks cross the Parse local lifetime"
}
}
nested_frame_callbacks_end:
