; Stage checked nominal roots independently of the live extern table.
!zone qualify_assembly_graph
stage_signed_gates:
    lda #max_imports*8
    sta asm_implicit_floor
    lda asm_external_gate_count
    sta asm_signed_active
    beq .done
    ldx #asm_external_gate_limit-1
    lda #0
-   sta asm_signed_valid,x
    dex
    bpl -
    ldx #0
.next:
    cpx asm_external_gate_count
    bcc .import
.done:
    clc
    rts
.import:
    stx .site+1
.site:
    ldx #0
    lda asm_external_gates,x
    !if hosted = 0 {
        ora #1                    ; mark the native publisher snapshot
    }
    sta qualified_import_gate
    jsr compile_gate_descriptor
    sta qualified_import_wire
    stx qualified_import_wire+1
    jsr .key
!if hosted {
    jsr qualified_tool_ram
} else {
    lda #>schema_qualifier_reu
    sta schema_backing_page
    lda #>schema_qualifier_ram
    sta schema_swap_ram
    sta schema_jump_page
    lda #schema_qualifier_pages
    sta schema_swap_pages
    ldy #<schema_qualifier_ram
    jsr invoke_schema_tool
    php
    pha
    lda #>schema_tool_ram
    sta schema_swap_ram
    sta schema_jump_page
    lda #>schema_tool_reu
    sta schema_backing_page
    lda #schema_loan_pages
    sta schema_swap_pages
    pla
    plp
}
    bcs .error
    lda header_record_low
    jsr qualify_assembly_roots
    pha
    lda header_record_high
    jsr qualify_assembly_roots
    pha
    lda qualified_import_gate
    lsr
    lsr
    tax
    dex
    pla
    sta asm_signed_roots_high,x
    pla
    sta asm_signed_roots_low,x
    inc asm_signed_valid,x
    lda #0
    sta qualified_import_gate
    ldx .site+1
    inx
    jmp .next
.error:
!if hosted {
    sec
    rts
native_failed_gate = .site+1
} else {
    pha
    lda #0
    sta qualified_import_gate
    ldx .site+1
    lda asm_external_site_low,x
    sta macro_line_start
    lda asm_external_site_high,x
    eor #>source
    sta macro_line_start+1
    pla
    jmp macro_fail
}

; Recreate the normalized key directly from its slot and export ordinal.
!if max_exports <> 4 { !error "gate key uses a two-bit export ordinal" }
!if >module_names <> >(module_names+8*max_modules-1) { !error "gate key requires module names in one page" }
.key:
    lda qualified_import_gate
    lsr
    lsr
    sec
    sbc #1
    pha
    and #3
    sta .ordinal+1
    asl
    asl
    asl
.ordinal:
    adc #0
    tay
    pla
    lsr
    lsr
    tax
    jsr export_addresses
    txa
    asl
    asl
    asl
    adc #<module_names
    sta .module+1
    ldx #0
.copy:
    jsr read_registry
    sta ident,x
.module:
    lda module_names,x
    sta import_name,x
    iny
    inx
    cpx #8
    bcc .copy
    rts

; Local aliases of a canonical import share its exact field-row range.
!zone qualify_assembly_roots
qualify_assembly_roots:
    pha
    and #15
    jsr .one
    sta .low+1
    pla
    lsr
    lsr
    lsr
    lsr
    jsr .one
    asl
    asl
    asl
    asl
.low:
    ora #0
    rts
.one:
    pha
    asl
    asl
    tax
    lda declaration_shapes,x
    sta .begin+1
    lda declaration_shapes+1,x
    sta .end+1
    ldx #0
    ldy #0
.next:
    cpx declaration_count
    bcs .original
    lda declaration_types,x
    cmp #var_record|type_byte
    bne .advance
    lda declaration_shapes,y
.begin:
    cmp #0
    bne .advance
    lda declaration_shapes+1,y
.end:
    cmp #0
    bne .advance
    pla
    txa
    rts
.advance:
    iny
    iny
    iny
    iny
    inx
    bne .next
.original:
    pla
    rts
