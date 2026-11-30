; X is the callee body or alias. Y is the row offset returned by
; read_string_signature. Its bottom two bits select the logical lane.
!zone select_fixed_array_actual
select_fixed_array_actual:
    tya
    jsr fixed_array_actual_lane
    ldy #1
    jsr fixed_array_expected_byte
    beq .open_array
    jsr parse_fixed_array_actual
    jmp mark_managed_actual
.open_array:
    jsr unpooled_array_actual
    clc
    rts

; Convert the callee and lane to the exact shape agreed at declaration.
fixed_array_actual_lane:
    and #3
    asl
    asl
    sta .lane+1
    jsr fixed_array_signature_row
.lane:
    ora #0
set_fixed_array_expected:
    sta .expected+1
    sty .expected+2
    rts

fixed_array_expected_byte:
.expected:
fixed_array_expected_address = *+1
    lda fixed_array_body_rows,y
    rts

; A wrapper consumes the same two arguments as an ordinary capture.
; It snapshots only after both words have been emitted and leaves the
; parent argument boundary at the end of the reference's children.
!zone parse_fixed_array_actual
parse_fixed_array_actual:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr parse_fixed_array_descriptor
    lda #term_fixed_array_actual
    jmp seal_fixed_array_span

; Append the ordinary two-word descriptor for a whole array name.
; The selected exact shape supplies the width for both ABI builders.
parse_fixed_array_descriptor:
    jsr select_fixed_array_argument_width
    jsr name
    jsr peek
!ifdef native_fixed_array_results {
    cmp #'('
    bne +
    jmp parse_named_fixed_array_call
+
}
    cmp #'.'
    bne +
    jmp .qualified
+
    jsr lookup_parameter
    bcc .forwarded
    jsr lookup_routine_local
    bcc .frame
    jsr lookup_unit_variable
    bcc .owned
!ifdef native_fixed_array_results {
    jmp parse_named_fixed_array_call
} else {
    jmp .bad
}
.owned:
    jsr read_owned_fixed_array_kind
    jsr .match_normalized
    jmp append_owned_array_actual
.frame:
    jsr read_frame_fixed_array_kind
    jsr .match_normalized
    lda array_argument_expected
    ora #packed_frame_array_tag
    ldy #frame_array_bound
    jmp append_packed_shape
.forwarded:
    ; An open-array formal has no lower bound or length in its type.
    ; Only a matching fixed-array formal can supply a forwarded actual.
    txa
    pha
    ldx active_body
    jsr fixed_array_signature_row
    sta .source+1
    sty .source+2
    lda parameter_index
    asl
    asl
    tax
    jsr .match
    pla
    tax
    jmp append_forwarded_array_actual
.qualified:
    jsr qualified_tail
!ifdef native_fixed_array_results {
    jsr qualified_signature
    bcs +
    jmp parse_fixed_array_call
+
}
    jsr prepare_public_array
    pha
    lda public_array_marker
    lsr
    lsr
    tax
    dex
    jsr typed_shape_registry_read
    sta .shape+2
    stx .shape+3
    lda public_array_actual_span
    sta .shape
    pla
    cmp #type_word
    lda #$50
    bcc +
    lda #$60
+   ora public_array_actual_span+1
    sta .shape+1
    jsr .match_scratch
    jsr public_array_getter_term
    jsr single_term_argument
    jmp public_array_span_argument

.match_normalized:
    jsr capture_fixed_array_descriptor_shape
    bcs .bad
    txa
    pha
    jsr .match_scratch
    pla
    tax
    rts

capture_fixed_array_descriptor_shape:
    tay
    txa
    pha
    lda ptr
    pha
    lda ptr+1
    pha
    lda #<.shape
    sta ptr
    lda #>.shape
    sta ptr+1
    tya
    jsr capture_fixed_array_shape
    pla
    sta ptr+1
    pla
    sta ptr
    pla
    tax
    rts
.match_scratch:
    lda #<.shape
    sta .source+1
    lda #>.shape
    sta .source+2
    ldx #0
.match:
    ldy #0
-   jsr fixed_array_expected_byte
.source:
    cmp .shape,x
    bne .bad
    inx
    iny
    cpy #4
    bne -
    rts
.bad:
    jmp syntax_at_name
fixed_array_descriptor_shape = *
.shape: !fill 4,0

read_owned_fixed_array_kind:
    lda array_span_by_var,x
    sta array_span
    lda array_span_hi,x
    sta array_span+1
    lda array_origin_lo,x
    sta array_lower
    lda array_origin_hi,x
    sta array_lower+1
    lda var_kinds,x
    rts

read_frame_fixed_array_kind:
    pha
    lda routine_local_packed_count,x
    sec
    sbc #1
    sta array_span
    lda #0
    sta array_span+1
    lda routine_local_record_first,x
    sta array_lower
    lda routine_local_record_end,x
    sta array_lower+1
    pla
    rts

select_fixed_array_argument_width:
    ldy #1
    jsr fixed_array_expected_byte
    cmp #$60
    lda #signature_array
    bcc +
    ora #signature_array_word
+   sta array_argument_expected
    rts

; Seal either a managed actual or a result copy with the same extent.
seal_fixed_array_span:
    pha
    ldy #0
    jsr fixed_array_expected_byte
    sta value
    iny
    jsr fixed_array_expected_byte
    cmp #$60                   ; encode width in bit six, span high in bit zero
    and #1
    bcc +
    ora #$40
+   sta value+1
    ldy current_term
    lda term_count
    sta argument_end,y
    pla
    ldx #0
    jmp save_term
