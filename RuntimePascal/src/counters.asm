; State and Far use fixed entry points. Their code installs at boot.
near_read:
    lda near_counter
    ldx near_counter+1
    rts
near_next:
    inc near_counter
    bne +
    inc near_counter+1
+   lda near_counter
    ldx near_counter+1
    rts
far_read:
    lda #$91
    jsr far_transfer
    lda far_counter
    ldx far_counter+1
    rts
far_next:
    lda #$91
    jsr far_transfer
    inc far_counter
    bne +
    inc far_counter+1
+   lda #$90
    jsr far_transfer
    lda far_counter
    ldx far_counter+1
    rts
end_far_next:
