; The source frame is either the candidate object or a saved parent.
; Preserve verified metadata and live code. A compact final page needs
; only its prefix, and an implicit extension has no bytes to stage.
!zone copy_library_object
copy_library_object:
    sta .version+2
    tax
    clc
    adc #1
    sta .read_prefix+2
    iny
    sty .write_prefix+2
    dey
    tya
    jsr copy_indexed_page
.version:
    lda magic+2
    cmp #object_extended
    bcc .final_page
    and #1
    bne .final_page
    jsr .full_page
    inc .read_prefix+2
    inc .write_prefix+2
.final_page:
    ldx disk_compact_size
    beq .full_page
    cpx #implicit_extension
    beq .done
    ldy #0
.copy_prefix:
.read_prefix:
    lda object,y
.write_prefix:
    sta load_stage,y
    iny
    dex
    bne .copy_prefix
.done:
    rts
.full_page:
    ldx .read_prefix+2
    lda .write_prefix+2
    jmp copy_indexed_page
