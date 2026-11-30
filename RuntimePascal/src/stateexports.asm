; Resident helpers called from the parser and emitter overlays.
; Intern the getter key or temporarily encode its setter variant.
!zone emit_external_variable
emit_external_variable:
    pha
    lda emitted_variable
    lsr
    tax
    lda variable_source_lo,x
    sta pending_import_source
    lda variable_source_hi,x
    sta pending_import_source+1
    txa
    jsr variable_key_offset
    sty .cursor
    ldy #0
-   lda variable_imports,x
    sta external_state_key,y
    inx
    iny
    cpy #17
    bne -
    ldy .cursor
    ldx variable_saved_x
    pla
emit_external_state_key:
    jsr intern_state_key
    pha
    lda #$20
    jsr put
    pla
    jsr record_operand
    lda #0
    jmp put_word

; The caller supplies an encoded getter key. Convert the working copy
; to its matching setter when A is nonzero. Both frontends intern it.
intern_state_key:
    cmp #0
    beq .getter
    jsr use_procedures
    lda external_state_key+9
    ora #$80
    sta external_state_key+9
    lda external_state_key+16
    cmp #type_boolean
    beq .boolean
    cmp #type_word
    bne +
    lda external_state_key+10
    ora #$80
    sta external_state_key+10
+   lda #type_procedure|4
    bne .signature
.boolean:
    lda #signature_boolean_setter
.signature:
    sta external_state_key+16
.getter:
    lda #<external_state_key
    sta import_read+1
    lda #>external_state_key
    sta import_read+2
    jmp intern_key
.cursor: !byte 0
external_state_key: !fill 17,0

emit_state_export:
    bmi .setter
    sec
    sbc #1
    jmp load_variable_id
.setter:
    and #$7f
    pha
    tax
    dex
    lda var_kinds,x
    and #signature_type_mask
    sta emit_type
    lda #0
    sta argument_stack
    jsr load_parameter
    pla
    jmp store_variable

; A is the variable ID, X receives its 17-byte key offset.
variable_key_offset:
    sta key_index
    asl
    asl
    asl
    asl
    adc key_index
    tax
    rts

; Reserve the adjacent reader/writer entries. Encoded names never collide
; with source identifiers. The setter signature distinguishes Boolean
; storage from byte storage, while the key still encodes word width.
!zone declare_state_exports
declare_state_exports:
    lda declared_type
    jsr variable_type_from_kind
    sta declared_type
    lda ident
    ora #$80
    sta ident
    jsr lookup_export
    jsr add_export
    jsr .body
    lda ident+1
    ora #$80
    sta ident+1
    lda declared_type
    cmp #type_boolean
    beq .boolean
    cmp #type_word
    bne +
    lda ident+2
    ora #$80
    sta ident+2
+   lda #type_procedure|4
    bne .signature
.boolean:
    lda #signature_boolean_setter
.signature:
    sta declared_type
    jsr lookup_export
    jsr add_export
    jsr .body
    lda state_bodies,x
    ora #state_setter
    sta state_bodies,x
    rts
.body:
    lda declared_type
    sta body_types,x
    lda var_count
    sta state_bodies,x
    lda term_count
    sta body_start,x
    sta body_end,x
    rts

key_index: !byte 0

!zone declare_variable
declare_variable:
    lda var_count
    sta variable_first
.name:
    jsr name
    jsr lookup_named_declaration
    bcc .duplicate
    jsr lookup_export
    bcc .duplicate
    jsr lookup_variable
    bcs .available
.duplicate:
    jmp syntax
.available:
    ldx var_count
    cpx #max_vars
    bcc +
    jmp limit
+
    txa
    asl
    asl
    asl
    tay
    ldx #0
-   lda ident,x
    sta var_names,y
    iny
    inx
    cpx #8
    bne -
    inc var_count
    inc declared_var_count
    jsr peek
    cmp #','
    bne .type
    jsr bump
    jmp .name
.type:
    +punctuation ':'
    lda #0
    sta variable_storage
    +try_kw key_reu
    bcs +
    lda #var_reu
    sta variable_storage
+   jsr read_inline_aggregate
    bcc .aggregate
    jsr pointer_or_scalar_type
    cmp #var_array
    bcc .scalar
.aggregate:
    jmp declare_named_aggregate
.scalar:
    sta declared_type
    sta variable_group_type
    jsr parse_initializer
    +punctuation ';'
    lda var_count
    sta variable_end
    lda variable_first
    sta var_count
.commit:
    lda variable_group_type
    sta declared_type
    ora variable_storage
    ldx var_count
    sta var_kinds,x
    lda variable_initialized
    beq +
    jsr store_initializer
+
    inc var_count
    lda public_variable
    beq .next
    lda var_count
    sec
    sbc #1
    asl
    asl
    asl
    tay
    ldx #0
-   lda var_names,y
    sta ident,x
    iny
    inx
    cpx #8
    bne -
    jsr declare_state_exports
.next:
    lda var_count
    cmp variable_end
    bne .commit
    lda public_variable
    bne .done
    +try_kw key_external
    bcs .done
    lda variable_storage
    ora variable_initialized
    bne .bad
    lda variable_group_type
    and #var_pointer
    bne .bad
    lda variable_first
    clc
    adc #1
    cmp var_count
    bne .bad
    jsr name_external_variable_target
    ldx var_count
    dex
    lda name_source
    sta variable_source_lo,x
    lda name_source+1
    sta variable_source_hi,x
    jsr qualified_tail
    ldx var_count
    dex
    lda var_kinds,x
    ora #var_external
    sta var_kinds,x
    txa
    jsr variable_key_offset
    lda declared_type
    jsr variable_type_from_kind
    jsr write_variable_key
    +punctuation ';'
.done:
    rts
.bad:
    jmp syntax

; Copy the qualified name and encode the getter. A is the width and X
; the key offset. Callers retain the Pascal spelling in parser scratch.
!zone write_variable_key
write_variable_key:
    pha
    ldy #0
-   lda import_name,y
    sta variable_imports,x
    inx
    iny
    cpy #16
    bne -
    lda variable_imports-8,x
    ora #$80
    sta variable_imports-8,x
    pla
    sta variable_imports,x
    rts

; Lookup the encoded getter without binding or activating the DLL.
!zone qualified_variable_type
qualified_variable_type:
    lda ident
    ora #$80
    sta ident
    jsr qualified_signature
    pha
    lda ident
    and #$7f
    sta ident
    pla
    rts

; Find or allocate an external variable ID for a direct reference.
; A is the scalar type. Keep these IDs out of unqualified lookup.
!zone qualified_variable_id
qualified_variable_id:
    sta direct_variable_type
    lda #0
    sta direct_variable_index
.next:
    ldx direct_variable_index
    cpx var_count
    beq .allocate
    lda var_kinds,x
    and #var_external
    beq .skip
    lda var_kinds,x
    jsr variable_type_from_kind
    cmp direct_variable_type
    bne .skip
    txa
    jsr variable_key_offset
    ldy #0
.compare:
    lda variable_imports,x
    cpy #8
    bne +
    and #$7f
+   cmp import_name,y
    bne .skip
    inx
    iny
    cpy #16
    bne .compare
    ldx direct_variable_index
    rts
.skip:
    inc direct_variable_index
    bne .next
.allocate:
    cpx #max_vars
    bcc +
    jmp limit
+   lda direct_variable_type
    cmp #type_boolean
    bne +
    lda #(var_boolean|type_byte)
+
    ora #var_external
    sta var_kinds,x
    lda name_source
    sta variable_source_lo,x
    lda name_source+1
    sta variable_source_hi,x
    txa
    jsr variable_key_offset
    lda direct_variable_type
    jsr write_variable_key
    ldx var_count
    inc var_count
    rts

direct_variable_type: !byte 0
direct_variable_index: !byte 0

; Parse an optional scalar value after the type. Clear the initializer
; images on their first use.
!zone parse_initializer
parse_initializer:
    lda #0
    sta variable_initialized
    jsr peek
    cmp #'='
    bne .done
    jsr bump
    lda declared_type
    and #var_pointer
    bne .pointer
    lda declared_type
    cmp #(var_boolean|type_byte)
    bne +
    jsr try_boolean_constant
    bcs .bad
    sta value
    lda #0
    sta value+1
    beq .initialized
+
    sta literal_type
    jsr parse_scalar_value
.initialized:
    inc variable_initialized
.done:
    rts
.pointer:
    +kw key_nil
    lda #0
    sta value
    sta value+1
    beq .initialized
.bad:
    jmp syntax

!zone store_initializer
store_initializer:
    lda value
    ora value+1
    beq .done
    ldx has_initializer
    bne .count
    jsr clear_initial_work
.count:
    inc has_initializer
    lda var_count
    asl
    tax
    lda variable_storage
    beq .near
    txa
    clc
    adc #state_width
    tax
.near:
    lda value
    sta initial_work,x
    lda value+1
    sta initial_work+1,x
.done:
    rts

variable_initialized: !byte 0

; X is the variable ID and A the scalar type on match.
variable_type_from_kind:
    and #(signature_type_mask|var_boolean)
    cmp #(var_boolean|type_byte)
    bne +
    lda #type_boolean
+
    rts

; Check before pushing a frame. Carry set permits allocation.
!zone check_routine_stack
check_routine_stack:
    tsx
    cpx #$50
    bcs .done
    lda #err_stack
    jsr runtime_value_error
    clc
.done:
    rts


public_variable: !byte 0
variable_storage: !byte 0
