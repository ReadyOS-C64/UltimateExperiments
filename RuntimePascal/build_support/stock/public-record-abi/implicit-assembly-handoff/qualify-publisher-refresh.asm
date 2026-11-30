; Include types materialized after Parse in the publisher's snapshot.
!zone refresh_graph_schema_rows
refresh_graph_schema_rows:
    lda record_import_declaration_floor
    sta publisher_declaration_floor
    ldx #schema_declaration_bytes-1
.declarations:
    lda declaration_names,x
    sta schema_declarations,x
    dex
    cpx #$ff
    bne .declarations
    ldx #record_field_bytes-1
.fields:
    lda record_names,x
    sta schema_fields,x
    dex
    cpx #$ff
    bne .fields
    rts
