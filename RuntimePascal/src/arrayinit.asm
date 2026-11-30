; The two initializer work pages survive until the final emit pass.
!zone parse_array_initializer
parse_initializer_list:
    jsr peek
    cmp #')'
    beq .close
    lda #0
    sta .element+1
    ; A record uses the same cursor for a field-table offset.
    ldx declared_type
    cpx #(var_pointer|type_byte)
    bne +
    lda array_lower
+   sta .element
.next:
    lda declared_type
    cmp #(var_pointer|type_byte)
    bne +
    ldx .element
    lda record_names+8,x
    asl
    lda #type_byte
    adc #0
+   sta literal_type
    jsr parse_scalar_value
    lda value
    jsr array_initializer_put
    lda literal_type
    cmp #type_word
    bne +
    lda value+1
    jsr array_initializer_put
+   jsr peek
    cmp #','
    bne .close
    lda declared_type
    cmp #(var_pointer|type_byte)
    beq .record_advance
    lda .element+1
    cmp array_span+1
    bne .advance
    lda .element
    cmp array_span
    bcs .limit
.advance:
    inc .element
    bne .next_value
    inc .element+1
.next_value:
    jsr bump
    jmp .next
.record_advance:
    lda .element
    clc
    adc #record_field_size
    cmp array_lower+1
    beq .limit
    sta .element
    bne .next_value
.limit:
    jmp limit
.close:
    +punctuation ')'
    rts

array_initializer_finish:
    lda .cursor
    sta .end
    lda .cursor+1
    sta .end+1
    ldx variable_first
    inx
.group:
    cpx var_count
    beq .done
    stx .group_member
    jsr .set_dest
    ldx variable_first
    lda array_base_by_var,x
    sta .read_at
    lda array_base_hi,x
    and #1
    sta .read_at+1
.copy:
    ldx .read_at
    ldy .read_at+1
    jsr array_work_read
    jsr array_initializer_put
    inc .read_at
    bne +
    inc .read_at+1
+   lda .read_at
    cmp .end
    bne .copy
    lda .read_at+1
    cmp .end+1
    bne .copy
    ldx .group_member
    inx
    bne .group
.done:
    rts

.set_dest:
array_initializer_dest:
    lda array_base_by_var,x
    sta .cursor
    lda array_base_hi,x
    and #1
    sta .cursor+1
    rts
.cursor: !word 0
array_initializer_cursor = .cursor
.element: !word 0
.end: !word 0
.read_at: !word 0
.group_member: !byte 0

; Only reachable Array imports require initialization. A wide import
; can use both pages. Keep the original prefix encoding for lower data.
!zone select_array_initial
select_array_initial:
    lda m_imports
    beq .none
    sta .remaining
    ldx #0
    stx .offset
    stx .has_narrow
.import:
    ldy #0
.name:
    lda emitter_imports,x
    cmp provider_names+32,y
    bne .next
    inx
    iny
    cpy #8
    bne .name
    lda emitter_imports+8,x
    cmp #4*4
    bcs .upper
    inc .has_narrow
.next:
    dec .remaining
    beq .narrow
    lda .offset
    clc
    adc #17
    sta .offset
    tax
    bcc .import
.narrow:
    lda .has_narrow
    beq .none
.lower:
    ldx #0
.trim_lower:
    dex
    lda array_initial_work,x
    bne .prefix
    cpx #0
    bne .trim_lower
.none:
    clc
    rts
.prefix:
    inx
    stx array_init_length
    stx array_image_length
    lda #0
    sta array_image_start
    sta array_image_start+1
    cpx #0
    bne +
    lda #1
+   sta array_image_length+1
    lda #object_array_initial
    bne .selected
.upper:
    bit array_init_present
    bpl .lower
    ldx #0
.trim_upper:
    dex
    lda array_initial_upper,x
    bne .slice
    cpx #0
    bne .trim_upper
    beq .lower
.slice:
    stx .last
    ldx #0
    ldy #0
.trim_start:
    jsr array_work_read
    bne .first
    inx
    bne .trim_start
    iny
    bne .trim_start
.first:
    stx array_init_offset
    stx array_image_start
    sty array_image_start+1
    lda .last
    sec
    sbc array_image_start
    tax
    lda #1
    sbc array_image_start+1
    tay
    inx
    bne +
    iny
+   cpy #2
    bcc +
    jmp emit_limit               ; 512 bytes cannot fit the DLL payload
+   stx array_init_length
    stx array_image_length
    sty array_image_length+1
    tya
    asl
    ora array_image_start+1
    sta array_init_high
    lda #object_array_slice
.selected:
    pha
    lda has_initializer
    bne +
    jsr clear_initial_work
+   pla
    sec
    rts
.remaining: !byte 0
.offset: !byte 0
.has_narrow: !byte 0
.last: !byte 0

