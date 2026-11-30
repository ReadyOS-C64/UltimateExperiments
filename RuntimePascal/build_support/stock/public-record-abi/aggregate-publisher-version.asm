; Keep the version required by the live Pascal body closure.
!zone select_live_record_version
select_live_record_version:
!ifdef record_run_requested {
    !if max_bodies > 8 { !error "Record Run demand requires a bit per body" }
    lda record_run_requested
    beq .done
    ldy #max_bodies-1
.body:
    lda body_marks,y
    beq .next_body
    lda slot_bits,y
    and record_run_requested
    bne .mixed
.next_body:
    dey
    bpl .body
}
.done:
    rts
.mixed:
    ldx #object_record_aggregate
    rts

