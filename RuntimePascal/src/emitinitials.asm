; Merge variable masks for every reachable routine, including the
; exported state accessors synthesized without statement records.
!zone prune_initializers
prune_initializers:
    lda #0
    sta live_variables
    sta has_initializer
    ldy body_count
.body:
    dey
    lda body_marks,y
    beq .next
    lda state_bodies,y
    beq .routine
    and #$7f
    tax
    lda slot_bits-1,x
    bne .merge
.routine:
    lda body_variables,y
.merge:
    ora live_variables
    sta live_variables
.next:
    cpy #0
    bne .body

    lda live_variables
    jmp apply_live_initializers

live_variables: !byte 0
