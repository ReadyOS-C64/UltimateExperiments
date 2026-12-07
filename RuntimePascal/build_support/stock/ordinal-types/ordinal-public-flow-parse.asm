; Inspect one nominal flow operand. Recursive calls are left to the
; native Parse worker after the checked scope returns.
!zone classify_extended_ordinal_flow
classify_extended_ordinal_flow:
    lda #0
    sta ordinal_public_nominal_actual
    jsr peek
    ora #$20
    jsr is_letter
    bcc .ordinary
    lda cursor
    pha
    lda source_read+2
    pha
    jsr name
    jsr peek
    cmp #'.'
    bne .alias
    jsr qualified_tail
    jsr peek
    cmp #'('
    beq .result
    jsr append_qualified_ordinal_member
    pla
    pla
    lda #1
    clc
    rts
.result:
    jsr find_ordinal_export
    bcs .invalid
    jsr ordinal_compiler_public_marker
    bcs .invalid
.check_result:
    pha
    jsr invoke_ordinal_qualification
    bcs .error
    ldy ordinal_import_row+3
    beq .invalid
    lda ordinal_buffer-1,y
    beq .invalid
    cmp ordinal_assignment_owner
    bne .invalid
    pla
    sta ordinal_public_nominal_result
    ldx #2
    bne .rewind
.alias:
    cmp #'('
    bne .rewind_ordinary
    jsr lookup_external
    bcs .rewind_ordinary
    lda lookup_index
    jsr read_visible_ordinal_alias
    bcs .error
    cmp #4
    bcs .check_result
.rewind_ordinary:
    ldx #0
.rewind:
    pla
    sta source_read+2
    pla
    sta cursor
    txa
    clc
    rts
.ordinary:
    lda #0
    clc
    rts
.invalid:
    jmp syntax_at_name
.error:
    jmp abort

; The ordinary registry reader needs both name lanes at aux. This
; omits Record shape promotion, which does not apply to ordinal results.
!zone find_ordinal_export
find_ordinal_export:
    lda aux
    pha
    lda aux+1
    pha
    lda #<import_name
    sta aux
    lda #>import_name
    sta aux+1
    jsr find_module
    bcs .restore
    ldx found_slot
    jsr lookup_compile_export
.restore:
    tax
    pla
    sta aux+1
    pla
    sta aux
    txa
    rts
