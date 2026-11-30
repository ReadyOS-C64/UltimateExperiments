; The parser takes masks of published slots and provider namespaces.
; Only emitted calls create import records.
!zone parse_uses
parse_uses:
    lda #0
    sta used_units
    sta used_providers
    +try_kw key_uses
    bcs .done
.next:
    jsr name
    lda aux
    pha
    lda aux+1
    pha
    lda #<ident
    sta aux
    lda #>ident
    sta aux+1
    jsr provider_namespace
    bcc .provider
    jsr find_module
    bcs .restore
    ldx found_slot
    lda slot_bits,x
    ora used_units
    sta used_units
    bcc .restore
.provider:
    lda slot_bits,x
    ora used_providers
    sta used_providers
.restore:
    pla
    sta aux+1
    pla
    sta aux
    bcs .missing
    jsr peek
    cmp #','
    bne .end
    jsr bump
    jmp .next
.end:
    +punctuation ';'
.done:
    rts
.missing:
    lda #err_used_unit
    bne abort_used_name

!zone lookup_used_routine
lookup_used_routine:
    +search_used_routines 0

abort_used_name:
    pha
    lda name_source
    sta cursor
    lda name_source+1
    ora #>source
    sta source_read+2
    pla
    jmp abort
