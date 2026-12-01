; Scalar veneers for exported Runtime Pascal apps. Parameters occupy one
; word each and the caller removes them. Error codes return with X = 1.
!source "applib/rp_reu.asm"

!if rp_app_hosted = 0 {
rp_reu_tail_fetch:
rp_reu_tail_stash:
    lda #rp_reu_bad_context
    sec
    rts
}

!zone rp_reu_pascal
rp_reu_acquire:
    tsx
    lda $0103,x
    bne .bad_slot
    lda $0104,x
    jsr rp_reu_claim
    jmp .pack_status

rp_reu_drop:
    tsx
    lda $0103,x
    bne .bad_slot
    lda $0104,x
    jsr rp_reu_release
    jmp .pack_status

rp_reu_get_byte:
    tsx
    lda $0105,x
    bne .bad_slot
    lda $0106,x
    pha
    lda $0104,x
    ldy $0103,x
    jsr .setup
    pla
    jsr rp_reu_fetch
    bcs .pack_status
    lda .value
    ldx #0
    rts

rp_reu_put_byte:
    tsx
    lda $0107,x
    bne .bad_slot
    lda $0103,x
    bne .bad_value
    lda $0104,x
    sta .value
    lda $0108,x
    pha
    lda $0106,x
    ldy $0105,x
    jsr .setup
    pla
    jsr rp_reu_stash
.pack_status:
    ldx #0
    bcc .done
    inx
.done:
    rts
.bad_slot:
    lda #rp_reu_bad_slot
    bne .failed
.bad_value:
    lda #rp_reu_bad_span
.failed:
    ldx #1
    sec
    rts

.setup:
    sta rp_reu_offset
    sty rp_reu_offset+1
    lda #<.value
    sta rp_reu_addr
    lda #>.value
    sta rp_reu_addr+1
    lda #1
    sta rp_reu_length
    lda #0
    sta rp_reu_length+1
    rts
.value: !byte 0
