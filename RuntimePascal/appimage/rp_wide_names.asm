; Wide symbol tables share the caller's owned image bank. Their tail
; lies beyond the exported PRG and accommodates eight modules, each
; with 32 exports, and 128 references across the project.
; The optional scalar ABI uses three argument nibbles and one result
; nibble. A zero descriptor is the raw Assembly symbol contract.
rp_wide_err_symbol = 5
rp_wide_err_duplicate = 6
rp_wide_err_signature = 7
rp_wide_export_limit = 32
rp_wide_reference_limit = 128
rp_wide_export_base = rp_image_max_size
rp_wide_reference_base = rp_wide_export_base+rp_wide_slots*$200
rp_wide_provider_exports = $fe00
!if rp_wide_reference_base+rp_wide_reference_limit*32 > $10000 { !error "Wide symbols cross their REU bank" }
!if rp_wide_reference_base+rp_wide_reference_limit*32 > rp_wide_provider_exports { !error "Library exports overlap wide references" }
!if rp_wide_provider_exports+rp_wide_export_limit*16 > $10000 { !error "Library exports cross their REU bank" }
!ifndef rp_wide_metadata {
rp_wide_metadata: !fill 22,0
}
!if (rp_wide_metadata <= rp_image_buffer+$ff) & (rp_wide_metadata+21 >= rp_image_buffer) { !error "Wide symbols overlap image output" }

!zone rp_wide_find_module
rp_wide_find_module:
    lda #0
    sta .slot
    tax
.entry:
    lda .slot
    cmp rp_wide_count
    beq .missing
    ldy #0
.compare:
    lda rp_wide_module_names,x
    cmp rp_wide_query_module,y
    bne .next
    inx
    iny
    cpy #8
    bcc .compare
    ldx .slot
    clc
    rts
.next:
    inc .slot
    lda .slot
    asl
    asl
    asl
    tax
    jmp .entry
.missing:
    lda #rp_wide_err_symbol
    sec
    rts
.slot: !byte 0

!zone rp_wide_find_export
; rp_wide_query_slot selects a module. Return its offset and signature.
rp_wide_find_export:
    lda #0
    sta rp_wide_export_index
.entry:
    ldx rp_wide_query_slot
    lda rp_wide_export_index
    cmp rp_wide_export_counts,x
    bcs .missing
    jsr rp_wide_export_address
    ldy #12
    jsr rp_wide_metadata_read
    bcs .done
    ldx #7
.compare:
    lda rp_wide_metadata,x
    cmp rp_wide_query_symbol,x
    bne .next
    dex
    bpl .compare
    lda rp_wide_metadata+8
    sta rp_wide_symbol
    lda rp_wide_metadata+9
    sta rp_wide_symbol+1
    lda rp_wide_metadata+10
    sta rp_wide_export_signature
    lda rp_wide_metadata+11
    sta rp_wide_export_signature+1
    clc
.done:
    rts
.next:
    inc rp_wide_export_index
    bne .entry
.missing:
    lda #rp_wide_err_symbol
    sec
    rts

!zone rp_wide_save_export
rp_wide_save_export:
    lda #0
    ldx #0
; A/X holds the scalar descriptor. Zero denotes an untyped Assembly export.
rp_wide_save_typed_export:
    sta .signature
    stx .signature+1
    jsr rp_wide_find_export
    bcc .duplicate
    cmp #rp_wide_err_symbol
    bne .done
    ldx rp_wide_query_slot
    lda rp_wide_export_counts,x
    cmp #rp_wide_export_limit
    bcs .full
    jsr rp_wide_export_address
    ldx #7
-   lda rp_wide_query_symbol,x
    sta rp_wide_metadata,x
    dex
    bpl -
    lda rp_wide_symbol
    sta rp_wide_metadata+8
    lda rp_wide_symbol+1
    sta rp_wide_metadata+9
    lda .signature
    sta rp_wide_metadata+10
    lda .signature+1
    sta rp_wide_metadata+11
    ldy #12
    jsr rp_wide_metadata_write
    bcs .done
    ldx rp_wide_query_slot
    inc rp_wide_export_counts,x
.done:
    rts
.duplicate:
    lda #rp_wide_err_duplicate
    sec
    rts
.full:
    lda #rp_wide_err_slots
    sec
    rts
.signature: !word 0

; A selects a 16-byte export record within the module in X.
rp_wide_export_address:
    pha
    asl
    asl
    asl
    asl
    sta rp_wide_metadata_offset
    cpx #rp_wide_slots
    beq .provider
    txa
    asl
    clc
    adc #>rp_wide_export_base
    bne .page
.provider:
    lda #>rp_wide_provider_exports
.page:
    sta rp_wide_metadata_offset+1
    pla
    lsr
    lsr
    lsr
    lsr
    clc
    adc rp_wide_metadata_offset+1
    sta rp_wide_metadata_offset+1
    rts

; X is the source module and A is the relocation kind. The caller sets
; rp_wide_operand and the qualified target name, and for a typed call,
; rp_wide_reference_signature.
!zone rp_wide_save_reference
rp_wide_save_reference:
    ldy #0
    sty rp_wide_reference_signature
    sty rp_wide_reference_signature+1
rp_wide_save_typed_reference:
    ldy rp_wide_reference_count
    cpy #rp_wide_reference_limit
    bcs .full
    sta rp_wide_metadata+19
    stx rp_wide_metadata+16
    lda rp_wide_operand
    sta rp_wide_metadata+17
    lda rp_wide_operand+1
    sta rp_wide_metadata+18
    lda rp_wide_reference_signature
    sta rp_wide_metadata+20
    lda rp_wide_reference_signature+1
    sta rp_wide_metadata+21
    ldx #7
-   lda rp_wide_query_module,x
    sta rp_wide_metadata,x
    lda rp_wide_query_symbol,x
    sta rp_wide_metadata+8,x
    dex
    bpl -
    lda rp_wide_reference_count
    jsr rp_wide_reference_address
    ldy #22
    jsr rp_wide_metadata_write
    bcs .done
    inc rp_wide_reference_count
.done:
    rts
.full:
    lda #rp_wide_err_slots
    sec
    rts

rp_wide_reference_address:
    pha
    asl
    asl
    asl
    asl
    asl
    sta rp_wide_metadata_offset
    pla
    lsr
    lsr
    lsr
    clc
    adc #>rp_wide_reference_base
    sta rp_wide_metadata_offset+1
    rts

!zone rp_wide_bind_named
; Resolve every name before writing a patch. An unresolved project can
; accept more modules and retry without changing its staged code.
.success:
    lda #0
    plp
    clc
    rts
.failed:
    plp
    sec
    rts
rp_wide_bind_named:
    php
    cld
    lda rp_wide_count
    beq .success
    lda #0
    sta .writing
.start:
    lda #0
    sta .index
.entry:
    lda .index
    cmp rp_wide_reference_count
    bne +
    jmp .complete
+
    jsr rp_wide_reference_address
    ldy #22
    jsr rp_wide_metadata_read
    bcs .failed
    ldx #7
-   lda rp_wide_metadata,x
    sta rp_wide_query_module,x
    lda rp_wide_metadata+8,x
    sta rp_wide_query_symbol,x
    dex
    bpl -
    lda rp_wide_metadata+16
    sta .source
    lda rp_wide_metadata+17
    sta rp_wide_operand
    lda rp_wide_metadata+18
    sta rp_wide_operand+1
    lda rp_wide_metadata+19
    sta .kind
    lda rp_wide_metadata+20
    sta rp_wide_reference_signature
    lda rp_wide_metadata+21
    sta rp_wide_reference_signature+1
    jsr rp_wide_find_module
    bcs .failed
    stx rp_wide_query_slot
    jsr rp_wide_find_export
    bcs .failed
    lda .writing
    beq .check
    ldx .source
    ldy rp_wide_query_slot
    lda .kind
    jsr rp_wide_relocate_kind
    bcs .failed
.advance:
    inc .index
    jmp .entry
.check:
    lda rp_wide_reference_signature+1
    beq .advance
    ldx rp_wide_export_signature+1
    beq .advance
    cmp rp_wide_export_signature+1
    bne .mismatch
    lda rp_wide_reference_signature
    cmp rp_wide_export_signature
    beq .advance
.mismatch:
    lda #rp_wide_err_signature
    jmp .failed
.complete:
    lda .writing
    beq +
    jmp .success
+
    inc .writing
    jmp .start
.writing: !byte 0
.index: !byte 0
.source: !byte 0
.kind: !byte 0

rp_wide_metadata_read:
    lda #$91
    bne rp_wide_metadata_transfer
rp_wide_metadata_write:
    lda #$90
rp_wide_metadata_transfer:
    php
    sei
    pha
    sty rp_image_chunk
    lda rp_wide_metadata_offset
    sta $df04
    lda rp_wide_metadata_offset+1
    sta $df05
    lda rp_wide_bank
    sta $df06
    ldx #<rp_wide_metadata
    ldy #>rp_wide_metadata
    pla
    jsr rp_image_dma_at
    plp
    cmp #0
    beq .ok
    lda #rp_wide_err_dma
    sec
    rts
.ok:
    clc
    rts

rp_wide_reference_count: !byte 0
rp_wide_export_index: !byte 0
rp_wide_metadata_offset: !word 0
rp_wide_query_slot: !byte 0
rp_wide_query_module: !fill 8,0
rp_wide_query_symbol: !fill 8,0
rp_wide_reference_signature: !word 0
rp_wide_export_signature: !word 0
rp_wide_module_names: !fill rp_wide_total_slots*8,0
rp_wide_export_counts: !fill rp_wide_total_slots,0
rp_wide_name_data_end:
