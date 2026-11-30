; Emit with the compiler's ordinary put entry. A selects the operation,
; X supplies the declared capacity where needed, and Y is the code cursor.
emit_string_checkpoint = 0
emit_string_reservation = 1
emit_string_snapshot = 2
emit_string_reference = 3
emit_string_result_arguments = 4
emit_string_release = 5
emit_string_release_word = 6
emit_string_copy_destination = 7
emit_string_skip_faulted_call = 8
!ifdef native_record_string_expressions {
    emit_string_record_source_arguments = $80
    emit_string_record_actual_address = $81
}
emit_string_header_reference = $0b

!zone emit_string_value_operation
emit_string_value_operation:
!ifdef native_record_string_expressions {
    cmp #emit_string_record_source_arguments
    bcc +
    eor #emit_string_record_source_arguments
    jmp record_string_expression_emit
+
}
    stx .reservation_capacity+1
    stx .snapshot_capacity+1
    stx .reference_capacity+1
    stx .destination_bound+1
    pha
    ldx #0
    cmp #emit_string_header_reference
    bne +
    ldx #$40                   ; select a read of the pool header at zero
+   txa
    eor #(array_reference xor (>string_concat_buffer))
    sta .shape_mask+1
    txa
    ora #array_reference|array_element_address
    sta .shape_alias+1
    txa
    ora #string_pool_page_four_shape
    sta .shape_four+1
    pla
    cmp #emit_string_header_reference
    bne +
    lda #emit_string_reference
+   asl
    tax
    lda .operations+1,x
    sta .end+1
    lda .operations,x
    tax
.next:
    lda .code,x
    jsr put
    inx
.end:
    cpx #0
    bne .next
    rts

.operations:
    !byte .checkpoint-.code,.reservation-.code
    !byte .reservation-.code,.snapshot-.code
    !byte .snapshot-.code,.result_reference-.code
    !byte .reference-.code,.release-.code
    !byte .result_reference-.code,.release-.code
    !byte .release-.code,.release_word-.code
    !byte .release_word-.code,.copy_destination-.code
    !byte .copy_destination-.code,.skip_faulted_call-.code
    !byte .skip_faulted_call-.code,.end_code-.code

.code:
.checkpoint:
    lda string_value_floor
    pha
    lda string_value_floor_high
    pha
.reservation:
.reservation_capacity:
    lda #0
    jsr string_value_reserve_entry
.snapshot:
    ; X is the source bound and Y is the following physical page.
.snapshot_capacity:
    lda #0
    jsr string_value_snapshot_entry
.result_reference:
    ; Keep the returned address as a second checkpoint. The hidden result
    ; words and the explicit arguments remain adjacent above it.
    tay
    pha
    txa
    pha
    tya
.reference:
    pha                         ; offset and shape, then capacity and marker
    txa
.shape_mask:
    eor #(array_reference xor (>string_concat_buffer))
.shape_alias:
    cmp #array_reference|array_element_address
    bne .shape
.shape_four:
    lda #string_pool_page_four_shape
.shape:
    pha
.reference_capacity:
    lda #0
    pha
    lda #frame_string_bound
    pha
.release:
    pla
    tax
    pla
    jsr string_value_release_entry
.release_word:
    sta ptr
    stx ptr+1
    pla
    tax
    pla
    jsr string_value_release_entry
    lda ptr
    ldx ptr+1
.copy_destination:
    ; Before emitting the two source words for Array.WriteXB, duplicate
    ; the pooled actual and select copy mode on the temporary descriptor.
    tsx
    lda $0104,x
    pha
    lda $0103,x
    ora #array_string_reference_copy
    pha
    lda $0102,x
    pha
.destination_bound:
    lda #frame_string_bound
    pha
.skip_faulted_call:
    ; Keep the same argument stack on both paths. The next three bytes
    ; are the relocated JSR, followed by the common cleanup.
    ldy last_error
    bne .end_code+3
.end_code:
!if .end_code-.code > 255 { !error "bounded string emit fragments exceed their byte offsets" }
