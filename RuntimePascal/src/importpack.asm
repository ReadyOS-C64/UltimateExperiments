; Return Y at the first relocation. Check the whole import area and every
; unit index before the linker or dependency walker decodes a key.
!zone compact_import_layout
compact_import_layout:
    lda unit_name_count
    bne .nonempty
    lda m_imports
    bne .bad
    lda magic+2
    cmp #object_subtraction
    bcc .bad
    ldy #<(imports+1)
    clc
    rts
.nonempty:
    cmp m_imports
    bcc +
    bne .bad
+   jsr compact_symbol_start
    sta compact_end
    ldx m_imports
.next:
    ldy compact_end
    lda meta,y
    cmp unit_name_count
    bcs .bad
    tya
    clc
    adc #10
    bcs .bad
    sta compact_end
    dex
    bne .next
    tay
    clc
    rts
.bad:
    sec
    rts

compact_symbol_start:
    lda unit_name_count
    asl
    asl
    asl
    clc
    adc #<(imports+1)
    rts

compact_end: !byte 0

; X selects a validated import. Set aux to its full 17-byte typed key.
; The compact path expands one record into resident RAM on demand.
!zone object_import
object_import:
    lda magic+2
    cmp #object_unit_names
    bcs .compact
    txa
    asl
    asl
    asl
    asl
    stx key_id
    adc key_id
    adc #<imports
    sta aux
    lda #>imports
    sta aux+1
    rts
.compact:
    jsr compact_symbol_start
    sta key_start
    txa
    asl
    sta key_twice
    asl
    asl
    adc key_twice
    adc key_start
    sta key_offset
    tax
    lda meta,x
    asl
    asl
    asl
    tay
    ldx #0
.copy_unit:
    lda imports+1,y
    sta expanded_key,x
    iny
    inx
    cpx #8
    bne .copy_unit
    ldy key_offset
.copy_symbol:
    iny
    lda meta,y
    sta expanded_key,x
    inx
    cpx #17
    bne .copy_symbol
    lda #<expanded_key
    sta aux
    lda #>expanded_key
    sta aux+1
    rts

key_id: !byte 0
key_start: !byte 0
key_twice: !byte 0
key_offset: !byte 0
expanded_key: !fill 17
