; Build a complete extension stream in logical argument and result order.
; Before annex encoding its offset table can hold the 16 extension bytes.
!if <bounded_signature_rows <> 0 { !error "Managed capacities need a page-aligned row table" }
!zone read_bounded_wire_header
read_bounded_wire_header:
    sty .owner+1
    jsr read_record_signature_header
    lda signature_group_descriptor
    sta signature_group_arguments
    lda signature_group_descriptor+1
    sta signature_group_arguments+1
    lda #<signature_group_roots
    sta .root+1
.owner:
    ldx #0
    jsr fixed_array_signature_row
    sta .shape+1
    sty .shape+2
    txa
    asl
    asl
    sta .capacity+1
    ldy #0
    sty signature_wire_count
.lane:
    tya
    asl
    asl
    tax
    inx
    jsr .read_shape
    bne .array
.capacity:
    lda bounded_signature_rows
    beq .nominal
    pha
    jsr .mark_managed
    lda signature_emit_has_capacity
    bne .string
    lda #object_string_value
    sta signature_emit_has_capacity
.string:
    pla
    jmp .word
.nominal:
    lda signature_group_arguments
    and #record_argument_kind_mask
    cmp #record_pointer_nibble
    bne .shift
.root:
    lda signature_group_roots
    inc .root+1
.word:
    ldx signature_wire_count
    sta signature_wire_bytes,x
    lda #0
    sta signature_wire_bytes+1,x
    inc signature_wire_count
    inc signature_wire_count
    bne .shift
.array:
    jsr .mark_managed
    lda #object_fixed_array_value
    sta signature_emit_has_capacity
    tya
    pha
    ldy signature_wire_count
    dex
.copy:
    jsr .read_shape
    sta signature_wire_bytes,y
    iny
    inx
    txa
    and #3
    bne .copy
    sty signature_wire_count
    pla
    tay
.shift:
    lda #8
-   lsr signature_group_arguments+1
    ror signature_group_arguments
    lsr
    bne -
    inc .capacity+1
    iny
    cpy #max_args+1
    bcc .lane
    rts
.mark_managed:
    lda signature_group_descriptor
    ora .low_masks,y
    sta signature_group_descriptor
    lda signature_group_descriptor+1
    ora .high_masks,y
    sta signature_group_descriptor+1
    rts
.read_shape:
.shape:
    lda fixed_array_body_rows,x
    rts
.low_masks:  !byte $0f,$f0,0,0
.high_masks: !byte 0,0,$0f,$f0
