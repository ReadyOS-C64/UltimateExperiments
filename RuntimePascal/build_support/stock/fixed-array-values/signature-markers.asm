; This is part of typed_signature_layout. The schema archive has already
; checked individual shape tags, Record roots and array endpoints. Check
; the marker's span before reading extension tags from its table.
; Y counts one word per extended position, and ptr addresses the table.
.measure_signature_marker:
    tya
    tax
    asl
    asl
    adc .next_marker
    bcs .bad_shape
    cmp .shape_end_marker
    bcc .base_fits
    bne .bad_shape
.base_fits:
    sta .group_end+1
    lda .next_marker
    lsr
    tay
    dey                         ; high byte of the first reference
.extension:
    lsr typed_signature_capacity_modes
    bcc .advance_extension
    lda (ptr),y
    beq .advance_extension
    lda .group_end+1
    adc #3                      ; carry from the managed position adds one
    bcs .bad_shape
    cmp .shape_end_marker
    bcc .extra_fits
    bne .bad_shape
.extra_fits:
    sta .group_end+1
    iny
    iny
.advance_extension:
    iny
    iny
    dex
    bne .extension
.group_end:
    lda #0
    sta .next_marker
    clc
    jmp .shape_restore
