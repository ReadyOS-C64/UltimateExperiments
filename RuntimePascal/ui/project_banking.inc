; Run a bounded compiler operation in RAM with I/O visible. A RESTORE
; interrupt acknowledges CIA2 locally instead of entering the KERNAL.
!macro desktop_project_bank_in .nmi {
    php
    sei
    lda $01
    pha
    and #$fc
    ora #1
    sta $01
    lda $fffa
    pha
    lda $fffb
    pha
    lda #<.nmi
    sta $fffa
    lda #>.nmi
    sta $fffb
}

!macro desktop_project_bank_out {
    tax
    pla
    sta $fffb
    pla
    sta $fffa
    pla
    sta $01
    txa
    plp
}

!macro desktop_project_nmi {
    pha
    lda $01
    pha
    ora #5
    sta $01
    bit $dd0d
    pla
    sta $01
    pla
    rti
}

; Set the source and destination pages before calling the copied routine.
; Neither table pointers nor processor banking are changed here.
!macro desktop_project_copy_workspace ~.load_page, ~.store_page {
    ldx #0
    ldy #desktop_project_worker_pages
.byte:
.load_page = *+2
    lda desktop_project_worker,x
.store_page = *+2
    sta desktop_project_compiler_backup,x
    inx
    bne .byte
    inc .load_page
    inc .store_page
    dey
    bne .byte
    rts
}
