assignment_storage_type:
    and #(var_pointer|signature_type_mask)
    cmp #var_pointer
    bcc +
    lda #type_word
+   rts
