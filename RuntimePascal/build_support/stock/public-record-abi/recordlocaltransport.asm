; The internal call uses the same owner-bearing word when its target
; is an export. Private record routines still use an owned arena handle.
; The transport helper's return address and the saved arguments sit
; above the marker used by the typed argument loop.
!zone select_record_call_transport
select_record_call_transport_entry:
    tsx
    lda $0108,x
    jsr compile_header_descriptor
    cpy m_exports
    bcc .published
    cpy #max_bodies
    bcc .private
.published:
    jmp select_public_record_actual
.private:
    jmp parse_pointer_term

; The projected-call term keeps the callee row outside the child so
; nested actuals can replace the scanner's cursors and call keys.
!zone parse_record_call_by_row
parse_record_call_by_row_entry:
    cpx #max_bodies
    bcs .extern
    stx lookup_index
    lda body_types,x
    jmp parse_known_local_call
.extern:
    txa
    sbc #max_bodies
    sta lookup_index
    jsr read_aliased_call_key
    jmp typed_call_known

!if hosted = 0 {
tag_local_record_projection_entry:
    cmp m_exports
    bcc .borrowed
    ora #pointer_call_tag
    rts
.borrowed:
    sta record_result_row
    lda #pointer_external_record_tag
    rts
}

!zone lookup_published_record_alias
lookup_published_record_alias_entry:
    jsr lookup_routine
    bcs .import
    ldx lookup_index
    cpx m_exports
    rts
.import:
    jmp lookup_imported_routine
