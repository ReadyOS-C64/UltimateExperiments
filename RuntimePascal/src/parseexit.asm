; Exit is intrinsic when a visible routine or alias does not claim the name.
!zone unshadowed_exit
unshadowed_exit:
    ldx #4
-   lda ident,x
    cmp .name,x
    bne .ordinary
    dex
    bpl -
    jsr lookup_routine
    bcc .ordinary
    jsr lookup_external
    bcc .ordinary
    jsr lookup_used_routine
    bcc .ordinary
    clc
    rts
.ordinary:
    sec
    rts
.name: !text "exit",0

!zone parse_exit
parse_exit:
    lda body_type
    cmp #type_procedure
    beq .procedure
    sta expression_type
    +punctuation '('
    lda #stmt_result
    ldx body_type
    cpx #type_boolean
    beq .boolean
    jsr add_statement
    txa
    pha
    jsr parse_expression
    pla
    tax
    jsr finish_statement_terms
    jmp .close
.boolean:
    sta boolean_target_kind
    jsr parse_boolean_assignment
.close:
    +punctuation ')'
    jmp .return
.procedure:
    jsr peek
    cmp #'('
    bne .return
    jsr bump
    +punctuation ')'
.return:
    lda #stmt_return
    jsr add_statement
    lda #stmt_assign
    rts

; An END without a trailing result assignment must be unreachable.
; An unvisited statement has $ff in Emit's idle branch lane. A scheduled
; statement links to the previous stack head, and retains that non-$ff
; value after popping. The head encodes a statement index plus one.
!zone verify_function_exit
verify_function_exit:
    ldx active_body
    ldy body_stmts,x
    sty .first
    lda #0
    sta .head
    ldx statement_count
    lda #$ff
.clear:
    cpx .first
    beq .start
    dex
    sta branch_mode,x
    bne .clear
.start:
    jsr .schedule
.next:
    ldx .head
    beq .done
    dex
    lda branch_mode,x
    sta .head
    lda statement_kind,x
    cmp #stmt_return
    beq .next
    cmp #stmt_jump
    beq .jump
    cmp #stmt_call
    beq .fallthrough
    cmp #stmt_eq
    bcc .fallthrough
    ldy statement_target,x
    jsr .schedule
.fallthrough:
    txa
    tay
    iny
    jsr .schedule
    jmp .next
.jump:
    ldy statement_target,x
    jsr .schedule
    jmp .next
.done:
    rts

.schedule:
    cpy statement_count
    beq .missing
    lda branch_mode,y
    cmp #$ff
    bne .visited
    lda .head
    sta branch_mode,y
    iny
    sty .head
.visited:
    rts
.missing:
    jsr rewind_keyword
    jmp syntax

.first: !byte 0
.head: !byte 0
