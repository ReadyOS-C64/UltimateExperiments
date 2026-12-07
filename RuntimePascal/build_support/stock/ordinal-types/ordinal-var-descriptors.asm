; An ordinal VAR actual and formal describe the same mutable scalar.
; Unlike a value argument, the caller cannot change width or widen the
; bounds. References are offsets in the live compiler descriptor arena.
; X is the formal reference, Y the actual. Carry is set on mismatch.
; The native extent validator has already admitted both descriptors.
!zone match_ordinal_var_descriptors
match_ordinal_var_descriptors:
    cpx #0
    bne .typed
    cpy #0
    beq .same
    bne .different
.typed:
    cpy #0
    beq .different
    lda ordinal_buffer-1,x
    cmp ordinal_buffer-1,y       ; match the interned enum root as well
    bne .different
    lda ordinal_buffer-2,x
    cmp ordinal_buffer-2,y
    bne .different
    sta .remaining
.next:
    lda ordinal_buffer,x
    cmp ordinal_buffer,y
    bne .different
    inx
    iny
    dec .remaining
    bne .next
.same:
    clc
    rts
.different:
    sec
    rts
.remaining:
    !byte 0
