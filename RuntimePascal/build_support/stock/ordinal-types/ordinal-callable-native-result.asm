; Native Parse may load checked overlays. Exit the compact scope with
; the live registers and the original status, map and return frame.
!zone compact_ordinal_native_reader
compact_ordinal_native_reader:
    sta .input+1
    stx compact_native_resume_x
    sty compact_native_resume_y
    pla                         ; temporary invoke return and abort frame
    pla
    pla
    pla
    pla
    sta parse_sp
    pla
    sta compact_native_resume_port
    pla                         ; doubled site index and original tail bit
    lsr
    tax
    pla
    tay
    bcc .target
    pla                         ; discard the JSR that replaced a native JMP
    pla
.target:
    lda compact_native_targets_hi,x
    pha
    lda compact_native_targets_lo,x
    pha
    tya
    pha
.input:
    lda #0
    pha
    jmp compact_ordinal_native_resume
