; A routine's labels keep Pascal's folded eight-character name width.
; Different routines can use the same spelling.
asm_max_labels = 32
asm_label_names = load_stage
asm_label_bodies = asm_label_names+$100
asm_label_lo = asm_label_bodies+asm_max_labels
asm_label_hi = asm_label_lo+asm_max_labels
!if asm_label_hi+asm_max_labels > declaration_names { !error "assembly labels overlap the constant table" }

!zone asm_read_name
asm_read_name:
    ldx #0
    jsr asm_read
.next:
    cmp #'0'
    bcc .finish
    cmp #'9'+1
    bcc .digit
    cmp #'_'
    beq .store
    ora #$20
    cmp #'a'
    bcc .finish
    cmp #'z'+1
    bcs .finish
    bcc .store
.digit:
    cpx #0
    beq .finish
.store:
    cpx #8
    bcc +
    jmp asm_syntax
+   sta asm_name,x
    inx
    jsr asm_step
    jmp .next
.finish:
    stx asm_name_length
    lda #0
.pad:
    cpx #8
    beq .done
    sta asm_name,x
    inx
    bne .pad
.done:
    jmp asm_read

!zone asm_find_label
asm_find_label:
    lda #0
    sta .index
.next:
    ldx .index
    cpx asm_label_count
    beq .missing
    lda asm_label_bodies,x
    cmp body_index
    bne .skip
    txa
    asl
    asl
    asl
    tay
    ldx #0
.compare:
    lda asm_name,x
    cmp asm_label_names,y
    bne .skip
    iny
    inx
    cpx #8
    bcc .compare
    ldx .index
    clc
    rts
.skip:
    inc .index
    bne .next
.missing:
    sec
    rts
.index: !byte 0

!zone asm_define_label
asm_define_label:
    lda asm_pass
    bne .done
    jsr asm_find_label
    bcc asm_symbol_syntax
    cpx #asm_max_labels
    beq .limit
    lda body_index
    sta asm_label_bodies,x
    lda scratch_offset
    sta asm_label_lo,x
    lda code_page
    sta asm_label_hi,x
    jsr asm_capture_depth
    txa
    asl
    asl
    asl
    tay
    ldx #0
.copy:
    lda asm_name,x
    sta asm_label_names,y
    iny
    inx
    cpx #8
    bcc .copy
    inc asm_label_count
.done:
    rts
.limit:
    jmp emit_limit

asm_symbol_syntax:
    lda asm_cursor
    sec
    sbc asm_name_length
    sta asm_cursor
    bcs +
    dec asm_cursor+1
+   jmp asm_syntax

!zone asm_branch_label
asm_branch_label:
    ldx asm_name_length
    beq asm_symbol_syntax
    lda asm_pass
    bne .resolve
    lda #1
    sta asm_needs_symbols
    lda #0
    beq .save
.resolve:
    jsr asm_find_label
    bcs asm_symbol_syntax
    jsr asm_check_branch
    jsr asm_branch_delta
    bcs asm_symbol_syntax
.save:
    sta asm_number_low
    lda #12
    sta asm_mode
    rts

; X identifies the target. Carry reports a signed byte range failure.
!zone asm_branch_delta
asm_branch_delta:
    lda scratch_offset
    clc
    adc #2
    sta asm_number_low
    lda code_page
    adc #0
    sta asm_number_high
    lda asm_label_lo,x
    sec
    sbc asm_number_low
    tay
    lda asm_label_hi,x
    sbc asm_number_high
    cpy #$80
    bcc .unsigned
    cmp #$ff
    beq .fit
    bne .invalid
.unsigned:
    cmp #0
    bne .invalid
.fit:
    tya
    clc
    rts
.invalid:
    sec
    rts

!zone asm_constant
asm_constant:
    jsr asm_read_name
    lda asm_name_length
    beq asm_symbol_syntax
    ldx #7
.copy:
    lda asm_name,x
    sta ident,x
    dex
    bpl .copy
    jsr lookup_constant
    bcs asm_label_value
    txa
    asl
    tax
    lda constant_values,x
    sta asm_number_low
    lda constant_values+1,x
    sta asm_number_high
    rts

!zone asm_label_value
asm_label_value:
    lda #1
    sta asm_value_is_label
    sta asm_has_label
    sta asm_needs_symbols
    lda asm_pass
    bne .resolve
    rts
.resolve:
    jsr asm_find_label
    bcc +
    jmp asm_symbol_syntax
+   lda asm_label_lo,x
    sta asm_number_low
    lda asm_label_hi,x
    sta asm_number_high
    rts

asm_pass: !byte 0
asm_needs_symbols: !byte 0
asm_label_count: !byte 0
asm_name_length: !byte 0
