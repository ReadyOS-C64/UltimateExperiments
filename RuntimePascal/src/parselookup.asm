!zone named_kind
named_kind:
    jsr try_builtin_scalar
    bcc .done
named_alias_kind:
    ; Restore the declared name after reading the type using the
    ; scanner's shared identifier buffer.
    ldx #7
-   lda ident,x
    pha
    dex
    bpl -
    jsr name
    jsr lookup_named_declaration
    bcs .unknown
    lda declaration_types,x
    asl
    beq .unknown
    ror
    jsr read_alias_shape
    tay
    ldx #0
-   pla
    sta ident,x
    inx
    cpx #8
    bne -
    tya
.done:
    rts
.unknown:
    jmp syntax_at_name
try_builtin_scalar:
    +try_kw key_boolean
    bcc .boolean
    +try_kw key_byte
    bcc .byte
    +try_kw key_char
    bcc .byte
    +try_kw key_word
    bcc .word
    +try_kw key_integer
    bcc .word
    rts
.boolean:
    lda #type_boolean
    rts
.byte:
    lda #type_byte
    rts
.word:
    lda #type_word
    rts

; Claim the key page only when a declaration has an external target.
name_external_variable_target:
    lda #>variable_imports
    ldy #>(variable_imports+$200)
    jsr park_execution_range
    jmp name

!zone parser_is_letter
is_letter:
    cmp #'z'+1
    bcs .no
    cmp #'a'
    rts
.no:
    clc
    rts

; Read a qualified routine's signature from the live library. This has
; no provider activation or publication side effects. Preserve KERNAL ZP.
!zone qualified_signature
qualified_signature:
    lda aux
    pha
    lda aux+1
    pha
    lda #<import_name
    sta aux
    lda #>import_name
    sta aux+1
    jsr lookup_provider_name
    bcc .restore
    cmp #import_unit_missing
    bne .restore
    jsr find_module
    bcs .restore
    ldx found_slot
    jsr lookup_export_name
.restore:
    tax
    pla
    sta aux+1
    pla
    sta aux
    txa
    rts
