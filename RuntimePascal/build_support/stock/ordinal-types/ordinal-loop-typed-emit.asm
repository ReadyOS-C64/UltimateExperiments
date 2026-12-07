; On a sticky endpoint error this entry jumps to the same resolved
; destination as the comparison's false edge. The module's normal
; short-branch relaxation and paged fixups handle both edges.
!zone emit_checked_for_compare
emit_checked_for_compare:
    pha
    tax
    lda term_low,x
    tax
    lda variable_source_hi,x   ; generated bound is never external
    beq .ordinary
    ldx emit_stmt
    lda statement_kind,x
    and #stmt_kind_mask
    cmp #stmt_ge
    beq .checked
    cmp #stmt_le
    beq .checked
.ordinary:
    pla
    ldx emit_stmt
    jmp emit_for_compare        ; its final put_word leaves A=0
.checked:
    lda #object_ordinal_guard
    jsr require_control_version
    lda #$20
    jsr put
    lda #rel_ordinal_guard
    jsr record_operand
    lda #0
    jsr put_word
    lda #0
    jsr put_word
    lda #$ff
    jsr put
    jsr put
    lda #$90
    jsr put
    lda #3
    jsr put
    lda #$4c
    jsr put
    lda #rel_jump
    jsr record_operand
    ldx emit_stmt
    lda statement_target,x
    cmp emit_stmt_end
    bne +
    lda body_index
    ora #branch_return_tag
+   jsr put_word
    jmp .ordinary
