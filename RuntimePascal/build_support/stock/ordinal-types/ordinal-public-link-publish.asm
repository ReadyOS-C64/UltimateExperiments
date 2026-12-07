; Native publication reaches this call after it has checked and linked
; the candidate. Couple the appendix row to the canonical cached object.
!zone store_public_cached_object
store_public_cached_object:
    jsr store_cached_object
    lda magic+2
    cmp #object_typed_signature
    bcs .commit
    lda #0
    sta loaned_public_size
    sta loaned_public_size+1
    lda #1
    sta loaned_public_admitted
.commit:
    ldx pending_slot
    jmp commit_public_ordinal_span
