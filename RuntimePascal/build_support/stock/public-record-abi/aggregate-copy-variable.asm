; Only a bare storage name can supply the ordinary endpoint of a
; Record-field copy. An ordinary destination must have a bare name.
; The enclosing statement parser checks the delimiter after the RHS.
!zone select_ordinary_field_endpoint
select_ordinary_field_endpoint:
    jsr peek
    ldx copy_side
    beq .destination
    cmp #'['
    bne .lookup
.miss:
    lda #0
    sec
    rts
.destination:
    cmp #':'
    bne .miss
.lookup:
    jsr lookup_parameter
    bcc .miss
    jsr lookup_routine_local
    bcc .local
    jsr lookup_unit_variable
    bcs .miss
    jsr read_owned_fixed_array_kind
    ldy #record_copy_ordinary_unit
    bne .shape
.local:
    jsr read_frame_fixed_array_kind
    ldy #record_copy_ordinary_frame
    cmp #var_array|type_word
    bne .shape
    ldy #record_copy_ordinary_word_frame
.shape:
    stx .owner+1
    ldx copy_side
    pha
    tya
    sta copy_kind,x
    jsr capture_record_copy_origin
    lda array_span
    ldy array_span+1
    beq .bound
    lda #$ff
.bound:
    sta copy_bound,x
    pla
    cmp #var_array|var_string|type_byte
    bne .array
    lda #record_schema_field_string
    bne .stage
.array:
    !if (var_array|type_byte) <> record_schema_field_byte_array {
        !error "Byte-array field and declaration kinds diverged"
    }
    cmp #record_schema_field_byte_array
    beq .stage
    cmp #var_array|type_word
    bne .miss
    lda copy_bound,x
    asl
    bcc +
    lda #$fe                    ; an oversized array cannot match a field
+   ora #1
    sta copy_bound,x
    lda #record_schema_field_word_array
.stage:
    sta copy_field_kind,x
.owner:
    lda #0
    sta copy_owner,x
    lda #0
    sta copy_offset,x
    clc
    rts
