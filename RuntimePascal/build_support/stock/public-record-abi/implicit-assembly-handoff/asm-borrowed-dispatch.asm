!zone field_worker
field_worker:
!pseudopc asm_field_worker_ram {
!ifdef asm_value_worker_ram {
    jmp asm_stored_field_dereference
} else {
    jmp .dereference
}
    jmp .project
    jmp .select_path
    jmp .address_borrowed
!ifdef asm_value_worker_ram {
    jmp .project_slot
}

.dereference:
abi_dereference_borrowed_or_scalar:
    cmp #abi_nominal_record
    bcc .scalar_pointer
    jsr .address_borrowed
    jsr abi_component_var_kind
    sta abi_source_reference
    rts
.address_borrowed:
    ; Both entries have checked the lower end of the nominal tag range.
    cmp #abi_nominal_owned
    bcs .bad
!ifdef asm_value_worker_ram {
    pha
    jsr asm_step                 ; caret
    pla
    jsr abi_select_nominal_field
} else {
    ; The nominal marker shifts out of the byte with the two ASLs.
    !if (abi_nominal_record*4)&255 { !error "nominal marker overlaps the shape index" }
    asl
    asl
    tax
    lda declaration_shapes,x
    sta array_lower
    lda declaration_shapes+1,x
    sta array_lower+1
    jsr asm_step                ; caret
    jsr .select_path
}
    tay
    lda abi_reference_slot
    ora #abi_projected_field
    sta abi_reference_slot
    tya
    sta abi_source_reference
    rts

.descend:
    pla
    tay
    lda declaration_shapes-1,y
    sta array_lower
    lda declaration_shapes,y
    sta array_lower+1
    bne .dot
.bad:
    jmp abi_call_error
.scalar_pointer:
    tax
    and #$ff-signature_pointer_word
    cmp #signature_pointer
    bne .bad
    jsr asm_step
    txa
    ora #abi_checked_pointer
    sta abi_source_reference
    txa
    jmp abi_component_var_kind

; A terminal scalar selects its pointer width. A terminal child
; selects the declaration ID, also retained in prepared call queues.
.select_path:
    lda #0
    sta asm_projected_offset
.field:
    jsr asm_space
    cmp #'.'
!ifdef asm_value_worker_ram {
    bne .whole
} else {
    bne .bad
}
.dot:
    jsr asm_step
    jsr abi_read_name
    jsr abi_call_match_name
    ldx array_lower
    jsr find_record_field
    bcs .bad
    lda record_names,x
    and #$7f
    clc
    adc asm_projected_offset
    bmi .bad
    sta asm_projected_offset
    lda record_names+1,x
    bne .child
    lda record_names,x
    asl
    lda #signature_pointer
    bcc .selected
    ora #signature_pointer_word
.selected:
    rts
!ifdef asm_value_worker_ram {
.whole:
    lda asm_value_row_kind
    beq .bad
    rts
}
.child:
    pha
    jsr asm_space
    cmp #'.'
    beq .descend
    pla
    lsr
    lsr
    ora #abi_nominal_record
    rts

.project:
    and #abi_projected_field-1
.project_slot:
    jsr abi_load_word
abi_emit_captured_projection:
    lda asm_projected_offset
    sta .same_offset
    sta .next_offset
    ldy scratch_offset
    ldx #0
-   lda .template,x
    jsr put
    inx
    cpx #.end-.template
    bne -
    sty scratch_offset
    rts

    !source "src/borrowed-projection-template.asm"
!ifdef asm_value_worker_ram {
!zone abi_private_projection
abi_private_projection_start:
    ; Keep nil at zero and advance X on a page carry.
    cpx #0
    beq .nil
    clc
    !byte $69                    ; ADC #field offset
abi_private_projection_offset:
    !byte 0
    bcc .done
    inx
    bne .done
.nil:
    lda #0
.done:
abi_private_projection_end:
}
    !if * > asm_field_worker_ram+$100 { !error "field worker exceeds its Parse helper page" }
}
field_worker_end:
