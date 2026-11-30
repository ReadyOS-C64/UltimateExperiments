* = record_field_copy_ram
!zone parse_record_copy_statement
    jmp .start
    !if * <> record_field_copy_stage { !error "Whole-field parser entry moved" }
    jmp stage_record_field_copy
    !if * <> copy_field_kind { !error "Whole-field endpoint slots moved" }
    !word 0
    !if * <> capture_record_copy_origin { !error "Whole-field origin entry moved" }
    lda array_lower
    sta copy_widths,x
    lda array_lower+1
    sta copy_type,x
    rts
    !if * <> mark_record_run_use { !error "Record demand entry moved" }
    pha
    ldy active_body
    lda slot_bits,y
    ora record_run_requested
    sta record_run_requested
    pla
    rts
    !if * <> record_read_assignment_copy_path { !error "Record copy path entry moved" }
    jmp read_assignment_copy_path
    !if * <> record_append_field_copy_endpoint { !error "Record copy endpoint entry moved" }
    jmp append_record_field_copy_endpoint
.start:
    jsr peek
    cmp #':'
    beq .inspect
    cmp #'.'
    beq .inspect
    cmp #'['
    beq .inspect
    cmp #'^'
    bne .ordinary
.inspect:
    lda name_source
    pha
    lda name_source+1
    pha
    lda #0
    sta copy_side
    jsr read_assignment_copy_path
    bcc .destination
.rewind:
    pla
    eor #>source
    sta source_read+2
    pla
    sta cursor
    jsr name
    jsr peek
.ordinary:
    ldx #1
    rts
.destination:
    jsr expect_assignment
    lda copy_kind
    bmi .scan_source
    lda copy_field_kind
    cmp #record_schema_field_string
    bne .source
    lda cursor
    sta .rhs+1
    lda source_read+2
    sta .rhs_page+1
.scan_source:
    jsr peek
    ora #$20
    jsr is_letter
    bcc .missing_source
.source:
    jsr name
    inc copy_side
    jsr read_assignment_copy_path
    bcc .found
.missing_source:
    lda copy_kind
    bmi .rewind
    ldy copy_field_kind
    cpy #record_schema_field_string
    beq .expression
    pla
    pla
    tya
    bne .invalid
    jmp .result
.found:
    lda copy_kind
    bmi .ordinary_destination
    lda copy_field_kind
    cmp #record_schema_field_string
    bne .commit
    cmp copy_field_kind+1
    bne .expression
    jsr peek
    cmp #'+'
    beq .expression
    bne .commit
.ordinary_destination:
    lda copy_kind+1
    bmi .ordinary_miss
    lda copy_field_kind+1
    beq .ordinary_miss
    jsr peek
    cmp #'+'
    bne .commit
.ordinary_miss:
    jmp .rewind
.commit:
    pla
    pla
    lda copy_field_kind
    ora copy_field_kind+1
    bne .field
    lda copy_type
    cmp copy_type+1
    bne .result
    jsr emit_record_assignment
    jmp .done
.field:
    jsr finish_record_field_assignment
    bcc .done
.invalid:
    jmp invalid_field_assignment
.result:
    jsr parse_record_call_assignment
.done:
    lda #stmt_call
    ldx #0
    rts
.expression:
.rhs:
    ldy #0
.rhs_page:
    ldx #0
    pla
    pla
    jmp parse_record_string_assignment
