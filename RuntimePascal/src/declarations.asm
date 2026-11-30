; Private scalar constants exist only while the parser is active.
!zone declare_constants
declare_constants:
.next:
    jsr declare_constant
    jsr declaration_separator
    cmp #':'
    beq .next
    cmp #'='
    beq .next
    rts

!zone declare_constant
declare_constant:
    jsr begin_named_declaration
    jsr peek
    cmp #':'
    bne .untyped
    jsr bump
    jsr scalar_kind
    bne .type
.untyped:
    lda #0
.type:
    sta literal_type
    +punctuation '='
    jsr parse_declared_constant
    lda declaration_count
    asl
    tax
    lda value
    sta constant_values,x
    lda value+1
    sta constant_values+1,x
    tya
finish_named_declaration:
    ldx declaration_count
    sta declaration_types,x
    inc declaration_count
    +punctuation ';'
    rts

!zone declare_types
declare_types:
.next:
    jsr begin_type_declaration
    +punctuation '='
    jsr read_type_declaration
    jsr finish_named_declaration
    jsr declaration_separator
    cmp #'='
    beq .next
    rts

!zone begin_named_declaration
begin_named_declaration:
    jsr name
    jsr lookup_named_declaration
    bcc .duplicate
    jsr lookup_variable
    bcc .duplicate
    jsr lookup_routine
    bcc .duplicate
    lda declaration_count
    cmp #max_named_declarations
    bcc +
    jmp limit
+   asl
    asl
    asl
    tay
    ldx #0
-   lda ident,x
    sta declaration_names,y
    iny
    inx
    cpx #8
    bne -
    rts
.duplicate:
    jmp syntax_at_name

; Interface variables own storage. Implementation declarations may alias it.
!zone declare_variables
declare_variables:
    sta public_variable
.next:
    jsr declare_variable
    jsr declaration_separator
    cmp #':'
    beq .continue
    cmp #','
    beq .continue
    rts
.continue:
    lda cursor
    sta interface_offset
    lda source_read+2
    eor #>source
    sta interface_offset+1
    jmp .next

; Look past a possible name for the punctuation that introduces another
; declaration. Keywords can be longer than names. Leave the cursor on
; the first token after the previous declaration.
!zone declaration_separator
declaration_separator:
    jsr peek
    ora #$20
    jsr is_letter
    bcc .no_name
    lda cursor
    pha
    lda source_read+2
    pha
.scan:
    jsr bump
    jsr read_char
    cmp #'0'
    bcc .end_name
    cmp #'_'
    beq .scan
    ora #$20
    jsr is_name
    bcs .scan
.end_name:
    jsr peek
    tay
    pla
    sta source_read+2
    pla
    sta cursor
    tya
    rts
.no_name:
    lda #0
    rts
