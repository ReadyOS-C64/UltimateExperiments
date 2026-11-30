; The schema loan is active. X is the published gate; ptr addresses
; the candidate descriptor, which has passed structural validation.
!zone compare_published_record
compare_published_record:
    lda record_candidate_marker
    and #signature_type_mask
    beq .typed
    clc
    rts
.typed:
    stx .gate+1
    ldy #1
    lda (ptr),y
    tax
    dey
    lda (ptr),y
    jsr count_record_pointer_positions
    bne .record
    clc
    bcc .gate
.record:
    jsr schema_save_zp
    ldx .gate+1
    jsr typed_shape_registry_read
    sta signature_provider_offset
    stx signature_provider_offset+1
    lda ptr
    sta signature_candidate
    lda ptr+1
    sta signature_candidate+1
    lda object_code_page
    sta signature_candidate_page
    lda m_size
    sta signature_candidate_size
    lda magic+2
    and #1
    eor #1
    sta signature_candidate_size+1
    lda .gate+1
    lsr
    lsr
    tax
    jsr compare_cached_record_signature
    jsr schema_restore_and_return
.gate:
    ldx #0
    rts
