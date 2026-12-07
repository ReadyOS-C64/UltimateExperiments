; A failed ordinal lookup gives the ordinary type reader the original
; source position. The compact caller still owns the identifier save.
!zone probe_qualified_ordinal_type
probe_qualified_ordinal_type:
    jsr peek
    cmp #'.'
    beq .qualified
.bare_name:
    sec
    rts
.qualified:
    jsr bump
    jsr peek
    cmp #'.'
    beq .bare_name
    jsr qualified_tail_after_dot
    jsr find_ordinal_provider
    bcs .ordinary
    txa
    ora #$90
    jsr invoke_ordinal_qualification
    bcs .failed
    cmp #0
    beq .ordinary
    sta ordinal_decl_root
    lda #ordinal_alias_byte
    clc
    rts
.ordinary:
    jsr rewind_name
    lda #0
    clc
    rts
.failed:
    jmp abort

!zone find_ordinal_provider
find_ordinal_provider:
    lda aux
    pha
    lda aux+1
    pha
    lda #<import_name
    sta aux
    lda #>import_name
    sta aux+1
    jsr find_module
    pla
    sta aux+1
    pla
    sta aux
    ldx found_slot
    rts

; The native compact scanner hides I/O. Reopen it for the scoped REU
; transfer while keeping KERNAL RAM mapped on both host profiles.
!zone invoke_ordinal_qualification
invoke_ordinal_qualification:
    tay
    lda $01
    pha
    and #$fd
    ora #$05
    sta $01
    tya
!ifdef ordinal_public_parse_extension_enabled {
    jsr qualify_public_ordinal
} else {
    ldx #2
    jsr ordinal_compiler_scoped
}
    tax
    pla
    sta $01
    txa
    rts
