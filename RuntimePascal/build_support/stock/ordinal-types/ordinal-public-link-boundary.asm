; Capture the checked appendix after the existing typed loan returns.
; The surrounding Link coordinator owns its RAM for the whole call.
!zone public_validate_typed
public_validate_typed:
    lda #0
    sta loaned_public_admitted
    jsr native_validate_typed
    bcs .return
    lda public_pending_admitted
    sta loaned_public_admitted
    ldx #1
-   lda public_pending_offset,x
    sta loaned_public_offset,x
    lda public_pending_size,x
    sta loaned_public_size,x
    dex
    bpl -
    clc
.return:
    rts

loaned_public_offset: !word 0
loaned_public_size: !word 0
loaned_public_admitted: !byte 0
