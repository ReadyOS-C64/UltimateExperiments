; The aggregate descriptor holds two field-table boundaries and the
; last byte offset. The field table exists only while Parse is active.
record_field_size = 9
record_field_bytes = 16*record_field_size
!if record_names+record_field_bytes > term_low { !error "record fields overlap expression terms" }

!zone read_record_type
read_record_type:
    lda record_field_count
    sta array_lower
    sta array_lower+1
    lda #0
    sta array_span
    sta array_span+1
.group:
    lda record_field_count
    sta record_group_start
.field:
    jsr name
    ldx array_lower
    jsr find_record_field
    bcc .duplicate
    ldx record_field_count
    cpx #record_field_bytes
    beq .limit
    ldy #7
-   lda ident,y
    sta record_names,x
    inx
    dey
    bpl -
    inx
    stx record_field_count
    stx array_lower+1
    jsr peek
    cmp #','
    bne .type
    jsr bump
    jmp .field
.type:
    +punctuation ':'
    jsr scalar_type
    jsr layout_record_fields
    +try_kw key_end
    bcc .done
    +punctuation ';'
    +try_kw key_end
    bcs .group
.done:
    dec array_span
    lda #var_record|type_byte
    rts
.duplicate:
    jmp syntax_at_name
.limit:
    jmp limit
