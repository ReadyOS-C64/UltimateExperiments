is_length_name:
    ldx #6
-   lda ident,x
    cmp key_length,x
    bne +
    dex
    bpl -
    inx                          ; the complete match leaves X at $ff
+   rts

key_length: !text "length",0
