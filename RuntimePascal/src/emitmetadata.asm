; The caller selects the control version in A (zero for the default)
; and provides a candidate ending at scratch_offset in code_page. Its
; export records and unpacked imports, fixups, and initializers are live.
; Source-level forward-reference fixups are still the caller's job.
!zone finalize_candidate
finalize_candidate:
    jsr store_relocations
    ldy scratch_offset
    lda code_page
    sta scratch_page
    clc
    adc #>object
    sta put_byte+2
    lda #0
    jsr put
    jsr put
    lda magic+2
    cmp #object_array_initial
    bcc +
    jsr append_array_initial
+
    sty m_size
    lda code_page
    beq .pad
    inc magic+2                 ; adjacent version represents two code pages
.pad:
    ; A cursor at zero has just wrapped onto the empty extension page.
    ; It still belongs to the canonical object.
    ldx put_byte+2
    stx .clear_tail+2
    lda #0
.clear_tail:
    sta object,y
    iny
    bne .clear_tail
    rts

; Emitter and linker share an unpacked work area. Versions 13 and later
; store relocations after the last import. Versions 15 and later allow
; more imports. Older objects keep their original bounds.
!zone relocation_format
store_relocations:
    cmp #0
    bne .use_compact
    lda has_initializer
    beq +
    lda #object_initial_values
    bne .use_compact
+
    lda emit_arithmetic_version
    bne .use_compact
    lda m_imports
    cmp #inline_imports+1
    bcs .many_imports
    cmp #legacy_imports+1
    bcc .legacy_imports
    lda #object_more_imports
    bne .version
.legacy_imports:
    lda m_relocs
    cmp #max_relocs+1
    bcc .inline
    lda #object_packed
.version:
    sta magic+2
.inline:
    jsr relocation_layout
    bcs .compact
    sty relocation_offset
    ldy #0
    ldx m_imports
    beq .inline_done
.copy_import:
    lda #17
    sta import_bytes
-   lda emitter_imports,y
    sta imports,y
    iny
    dec import_bytes
    bne -
    dex
    bne .copy_import
.inline_done:
    ldy relocation_offset
    jmp .copy_start
.many_imports:
    lda #object_many_imports
    bne .use_compact
.compact:
    lda #object_unit_names
.use_compact:
    sta magic+2                  ; emitter advances version for two pages
    jsr pack_imports
    bcs .overflow
    lda magic+2
    cmp #object_array_initial
    bcs .sparse
    jsr relocation_layout
    bcs .try_sparse
    lda magic+2
    cmp #object_initial_values
    bne .copy_start
    ldx #2*state_width-1
-   lda initial_work,x
    sta initial_near,x
    dex
    bpl -
    bmi .copy_start
.try_sparse:
    lda magic+2
    cmp #object_initial_values
    bne .overflow
    lda #object_sparse_initial
    sta magic+2
.sparse:
    lda has_initializer
    sta initial_count
    beq .sparse_layout
    jsr sparse_initial_start
    tay
    ldx #0
.record:
    lda initial_work,x
    ora initial_work+1,x
    beq .next_record
    txa
    sta meta,y
    iny
    lda initial_work,x
    sta meta,y
    iny
    lda initial_work+1,x
    sta meta,y
    iny
.next_record:
    inx
    inx
    cpx #2*state_width
    bne .record
.sparse_layout:
    jsr relocation_layout
    bcc .copy_start
.overflow:
    jmp emit_limit
.copy_start:
    ldx #0
.copy_out:
    cpx relocation_end
    beq .done
    lda reloc_work,x
    sta meta,y
    iny
    inx
    bne .copy_out
.done:
    rts

import_bytes: !byte 0

; Compact objects store a count, an array of eight-byte unit names, and
; ten-byte records (zero-based unit ID, export name, packed signature).
; Import IDs in relocation records still follow the original import order.
!zone pack_imports
pack_imports:
    lda #0
    sta pack_source
    sta pack_units
    sta pack_record
    sta pack_index
.next:
    lda pack_index
    cmp m_imports
    beq .finish
    ldy #0
    sty pack_unit_offset
    sty pack_unit_id
.find:
    lda pack_unit_id
    cmp pack_units
    beq .add
    ldx pack_source
    lda #8
    sta pack_left
.compare:
    lda emitter_imports,x
    cmp import_pack_work,y
    bne .skip
    inx
    iny
    dec pack_left
    bne .compare
    beq .record
.skip:
    lda pack_unit_offset
    clc
    adc #8
    sta pack_unit_offset
    tay
    inc pack_unit_id
    bne .find
.add:
    inc pack_units
    ldx pack_source
    lda #8
    sta pack_left
.copy_unit:
    lda emitter_imports,x
    sta import_pack_work,y
    inx
    iny
    dec pack_left
    bne .copy_unit
.record:
    ldy pack_record
    lda pack_unit_id
    sta import_pack_work+max_imports*8,y
    iny
    lda pack_source
    clc
    adc #8
    tax
    lda #9
    sta pack_left
.copy_symbol:
    lda emitter_imports,x
    sta import_pack_work+max_imports*8,y
    inx
    iny
    dec pack_left
    bne .copy_symbol
    stx pack_source
    sty pack_record
    inc pack_index
    jmp .next
.finish:
    lda pack_units
    sta unit_name_count
    jsr compact_symbol_start
    clc
    adc pack_record
    bcs .overflow
    lda pack_units
    asl
    asl
    asl
    tay
    tax
    beq .symbols
.copy_names:
    dex
    lda import_pack_work,x
    sta imports+1,x
    cpx #0
    bne .copy_names
.symbols:
    ldx #0
-   cpx pack_record
    beq .done
    lda import_pack_work+max_imports*8,x
    sta imports+1,y
    inx
    iny
    bne -
.done:
    clc
    rts
.overflow:
    sec
    rts

pack_source: !byte 0
pack_units: !byte 0
pack_record: !byte 0
pack_index: !byte 0
pack_unit_offset: !byte 0
pack_unit_id: !byte 0
pack_left: !byte 0
