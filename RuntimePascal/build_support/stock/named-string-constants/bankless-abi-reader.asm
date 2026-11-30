; Template in the checked named-index page. Only the typed ABI loader
; copies it into the inactive shell and enters it.
!zone read_displaced_abi
read_displaced_abi:
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
    jsr $ffbd
    jsr host_source_drive
    lda #2
    tay
    jsr $ffba
    jsr $ffc0
    bcs .close
    ldx #2
    jsr $ffc6
    bcs .close
    ; IEC CHRIN and READST preserve X. Wrap it after exactly one page.
    ldx #0
.next:
    jsr $ffcf
    sta asm_abi_packed_ram+$100,x
    jsr $ffb7
    inx
    bne +
    eor #$40
+   cmp #1
    bcs .close
    txa
    bne .next
.close:
    php
    jsr $ffcc
    lda #2
    jsr $ffc3
    plp
    rts
.name: !text "RPNABI,S"
.end_name:
