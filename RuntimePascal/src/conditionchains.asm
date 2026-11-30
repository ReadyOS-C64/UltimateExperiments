; Append A's old chain to the tail of the nonempty chain in X.
join_condition_chains:
    tay
    txa
    pha
-   dex
    lda statement_target,x
    beq +
    tax
    bne -
+   tya
    sta statement_target,x
    pla
    tax
    rts

add_condition_jump:
    pha
    lda #stmt_jump
    jsr add_statement
    pla
    sta statement_target,x
    inx
    rts

; Resolve every pending edge in X to statement A.
patch_condition_chain:
    tay
    cpx #0
    beq +
-   dex
    lda statement_target,x
    pha
    tya
    sta statement_target,x
    pla
    tax
    bne -
+   rts
