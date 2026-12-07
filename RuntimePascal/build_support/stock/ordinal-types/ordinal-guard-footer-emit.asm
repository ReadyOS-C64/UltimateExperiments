; Installed around native Pascal Emit. The normal initializer writer
; and finalizer still own array data, parity, and object limits.
!zone append_ordinal_footer_and_initializers
append_ordinal_footer_and_initializers:
    lda emit_control_abi
!ifdef ordinal_append_scoped {
    bpl .private
    jsr ordinal_append_scoped
    bcc .initializers
    jmp abort_emit
.private:
}
    cmp #object_ordinal_guard
    bne .initializers
    sta magic+2                  ; the mixed Record path can choose V121
!ifdef ordinal_footer_record_route {
    ; ReadyOS also reaches the initializer directly after scalar metadata.
    ; Only the higher-page schema route adds a Record annex.
    ldx schema_initializer_tail+2
    cpx #((>append_array_initial)+1)
    lda #0
    rol
} else {
    lda #1                       ; Record annex precedes this footer
}
    jsr put
    lda #0                       ; no public ordinal signature lanes
    jsr put
    jsr put
.initializers:
    lda array_image_length       ; replay the temporary JMP's original instruction
    jmp append_array_initial+3
end_ordinal_footer_emit:
