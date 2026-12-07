; This code borrows the Macro Map before that worker is needed. Only
; unpaged units with one parameterless scalar export qualify.
!if hosted {
    asm_plain_constant_gate = asm_constant_lookup_gate
} else {
    ; The ordinary Graph checkout installs the complete lookup here.
    asm_plain_constant_gate = asm_constant_lookup_ram
}

* = asm_try_plain
!zone asm_try_plain
    lda assembly_source
    bmi .early_general
    lda var_count
    ora declaration_count
    ora source_parked
    bne .early_general
    lda body_count
    cmp #1
    bne .early_general
    cmp m_exports
    bne .early_general
    lda exports+8
    beq .early_general
    cmp #type_procedure+1
    bcc .body
.early_general:
!if hosted {
    jmp asm_full_prepass
} else {
    sec
    rts
}
.body:
    lda asm_body_begin_hi
    ora #>source
    sta .source+2
    lda asm_body_end_hi
    ora #>source
    cmp #>source_extension
    bcs .early_general
    sta .end_high+1
    lda asm_body_end_lo
    sta .end_low+1
    ldy asm_body_begin_lo
    cpy .end_low+1
    lda .source+2
    sbc .end_high+1
    bcs .early_general
    jsr .read
.leading:
    beq .body_done
    cmp #' '
    beq .next_line_byte
    cmp #9
    beq .next_line_byte
    cmp #13
    beq .next_line_byte
    cmp #10
    beq .next_line_byte
    cmp #';'
    beq .comment
    ldx #3
.mnemonic:
    ora #$20
    cmp #'a'
    bcc .general
    cmp #'z'+1
    bcs .general
    jsr .next
    dex
    bne .mnemonic
    cmp #' '
    beq .tail_next
    cmp #9
    beq .tail_next
    cmp #';'
    beq .comment
    cmp #13
    beq .next_line_byte
    cmp #10
    beq .next_line_byte
    cmp #0
    beq .body_done
    bne .general
.next_line_byte:
    jsr .next
    jmp .leading
.tail_next:
    jsr .next
.tail:
    cmp #39
    beq .general
    cmp #'.'
    beq .general
    cmp #':'
    beq .general
    cmp #';'
    beq .comment
.line_end:
    cmp #13
    beq .next_line_byte
    cmp #10
    beq .next_line_byte
    cmp #0
    beq .body_done
    jmp .tail_next
.comment:
    jsr .next
    cmp #13
    beq .next_line_byte
    cmp #10
    beq .next_line_byte
    cmp #0
    bne .comment
.body_done:
    lda #0
    sta asm_signed_active
    ; No constants exist. The common expression parser still diagnoses
    ; unknown names via the ordinary label lookup.
    lda #$38                     ; SEC
    sta asm_plain_constant_gate
    lda #$60                     ; RTS
    sta asm_plain_constant_gate+1
    clc
    rts
.general:
!if hosted {
    jmp asm_full_prepass
} else {
    sec
    rts
}
.next:
    iny
    bne .read
    inc .source+2
.read:
.end_low:
    cpy #0
    bne .source
    lda .source+2
.end_high:
    cmp #0
    beq .end
.source:
    lda source,y
    rts
.end:
    lda #0
    rts

; The shared post-Macro handoff selects this entry on both routes.
!if hosted {
    !fill load_readyos_asm_encoder-*,0
    !source "src/readyos-encoder-reader.asm"
}
