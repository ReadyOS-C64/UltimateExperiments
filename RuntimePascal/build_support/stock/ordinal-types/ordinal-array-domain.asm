; A first bound falls into three cases after the opening bracket:
; positive when a literal lower bound still needs its upper bound,
; or negative when a count or named type supplied the whole shape.
!zone read_named_array_domain
read_named_array_domain:
!ifdef ordinal_array_nominal {
    ldx #0
    stx ordinal_array_axis
}
    jsr scan_ordinal_name
    bcs .literal
    cmp #ordinal_constant_candidate
    beq .literal
    ldy ordinal_decl_refs,x
    lda ordinal_buffer-1,y
!ifdef ordinal_array_nominal {
    jsr require_owned_ordinal_array
    sta ordinal_array_axis
} else {
    bne .nominal
}
    lda ordinal_buffer+1,y
    sta array_lower
    lda ordinal_buffer+2,y
    sta array_lower+1
    lda ordinal_buffer+3,y
    sta value
    lda ordinal_buffer+4,y
    sta value+1
!ifdef ordinal_array_nominal {
    jmp normalize_ordinal_array_geometry
} else {
    lda #$80
    bne .done
}
.literal:
    jsr word_bound
    jsr peek
    cmp #']'
    beq .count
    lda value
    sta array_lower
    lda value+1
    sta array_lower+1
    ; Reuse the original adjacent-dot spelling before returning to
    ; the unbanked parser for the upper constant expression.
    lda #'.'
    jsr expect_char
    jsr read_char
    cmp #'.'
    bne .delimiter
    jsr bump
    lda #1
    bne .done
.count:
    lda #0
    sta array_lower
    sta array_lower+1
    cmp value
    bne +
    dec value+1
+   dec value
!ifdef ordinal_array_nominal {
    jmp normalize_ordinal_array_geometry
} else {
    lda #$80
}
.done:
    clc
    rts
!ifndef ordinal_array_nominal {
.nominal:
    jmp syntax_at_name
}
.delimiter:
    jmp syntax
