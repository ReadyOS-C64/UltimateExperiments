; Begin with relative branches. Once an edge outgrows its range, keep
; the absolute form on subsequent passes. Growth between endpoints cannot
; shorten any other edge. Both encodings use existing object formats.
!zone emit_branch
emit_branch:
    ldx emit_stmt
    lda statement_target,x
    cmp emit_stmt_end
    bne +
    lda body_index
    ora #branch_return_tag       ; branch goes to this routine's RTS
+   sta branch_target,x
    lda branch_mode,x
    bmi .long
    lda statement_kind,x
    cmp #stmt_jump
    bne .condition
    lda #$b8                     ; CLV / BVC
    jsr put
    lda #$50
    bne .single
.condition:
    and #stmt_kind_mask
    cmp #stmt_le
    beq .le
    cmp #stmt_gt
    beq .gt
    sec
    sbc #stmt_eq
    tax
    lda false_tests,x
.single:
    jsr put
    lda #0
    beq .target
.le:
    lda #$90                     ; BCC over BNE when left is less
    jsr put
    lda #2
    jsr put
    lda #$d0
    bne .single
.gt:
    lda #short_branch_gt
    sta branch_mode,x
    lda #$90                     ; BCC and BEQ both target the false edge
    jsr put
    lda #0
    jsr put
    lda #$f0
    bne .single
.target:
    jsr put
    ldx emit_stmt
    tya
    sta branch_end,x
    lda branch_mode,x
    and #short_branch_gt
    ora #short_branch
    ora code_page
    sta branch_mode,x
    rts
.long:
    lda statement_kind,x
    cmp #stmt_jump
    beq .jump
    and #stmt_kind_mask
    sec
    sbc #stmt_eq
    tax
    lda true_first,x
    beq .one
    jsr put
    lda true_offset,x
    jsr put
.one:
    lda true_last,x
    jsr put
    lda #3
    jsr put
.jump:
    lda #$4c
    jsr put
    lda #rel_jump
    jsr record_operand
    ldx emit_stmt
    lda branch_target,x
    jmp put_word

false_tests: !byte $d0,$f0,$b0,0,0,$90
true_first:  !byte 0,0,0,$90,$90,0
true_offset: !byte 0,0,0,5,2,0
true_last:   !byte $f0,$d0,$90,$f0,$d0,$b0

; Patch every short displacement. Return carry set if a new emission
; pass is required. A branch may cross the code page boundary in either
; direction. Its displacement is relative to the full instruction end.
!zone relax_branches
relax_branches:
    lda #0
    sta branch_changed
    ldx #0
.next:
    cpx statement_count
    bne +
    asl branch_changed
    rts
+   lda branch_mode,x
    beq .advance
    bmi .advance
    and #1                       ; the low bit is the branch endpoint page
    sta branch_end_page
    txa
    pha
    lda branch_target,x
    tax
    jsr branch_destination
    sta branch_target_page
    pla
    tax
    tya
    sec
    sbc branch_end,x
    sta branch_delta
    lda branch_target_page
    sbc branch_end_page
    ldy branch_delta
    bmi .negative
    cmp #0
    bne .expand
    lda branch_mode,x
    and #short_branch_gt
    beq .patch
    cpy #126                    ; first BCC is two bytes farther away
    bcs .expand
    bcc .patch
.negative:
    cmp #$ff
    bne .expand
.patch:
    lda branch_end,x
    sec
    sbc #1
    tay
    lda branch_end_page
    sbc #0
    clc
    adc #>object
    sta .last+2
    lda branch_delta
.last:
    sta object,y
    lda branch_mode,x
    and #short_branch_gt
    beq .advance
    tya
    sec
    sbc #2
    tay
    lda .last+2
    sbc #0
    sta .first+2
    lda branch_delta
    clc
    adc #2
.first:
    sta object,y
    jmp .advance
.expand:
    lda #$80
    sta branch_mode,x
    sta branch_changed
.advance:
    inx
    jmp .next

; X is a symbolic destination. Return its page in A, offset in Y.
branch_destination:
    cpx #branch_return_tag
    bcs .return
    ldy statement_code,x
    lda statement_code_page,x
    rts
.return:
    txa
    and #$ff-branch_return_tag
    tax
    ldy body_return,x
    lda body_return_page,x
    rts

branch_target_page: !byte 0
branch_end_page: !byte 0
branch_changed: !byte 0
branch_delta: !byte 0
short_branch = 2
short_branch_gt = 4
