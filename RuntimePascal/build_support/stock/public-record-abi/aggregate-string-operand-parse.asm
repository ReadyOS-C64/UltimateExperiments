* = select_record_string_operand

; The caller has read the owner name and kept its suffix token in A.
; A miss restores both, including when a row or dotted path was scanned.
!zone select_record_string_operand
    cmp #'.'
    beq .inspect
    cmp #'['
    beq .inspect
    cmp #'^'
    bne .miss
.inspect:
    lda name_source
    pha
    lda name_source+1
    pha
    lda #1
    sta copy_side
    jsr record_read_assignment_copy_path
    bcs .rewind
    lda copy_kind+1
    bmi .rewind
    lda copy_field_kind+1
    cmp #record_schema_field_string
    bne .rewind
    pla
    pla
    clc
    rts
.rewind:
    pla
    eor #>source
    sta source_read+2
    pla
    sta cursor
    jsr name
    jsr peek
.miss:
    sec
    rts

    !if * > bounded_assignment_ram { !error "Record string selector crosses the bounded compiler" }
