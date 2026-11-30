; Header-only helper. The assembler body span includes its source text
; and excludes the first dot of its line-leading terminator.
!zone collect_asm_body
bookmark_asm_body:
    lda cursor
    sta .begin_low
    lda source_read+2
    sta .begin_page
    rts

collect_asm_body:
    stx active_body
    lda #0
    sta body_start,x
    lda .begin_low
    sta cursor
    sta asm_body_begin_lo,x
    lda .begin_page
    sta source_read+2
    eor #>source
    sta asm_body_begin_hi,x
    lda declaration_arity
    beq .line
    asl
    asl
    asl
    sta .parameter_end+1
    ldy .parameter_base,x
    ldx #0
.parameter:
    lda parameter_names,x
    sta asm_parameters,y
    iny
    inx
.parameter_end:
    cpx #0
    bne .parameter
    beq .line
.whitespace:
    jsr bump
.line:
    jsr read_char
    cmp #32
    beq .whitespace
    cmp #9
    beq .whitespace
    cmp #'.'
    bne .other
    lda cursor
    sta .line_low
    lda source_read+2
    eor #>source
    sta .line_high
    jsr match_asm_terminator
    bcs .other
.tail:
    cmp #';'
    beq .comment
    cmp #0
    beq .finish
    cmp #13
    beq .finish
    cmp #10
    beq .finish
    cmp #32
    beq .next_tail
    cmp #9
    bne .bad
.next_tail:
    jsr read_next
    sty cursor
    jmp .tail
.comment:
    jsr read_next
    cmp #13
    beq .commit_tail
    cmp #10
    beq .commit_tail
    cmp #0
    bne .comment
.commit_tail:
    sty cursor
.finish:
    ldx active_body
    lda .line_low
    sta asm_body_end_lo,x
    lda .line_high
    sta asm_body_end_hi,x
    rts
.skip:
    jsr read_next
.other:
    cmp #0
    beq .missing
    cmp #13
    beq .next_line
    cmp #10
    bne .skip
.next_line:
    sty cursor
    jmp .whitespace
.missing:
    sty cursor
.bad:
    jmp syntax
.begin_low: !byte 0
.begin_page: !byte 0
.line_low: !byte 0
.line_high: !byte 0
.parameter_base:
!for .body, 0, max_bodies-1 {
    !byte .body*max_args*8
}

; Consume one private data declaration from the implementation section.
asm_parse_data:
    +try_kw key_data
    bcs +
    jsr name
    lda #0                       ; the private data kind has no ABI signature
    sta declared_type
    sta declaration_arity
    +punctuation ';'
    jsr bookmark_asm_body
    jsr parse_body
    clc
+   rts

!zone match_asm_terminator
match_asm_terminator:
    ldx active_body
    lda body_types,x
    beq .data
    lda #<.end_routine
    ldy #>.end_routine
    ldx #.end_data-.end_routine
    bne .select
.data:
    lda #<.end_data
    ldy #>.end_data
    ldx #.end-.end_data
.select:
    sta .expected+1
    sty .expected+2
    stx .length+1
    ldx #0
.next:
    jsr folded
.expected:
    cmp .end_routine,x
    bne .other
    jsr bump
    inx
.length:
    cpx #0
    bne .next
    jsr folded
    jmp is_name                  ; a longer directive is an ordinary line
.other:
    cmp #'m'
    bne +
    ror assembly_source          ; request macro preflight
+   sec
    rts
.end_routine: !text ".endroutine"
.end_data: !text ".enddata"
.end:

