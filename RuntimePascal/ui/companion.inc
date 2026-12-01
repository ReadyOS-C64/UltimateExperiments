; Enter with the DOS device in X. The copy that owns this reader starts
; fresh on every load, so its store address and checksum begin initialized.
!macro desktop_read_companion .destination, .length, .checksum, .file, .file_end, .number, .ready, .error {
    lda #.number
    ldy #2
    jsr $ffba
    lda #.file_end-.file
    ldx #<.file
    ldy #>.file
    jsr $ffbd
    jsr $ffc0
    bcs .unopened
    ldx #.number
    jsr $ffc6
    bcs .failed
.read:
    jsr $ffcf
    ldx $90
    beq .store
    cpx #$40
    bne .failed
.store:
    sta .destination
    clc
.sum:
    adc #0
    sta .sum+1
    inc .store+1
    bne +
    inc .store+2
+   lda .store+1
    cmp #<(.destination+.length)
    bne .more
    lda .store+2
    cmp #>(.destination+.length)
    bne .more
    cpx #$40
    bne .failed
    lda .sum+1
    cmp #.checksum
    bne .failed
    jsr .close
    jmp .ready
.more:
    txa
    beq .read
.failed:
    jsr .close
.unopened:
    jmp .error
.close:
    jsr $ffcc
    lda #.number
    jmp $ffc3
}
