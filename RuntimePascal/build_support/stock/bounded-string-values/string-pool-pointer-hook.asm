; Installed as the last checked stream of the optional pool packet.
; The ordinary frame worker restores its original error jump when mounted.
    lda #>string_character_buffer
    cmp string_concat_limit
    beq .invalid
    tya
    jmp string_pool_dereference
.invalid:
    jmp invalid_pointer
