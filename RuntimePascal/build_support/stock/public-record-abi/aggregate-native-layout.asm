; These helpers run with KERNAL banked out. They only read compiler
; state and update layout rows. Errors are returned to the low parser.
!zone prepare_record_group
prepare_record_group:
    ldy #0
    sty aggregate_group_child
    sty aggregate_group_mask
    cmp #var_record|type_byte
    beq .record
    cmp #type_word+1
    bcs .aggregate
    cmp #type_word
    bne .width
    ldy #$80
    sty aggregate_group_mask
.width:
    sta record_group_width
    clc
    rts
.record:
    lda lookup_index
    asl
    asl
    tay
    iny
    sty aggregate_group_child
    lda declaration_shapes+1,y
    clc
    adc #1
    bne .width
.aggregate:
    ldx #record_schema_field_string
    cmp #var_array|var_string|type_byte
    beq .shape
    inx
    cmp #var_array|type_byte
    beq .shape
    inx
    cmp #var_array|type_word
    bne .syntax
.shape:
    lda array_span+1
    bne layout_limit
    stx rs_aggregate_kind
    lda array_span
    sta rs_aggregate_span
    lda #0
    sec
    sbc array_lower
    sta rs_aggregate_lower
    lda #0
    sbc array_lower+1
    sta rs_aggregate_lower+1
    txa
    jsr record_schema_aggregate_width
    bcs layout_limit
    ldy #record_schema_parse_aggregate
    sty aggregate_group_child
    bne .width
.syntax:
    lda #err_syntax
    sec
    rts
layout_limit:
    lda #err_limit
    sec
    rts

!zone commit_record_group
commit_record_group:
    ldx record_group_start
.next:
    lda aggregate_group_child
    cmp #record_schema_parse_aggregate
    bcc +
    jsr .aggregate
+   sta record_names+record_field_child,x
    lda array_span
    ora aggregate_group_mask
    sta record_names+record_field_offset,x
    lda array_span
    clc
    adc record_group_width
    cmp #record_pointer_projection+1
    bcs layout_limit
    sta array_span
    txa
    clc
    adc #record_field_size
    tax
    cpx record_field_count
    bne .next
    clc
    rts
.aggregate:
    txa
    pha
    jsr record_schema_aggregate_slot
    txa
    ora #record_schema_parse_aggregate
    sta .marker+1
    ldy #0
-   lda rs_aggregate_kind,y
    sta record_schema_parse_aggregate_shapes,x
    inx
    iny
    cpy #4
    bne -
    pla
    tax
.marker:
    lda #0
    rts

!zone record_tail_extent
record_tail_extent:
    lda record_names-1,x
    beq .scalar
    cmp #record_schema_parse_aggregate
    bcs .aggregate
    tay
    lda declaration_shapes+1,y
    bpl .add
.aggregate:
    txa
    pha
    lda record_names-1,x
    jsr aggregate_record_field_width
    sec
    sbc #1
    tay
    pla
    tax
    tya
.add:
    clc
    adc record_names-2,x
    rts
.scalar:
    lda record_names-2,x
    cmp #$80
    and #$7f
    adc #0
    rts

!zone aggregate_record_field_width
aggregate_record_field_width:
    jsr load_record_aggregate_shape
    jmp record_schema_aggregate_width

load_record_aggregate_shape:
    and #$3f
    tax
    ldy #0
-   lda record_schema_parse_aggregate_shapes,x
    sta rs_aggregate_kind,y
    inx
    iny
    cpy #4
    bne -
    lda rs_aggregate_kind
    rts

!zone describe_mixed_record_frame
describe_mixed_record_frame:
    tsx
    stx .stack+1
    lda #max_routine_locals
    sta aux+1
    ldx #0
    stx aux
    ldx array_lower+1
    lda array_lower
    jsr .rows
    lda #max_routine_locals
    sec
    sbc aux+1
    ldx aux
    clc
    rts
.rows:
    sta .first+1
.next:
    txa
    sec
    sbc #record_field_size
    tax
    ldy record_names+record_field_child,x
    bne .child
    dec aux+1
    bmi .limit
    lda record_names+record_field_offset,x
    asl
    rol aux
.first:
    cpx #0
    bne .next
    rts
.child:
    cpy #record_schema_parse_aggregate
    bcs .aggregate
    txa
    pha
    lda .first+1
    pha
    ldx declaration_shapes,y
    lda declaration_shapes-1,y
    jsr .rows
    pla
    sta .first+1
    pla
    tax
    jmp .first
.aggregate:
    txa
    pha
    tya
    jsr aggregate_record_field_width
    lsr
    tax
    bcc .pairs
    dec aux+1
    bmi .limit
    clc
    rol aux
.pairs:
    cpx #0
    beq .resume
    dec aux+1
    bmi .limit
    sec
    rol aux
    dex
    bne .pairs
.resume:
    pla
    tax
    jmp .first
.limit:
.stack:
    ldx #0
    txs
    jmp layout_limit

aggregate_group_child: !byte 0
aggregate_group_mask:  !byte 0
rs_aggregate_kind:     !byte 0
rs_aggregate_span:     !byte 0
rs_aggregate_lower:    !word 0
