; A wide Array call supplies the two extents, followed by the destination
; and source addresses. Resolve both spans before updating either one.
!zone copy_aggregate_record_field
copy_aggregate_record_field:
    lda wide_array_mode
    cmp #record_row_projection_mode
    bne .range
    lda last_error
    bne .range
    stx .kind+1
    lda wide_array_base
    ldy wide_array_bound
    sta .destination_bound+1
    sty .source_bound+1
    cpx #record_field_string_copy
    beq .string_bounds
    cmp #record_schema_max_width
    bcs .range
    cmp wide_array_bound
    bne .range
    beq .addresses
.string_bounds:
    cmp #0                       ; A is the destination capacity
    beq .range
    cpy #0
    beq .range
    ; An ordinary string may have up to 255 bytes. Require one Record-sized
    ; endpoint so a successful copy always fits the snapshot buffer.
    cmp #record_schema_max_width
    bcc .addresses
    cpy #record_schema_max_width
    bcc .addresses
.range:
    jmp wide_array_range_error
.addresses:
    ldy #10
    jsr read_word_arg
.destination_bound:
    ldy #0
    jsr resolve_record_field_address
    bcs .range
    sta aux
    stx aux+1
    lda record_copy_frame_mode
    sta .target_mode+1
    ldy #8
    jsr read_word_arg
.source_bound:
    ldy #0
    jsr resolve_record_field_address
    bcs .range
    sta ptr
    stx ptr+1
    ldy #0
.kind:
    lda #0
    cmp #record_field_string_copy
    bne .bytes
    lda (ptr),y
    cmp .source_bound+1
    beq +
    bcs .range
+   cmp .destination_bound+1
    beq .copy
    bcs .range
    bcc .copy
.bytes:
    lda .source_bound+1
.copy:
    sta .count+1
    tax
.snapshot:
    lda (ptr),y
    sta .buffer,x
    jsr advance_record_field_byte
    dex
    bpl .snapshot
    lda aux
    sta ptr
    lda aux+1
    sta ptr+1
.target_mode:
    lda #0
    sta record_copy_frame_mode
.count:
    ldx #0
.store:
    lda .buffer,x
    sta (ptr),y
    jsr advance_record_field_byte
    dex
    bpl .store
    rts
.buffer: !fill record_schema_max_width,0
record_field_copy_kind = .kind+1

; A/X are an owned/captured arena base or a descending frame address.
; Y is the last byte, including the length header for a string.
!zone resolve_record_field_address
resolve_record_field_address:
    sty .extent+1
    ldy #0
    sty record_copy_frame_mode
    cpx #frame_reference_tag
    beq .frame
    cpx #record_field_packed_frame
    beq .packed
    cpx #record_field_packed_word_frame
    beq .packed_word
!ifdef string_pool_resolve {
    cpx #>string_concat_buffer
    bcc .arena
    cpx #>string_character_buffer
    bcs .arena
    ldy record_field_copy_kind
    cpy #record_field_string_copy
    bne .bad
    ; The copy uses a raw workspace address. Translate the physical page
    ; to the string resolver's tagged page, then check the live span.
    pha
    txa
    eor #(array_reference xor (>string_concat_buffer))
    tax
    pla
    ldy .extent+1
    jmp string_pool_resolve
.arena:
}
    cpx #2
    bcc +
    iny
+   sty string_pair_bound_marker
    ldy .extent+1
    jmp resolve_string_address
.packed_word:
    ldy .extent+1
    pha
    tya
    lsr
    pla
    bcc .bad
    sbc #1                       ; the high byte precedes the first low byte
    bcc .bad
    stx record_copy_frame_mode
    jsr validate_frame_string_address
    bcs .bad
    adc #1
    rts
.packed:
    stx record_copy_frame_mode
    ldy .extent+1
    jmp validate_frame_string_address
.frame:
    cmp run_stack
    bcc +
    bne .bad
+   tay
    sec
.extent:
    sbc #0
    bcc .bad
    sbc word_arg_sp
    bcc .bad
    cmp #17
    bcs .valid
    cmp #16
    bne .bad
    lsr .extent+1               ; only a packed word's high byte fits here
    bcc .bad
.valid:
    tya
    ldx #1
    clc
    rts
.bad:
    sec
    rts

; Packed local words alternate low at N, high at N-1, low at N+2.
!zone advance_record_field_byte
advance_record_field_byte:
    lda ptr+1
    cmp #1
    bne .arena
.frame_mode:
    lda #0
    beq .descending
    and #2
    bne .arena
    txa
    lsr
    bcc .next_word
.descending:
    dec ptr
    rts
.next_word:
    lda ptr
    clc
    adc #3
    sta ptr
    rts
.arena:
    inc ptr
    bne .done
    and #7
    ora #>array_upper_ram
    sta ptr+1
.done:
    rts
record_copy_frame_mode = .frame_mode+1
end_copy_aggregate_record_field:
