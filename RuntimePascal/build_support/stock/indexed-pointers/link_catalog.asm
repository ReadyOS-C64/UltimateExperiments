; This state belongs to the active Link validator.
pointer_catalog_work = link_catalog_scratch

; A/X is the checked executable extent including the terminator.
; Preserve the extent for ordinary validation.
!zone check_link_catalog
check_link_catalog:
    ldy #0
    sty link_catalog_begin
    bit m_entry_pages
    bpl .unmarked
    pha
    lda magic+2
    cmp #object_image_relocation
    pla
    bcs .marked
.unmarked:
    clc
    rts
.marked:
    pha
    stx link_catalog_extent_high
    lda object_code_page
    sta pointer_catalog_source+1
    sty pointer_catalog_source
    pla
    pha
    jsr check_pointer_catalog_prefix
    bcs .invalid
    sta link_catalog_begin
.invalid:
    ldx link_catalog_extent_high
    pla
    rts

; The regular relocation walker starts after the validated entry JMP.
; Marked objects require that fixup even if no routine has another one.
!zone select_link_catalog_relocations
select_link_catalog_relocations:
    ldx #0
    lda link_catalog_begin
    beq .done
    sta next_operand
    lda relocation_end
    beq .bad
    lda reloc_work
    cmp #1
    bne .bad
    lda reloc_work+1
    cmp #rel_image_word
    bne .bad
    ldx #2
.done:
    clc
    rts
.bad:
    sec
    rts

; X stays the relocation ordinal. A is available to the caller.
; Permit a JMP or call to zero, and reject other addresses in the prefix.
!zone check_link_catalog_target
check_link_catalog_target:
    lda canonical_high
    bne .valid
    lda canonical_low
    beq .valid
    cmp link_catalog_begin
    bcs .valid
    lda #1                       ; rejection cannot look like the final RTS
    sec
    rts
.valid:
    clc
    rts

link_catalog_begin: !byte 0
link_catalog_extent_high: !byte 0
link_catalog_scratch: !fill pointer_catalog_work_bytes,0
