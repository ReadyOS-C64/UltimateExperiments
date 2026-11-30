; The caller reserves result words in declaration order. Number their
; frame selectors backwards, from the word nearest the return address.
!zone select_result_or_unit_record
select_result_or_unit_record:
!ifdef record_arena_compiler_ram {
    jsr check_record_result_owner
    bcs .ordinary
} else {
    lda body_type
    cmp #typed_record_value_result
    bne .ordinary
    ; The caller has already identified a dot, so no call suffix is possible.
    jsr pointer_routine_unshadowed
    bcc .ordinary
    jsr implicit_result_type
    bcs .ordinary
}
!ifdef record_arena_compiler_ram {
    clc
    lda #bounded_parse_record_result_field
    jmp bounded_actual_veneer
verified_leaf: !byte 0
} else {
    ldx active_body
    jsr record_result_identity
    sta array_lower
    lda declaration_shapes+1,y
    sta array_lower+1
    jsr describe_frame_record
    adc #record_result_leaf_tag-2 ; carry is set by describe_frame_record
    sta .last+1
    asl
    asl
    asl
    asl
    ora #saved_result_frame
    ldx active_body
    ora body_local_counts,x
    sta body_local_counts,x
!if hosted {
    jsr select_scalar_record_path
} else {
    jsr resolve_record_field
}
    pha
    ldy record_offset
    lda aux                       ; field-path lookup preserves the width mask
    jsr frame_record_ordinal
    txa
    eor #$ff
    sec
verified_leaf = *+1
.last:
    adc #0
    tax
    pla
    clc
    rts
}
.ordinary:
    jmp select_record_field

!ifdef record_arena_compiler_ram {
; The name and dot are still available to the caller.
!zone check_record_result_owner
check_record_result_owner:
    lda body_type
    cmp #typed_record_value_result
    bne .miss
    jsr pointer_routine_unshadowed
    bcc .miss
    jmp implicit_result_type
.miss:
    sec
    rts
}

; Check every leaf separately. A complete Result assignment or a
; returning Exit(value) satisfies every leaf on its path.
!zone verify_record_function_exit
verify_record_function_exit:
    lda #$7f
    ldx active_body
    ldy body_type
    cpy #typed_record_value_result
    bne .next
    ldy body_local_counts,x
    bpl .next
    tya
    and #$70
    lsr
    lsr
    lsr
    lsr
    ora #record_result_leaf_tag
.next:
    sta verified_leaf
.check:
    jsr verify_function_exit
    dec verified_leaf
    lda verified_leaf
    cmp #record_result_leaf_tag
    bcs .check
    rts

!if hosted = 0 {
    !source "record-result-write-classifier.asm"
    !ifdef record_whole_result_fields { !source "record-result-field-mark.asm" }
} else {
    !ifdef record_whole_result_fields { !source "record-result-write-classifier.asm" }
}
