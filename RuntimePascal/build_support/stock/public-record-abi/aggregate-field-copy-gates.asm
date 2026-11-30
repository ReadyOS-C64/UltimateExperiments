; X carries the banked statement's handled/miss result across the veneer.
!zone try_record_copy_statement
try_record_copy_statement:
    lda #bounded_parse_record_field_copy
    jsr bounded_actual_veneer
    cpx #1
    rts

read_copy_path:
    lda #0
record_copy_path_mode:
    sta copy_accept_whole_field
    jmp read_record_copy_path

!zone select_record_copy_shape
select_record_copy_shape:
    lda copy_path_kind
    bne .root
    lda copy_path_owner
    bmi .root
    ora #record_formal_owner_tag
    sta array_reference_id
.root:
    jsr select_record_path
    ldy record_selected_aggregate
    bne .field
    cmp #var_record|type_byte
    bne .miss
    jmp record_copy_nominal_shape
.field:
    ldy copy_accept_whole_field
    beq .not_record
    jsr peek
    cmp #'['
    bne record_field_stage_call
.not_record:
    lda #1
.miss:
    sec
    rts
record_field_stage_call:
    jmp record_field_copy_stage

copy_accept_whole_field: !byte 0

!if hosted = 0 {
run_with_record_publisher_parked:
    lda #$92
    jsr transfer_banked_record_publisher
    jmp parse_private_record_values

transfer_banked_record_publisher:
    php
    sei
    tay
    lda $01
    pha
    lda #$35
    sta $01
    tya
    jsr transfer_record_publisher_bank
    pla
    sta $01
    plp
    rts
}
