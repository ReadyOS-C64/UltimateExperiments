; The linker and disk walker share the same validation of canonical metadata.
!zone relocation_format
load_relocations:
    jsr relocation_layout
    bcs .bad
    sty relocation_offset
copy_relocations:
    ldx #0
.copy_in:
    cpx relocation_end
    beq .done_in
    lda meta,y
    sta reloc_work,x
    iny
    inx
    bne .copy_in
.done_in:
    clc
.bad:
    rts

.bad_layout:
    sec
    rts

; Return the metadata offset in Y. Check the actual byte range before
; copying. A carry with zero result means the table ends at the boundary.
relocation_layout:
    lda magic+2
    cmp #object_many_imports
    bcs .many_limit
    cmp #object_more_imports
    bcc .old_import_limit
    lda m_imports
    cmp #inline_imports+1
    bcc .reloc_count
    bcs .bad_layout
.many_limit:
    lda m_imports
    cmp #max_imports+1
    bcc .reloc_count
    bcs .bad_layout
.old_import_limit:
    lda m_imports
    cmp #legacy_imports+1
    bcs .bad_layout
.reloc_count:
    lda m_relocs
    cmp #max_packed_relocs+1
    bcs .bad_layout
    asl
    sta relocation_end
    lda magic+2
    cmp #object_packed
    bcs .packed
    ldy #<relocs
    lda m_relocs
    cmp #max_relocs+1
    rts
.packed:
    cmp #object_unit_names
    bcc .inline_names
    jsr compact_import_layout
    bcs .bad_layout
    tya
    jmp .check_end
.inline_names:
    lda m_imports
    asl
    asl
    asl
    asl
    clc
    adc m_imports
    adc #<imports
.check_end:
    tay
    ldx magic+2
    cpx #object_initial_values
    bcs .initial_values
    clc
    adc relocation_end
    bcc .fits
    bne .bad_layout
.fits:
    clc
    rts
.initial_values:
    cpx #object_sparse_initial
    bcs .sparse_initial
    tya
    clc
    adc relocation_end
    bcs .bad_layout
    cmp #<initial_near+1
    bcs .bad_layout
    ; CMP has already cleared carry.
    rts
.sparse_initial:
    jsr sparse_initial_start
    bcs .bad_sparse
    sta initial_start
    tya
    clc
    adc relocation_end
    bcs .bad_sparse
    cmp initial_start
    bcc .initial_records
    bne .bad_sparse
.initial_records:
    tya
    pha
    ldy initial_start
    ldx initial_count
    beq .valid_records
    ldx #0
.validate_record:
    lda meta,y
    cmp #2*state_width
    bcs .bad_record
    lsr
    bcs .bad_record
    cmp initial_slot_floor
    bcc .bad_record
    adc #0                      ; carry is set by the successful comparison
    sta initial_slot_floor
    iny
    iny
    iny
    inx
    cpx initial_count
    bne .validate_record
.valid_records:
    pla
    tay
    clc
    rts
.bad_record:
    pla
.bad_sparse:
    sec
    rts

initial_start: !byte 0
initial_slot_floor: !byte 0
relocation_offset: !byte 0
