; A still counts locals. A wide routine can need the stack check even
; when the count is zero, so return a separate decision in Z.
!zone record_value_guard_count
record_value_guard_count:
    lda emit_arity
    cmp #2*max_args+1
    lda emit_local_count
    bcc .done
    cmp #$ff
.done:
    rts
