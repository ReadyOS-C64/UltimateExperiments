; Late Pascal finalization has finished all body emission. The retired
; Parse capsule can be reused here. Its descriptor arena and the saved
; editor source remain live until the outer Emit loan returns.
!zone ordinal_public_emit_control
prepare_public_ordinal_candidate:
    sta .version+1
    jsr .open_hidden
    lda m_exports
    asl
    asl
    tax
    beq .imports
.scan_exports:
    dex
    lda ordinal_callable_rows,x
    bne .present
    txa
    bne .scan_exports
.imports:
!ifdef ordinal_public_imports_enabled {
    lda m_imports
    asl
    asl
    tax
    beq .plain
.scan_imports:
    dex
    lda ordinal_publish_lane_refs+$40,x
    bne .present
    txa
    bne .scan_imports
}
.plain:
    jsr .close_hidden
.version:
    lda #0
    clc
    rts
.present:
    jsr .close_hidden
    ldx #0
    jsr .mount
    bcs .mount_failed
    jsr .open_hidden
!ifndef ordinal_public_imports_enabled {
    ; No compiler import hook owns this retired Parse range yet.
    lda m_imports
    asl
    asl
    tax
    beq .no_imports
    lda #0
-   dex
    sta ordinal_publish_lane_refs+$40,x
    bne -
.no_imports:
}
    jsr ordinal_publish_promote_entry
    jsr ordinal_publish_lanes_entry
    jsr .close_hidden
    lda emit_control_abi
    ora #$80
    sta emit_control_abi
    lda .version+1
    cmp #object_public_array
    bcs +
    lda #object_public_array    ; use the native counted typed table
+   clc
.mount_failed:
    rts

append_public_ordinal_candidate:
    sty .cursor+1
    ldx #1
    jsr .mount
    bcs .mount_failed
    jsr .open_hidden
!if hosted {
    ldx schema_initializer_tail+2
    cpx #((>append_array_initial)+1)
    lda #0
    rol
} else {
    lda magic+2
    cmp #object_record_annex
    lda #0
    rol
}
.cursor:
    ldy #0
    jsr ordinal_publish_append_entry
    bcs .too_large
    jsr .close_hidden
    clc
    rts
.too_large:
    jsr .close_hidden
    lda #err_limit
    sec
    rts

; X selects the prepare page or the append packet. Deferred DMA writes
; under I/O and the packet is checked before the decoder runs.
.mount:
    stx .packet+1
    lda .stock_pages,x
    sta .extent+1
    lda .stock_offsets,x
    jsr source_reu_setup
!if hosted {
    lda ordinal_stock_bank
} else {
    lda #ordinal_stock_bank
}
    sta dma_reu+2
    lda .stage_pages,x
    sta dma_c64+1
.extent:
    lda #0
    sta dma_len+1
    php
    sei
    lda #$81
    jsr dma
    jsr .open_hidden
    lda $ff00
    sta $ff00
.packet:
    ldx #0
    lda ordinal_source_shadow-2
    cmp .seal_low,x
    bne .damaged
    lda ordinal_source_shadow-1
    cmp .seal_high,x
    bne .damaged
    ldx #>ordinal_source_shadow
    jsr checksum_through_page
    bne .damaged
    ldx .packet+1
    lda .wire_low,x
    sta dma_c64
    lda .wire_high,x
    sta dma_c64+1
    jsr unpack_staged_block
    jsr .close_hidden
    plp
    clc
    rts
.damaged:
    jsr .close_hidden
    plp
    lda #err_reu
    sec
    rts

.open_hidden:
    php
    sei
    pla
    sta .interrupt+1
    lda $01
    sta .port+1
    and #$fc
    sta $01
    rts
.close_hidden:
.port:
    lda #0
    sta $01
.interrupt:
    lda #0
    pha
    plp
    rts

.stock_offsets:
    !byte stock_rpopub_page+ordinal_publish_prepare_stock_offset
    !byte stock_rpopub_page+ordinal_publish_append_stock_offset
.stock_pages:
    !byte ordinal_publish_prepare_stock_pages,ordinal_publish_append_stock_pages
.stage_pages:
    !byte >ordinal_publish_prepare_stock_stage,>ordinal_publish_append_stock_stage
.seal_low:
    !byte <ordinal_publish_prepare_stock_seal,<ordinal_publish_append_stock_seal
.seal_high:
    !byte >ordinal_publish_prepare_stock_seal,>ordinal_publish_append_stock_seal
.wire_low:
    !byte <ordinal_publish_prepare_stock_wire,<ordinal_publish_append_stock_wire
.wire_high:
    !byte >ordinal_publish_prepare_stock_wire,>ordinal_publish_append_stock_wire
end_ordinal_public_emit_control:
