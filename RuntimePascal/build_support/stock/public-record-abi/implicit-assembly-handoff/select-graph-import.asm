; Builds with signed calls mount the full lookup after Parse returns.
!zone asm_select_import_marker
asm_select_import_marker:
    tax
    lda asm_signed_active
    bne .signed
    txa
    rts
.signed:
    jmp asm_signed_lookup
