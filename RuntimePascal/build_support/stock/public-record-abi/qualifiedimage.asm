; Qualified type lookup uses the canonical REU copy of a live DLL.
!source "qualifier-layout.sym"

record_schema_zp = $02
record_annex_zp = record_schema_zp+12
qualified_zp_bytes = 20
!if hosted {
    !ifdef object_record_signature {
        record_schema_work = $7a74
        record_import_owners = $7b54
        qualified_saved_zp = $7b2b
    } else {
        record_schema_work = $79e0
        record_import_owners = $7ab8
        qualified_saved_zp = $7a93
    }
    record_materialize_work = record_schema_work+$88
} else {
    qualified_tool_ram = schema_tool_ram
    qualified_object = object
    record_schema_work = $7c80
    record_materialize_work = $7d40
    record_import_owners = $7e00
    qualified_saved_zp = $7d70
}
record_annex_work = record_schema_work+$88
!ifdef object_record_signature {
    record_signature_annex = 1
    signature_layout_max_roots = 16
    signature_layout_root_count = record_import_owners+max_named_declarations*8
    signature_layout_next_anonymous = signature_layout_root_count+1
    signature_layout_roots_lo = signature_layout_next_anonymous+1
    signature_layout_roots_hi = signature_layout_roots_lo+signature_layout_max_roots
}
qualified_saved_aux = qualified_saved_zp+qualified_zp_bytes
record_annex_name = qualified_saved_aux+2
record_import_local_declarations = record_annex_name+2
qualified_directory_size = record_import_local_declarations+1
qualified_end = qualified_directory_size+2
qualified_slot = qualified_end+2
qualified_cache_state = qualified_slot+1

record_schema_parse_count = declaration_count
record_schema_parse_field_extent = record_field_count
record_schema_parse_types = declaration_types
record_schema_parse_shapes = declaration_shapes
record_schema_parse_names = declaration_names
record_schema_parse_fields = record_names
record_schema_parse_kind = var_record|type_byte
record_schema_skip_compare = 1

* = qualified_tool_ram
    jmp import_qualified_record
!source "src/schema.asm"
!source "src/annex.asm"
!source "src/lookup.asm"
!source "src/materialize.asm"

!zone import_qualified_record
import_qualified_record:
    ldx #qualified_zp_bytes-1
.save:
    lda record_schema_zp,x
    sta qualified_saved_zp,x
    dex
    bpl .save
    lda aux
    sta qualified_saved_aux
    lda aux+1
    sta qualified_saved_aux+1
    lda pending_slot
    sta qualified_cache_state
    lda pending_extension
    sta qualified_cache_state+1
    lda object_code_page
    sta qualified_cache_state+2
    lda checksum
    sta qualified_cache_state+3
    lda checksum+1
    sta qualified_cache_state+4
    lda #$90
    jsr transfer_qualified_candidate
    jsr fetch_qualified_schema
    php
    pha
    txa
    pha
    lda #$91
    jsr transfer_qualified_candidate
    lda qualified_cache_state
    sta pending_slot
    lda qualified_cache_state+1
    sta pending_extension
    lda qualified_cache_state+2
    sta object_code_page
    lda qualified_cache_state+3
    sta checksum
    lda qualified_cache_state+4
    sta checksum+1
    lda qualified_saved_aux
    sta aux
    lda qualified_saved_aux+1
    sta aux+1
    ldx #qualified_zp_bytes-1
.restore:
    lda qualified_saved_zp,x
    sta record_schema_zp,x
    dex
    bpl .restore
    pla
    tax
    pla
    plp
    rts

transfer_qualified_candidate:
    pha
!if hosted {
    lda #>meta
    sta dma_c64+1
    lda #>qualified_candidate_reu
    ldy #1
    jsr prepare_snapshot_pages
} else {
        lda #>schema_import_meta_reu
        jsr source_reu_setup
        inc dma_reu+2
        lda #>meta
        sta dma_c64+1
        lda #3
        sta dma_len+1
}
    pla
    jmp dma

!zone fetch_qualified_schema
fetch_qualified_schema:
    lda #<import_name
    sta aux
    lda #>import_name
    sta aux+1
    jsr find_module
    bcs .missing
    ldx found_slot
    stx qualified_slot
    stx pending_slot
!if hosted {
    lda #>qualified_object
    jsr fetch_cached_at
} else {
    jsr fetch_cached_object
}
    bcs .damaged
    ldx qualified_slot
    lda checksum
    cmp module_sum,x
    bne .damaged
    lda checksum+1
    cmp module_sum_hi,x
    bne .damaged
    ldx #7
.name:
    lda m_unit,x
    cmp import_name,x
    bne .damaged
    dex
    bpl .name
    lda magic+2
    cmp #object_record_annex
    bcc .missing
    cmp #object_typed_end
    bcc .extent
.missing:
    lda #err_syntax
    sec
    rts
.damaged:
    lda #err_cache
    sec
    rts
.extent:
!ifdef object_record_signature {
    cmp #object_record_signature
    lda #0
    rol
    sta record_annex_signed
    lda #>qualified_object
    sta record_annex_code_page
    lda magic+2
}
!ifdef object_record_forwarded {
    cmp #object_record_forwarded
    lda #0
    rol
    sta record_annex_forwarded
    lda magic+2
}
    ; Remove the checked initializer extent and the directory size word.
    and #1
    eor #1
    tax
    lda array_init_high
    cmp #4
    bcs .missing
    lsr
    sta qualified_end+1
    lda m_size
    sec
    sbc array_init_length
    tay
    txa
    sbc qualified_end+1
    bcc .missing
    tax
    tya
    sec
    sbc #2
    sta qualified_end
    sta record_schema_source
    txa
    sbc #0
    bcc .missing
    sta qualified_end+1
    clc
    adc #>qualified_object
    sta record_schema_source+1
    ldy #0
    lda (record_schema_source),y
    sta qualified_directory_size
    iny
    lda (record_schema_source),y
    sta qualified_directory_size+1
    lda qualified_end
    sec
    sbc qualified_directory_size
    sta record_annex_source
    lda qualified_end+1
    sbc qualified_directory_size+1
    bcc .missing
    clc
    adc #>qualified_object
    sta record_annex_source+1
    lda #<m_unit
    sta record_schema_other
    lda #>m_unit
    sta record_schema_other+1
    lda #<ident
    sta record_annex_name
    lda #>ident
    sta record_annex_name+1
    lda qualified_directory_size
    ldx qualified_directory_size+1
    jsr lookup_record_annex
    bcc .layout
    cmp #record_lookup_missing
!ifdef object_record_forwarded {
    beq +
    jmp .damaged
+   
} else {
    bne .damaged
}
    jmp .missing
.layout:
    ; Preserve the name of a type whose declaration is in progress.
    pha
    lda declaration_count
    clc
    adc qualified_declaration_open
    sta record_import_local_declarations
    pla
    jsr materialize_record_schema
    bcc .found
    cmp #record_materialize_limit
    beq +
    jmp .missing
+
    lda #err_limit
    sec
    rts
.found:
    rts

!if * > record_schema_work { !error "qualified record code overlaps scratch" }
!if record_materialize_work_end > qualified_saved_zp { !error "materializer overlaps compiler state" }
!if hosted {
    !if record_import_owners+max_named_declarations*8 > qualified_object { !error "record owners overlap the fetched object" }
} else {
    !if record_import_owners+max_named_declarations*8 > schema_tool_ram+schema_qualifier_pages*$100 { !error "record owners exceed the Parse loan" }
}
!ifdef object_record_signature {
    !if hosted {
        !if signature_layout_roots_hi+signature_layout_max_roots > qualified_object { !error "qualified signature roots overlap the fetched object" }
    } else {
        !if signature_layout_roots_hi+signature_layout_max_roots > qualified_tool_ram+$b00 { !error "qualified signature roots exceed the loan" }
    }
}
