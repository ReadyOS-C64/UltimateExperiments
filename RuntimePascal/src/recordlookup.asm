; Compare folded field names between the two byte indices in the shape.
!zone find_record_field
find_record_field:
    cpx array_lower+1
    beq .missing
    stx scan_offset
    ldy #7
-   lda ident,y
    cmp record_names,x
    bne .next
    inx
    dey
    bpl -
    clc
    rts
.next:
    lda scan_offset
    clc
    adc #record_field_size
    tax
    bne find_record_field
.missing:
    sec
    rts


!zone try_type_section
try_type_section:
    +try_kw key_type
    bcs .done
    jsr declare_types
    clc
.done:
    rts

