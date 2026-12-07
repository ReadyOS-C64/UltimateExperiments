; Link owns the RAM under KERNAL for the duration of a synchronous
; validation or publication. The caller selects RAM with I/O visible.
ordinal_validate_typed_entry:
    jmp public_validate_typed
ordinal_compare_export_entry:
    jmp compare_public_export
ordinal_compare_import_entry:
    jmp find_public_export
ordinal_store_cached_entry:
    jmp store_public_cached_object
ordinal_schema_prefix_entry:
    jmp public_prefix
ordinal_typed_layout_entry:
    jmp public_typing
ordinal_typed_code_end_entry:
    jmp public_code_end
ordinal_publish_entry:
    jmp publish
ordinal_library_entry:
    jmp validate_library_node
!ifdef ordinal_publish_promote_entry {
ordinal_prepare_entry:
    jmp prepare_public_ordinal_candidate
ordinal_append_entry:
    jmp append_public_ordinal_candidate
} else {
    !fill 6,0
}
!ifdef ordinal_qualify_export_entry {
ordinal_qualify_entry:
    jmp qualify_public_ordinal
} else {
    !fill 3,0
}
!ifdef ordinal_public_compiler_control_enabled {
ordinal_compiler_entry:
    jmp ordinal_public_call_control
}

native_validate_typed:
    ldx #<validate_typed_object
    ldy #>validate_typed_object
    jmp load_typed_candidate_loan

; The comparison retrieves a canonical REU span with I/O visible.
; The pure banked worker only borrows the I/O map for these short calls.
!macro public_compare_banked .entry,.copy_span {
    php
    sei
    pha
    lda $01
    sta .port+1
    and #$fc
    sta $01
    pla
    jsr .entry
    php
    !if .copy_span {
        ldy #3
-       lda banked_ordinal_wire_offset,y
        sta ordinal_wire_offset,y
        dey
        bpl -
    }
.port:
    lda #0
    sta $01
    pla
    lsr
    bcs .bad
    plp
    clc
    rts
.bad:
    plp
    sec
    rts
}

!zone open_signed_ordinal_trailer
open_signed_ordinal_trailer:
    +public_compare_banked ordinal_link_open_entry,1
!zone find_ordinal_annex_lane
find_ordinal_annex_lane:
    +public_compare_banked ordinal_link_find_entry,0
!zone compare_ordinal_annex_lanes
compare_ordinal_annex_lanes:
    +public_compare_banked ordinal_link_compare_entry,0

ordinal_wire_offset: !word 0
ordinal_wire_size: !word 0

; Comparison starts only after public_validate_typed has copied its
; admitted span. Qualification has no active typed validation.
cache_span_work = saved_public_wire
