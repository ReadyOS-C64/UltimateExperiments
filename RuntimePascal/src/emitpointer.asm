; A symbolic address retains its variable in the initializer reachability
; pass. The encoded value is an odd byte offset in the importing unit.
emit_pointer_address:
    lda #$a9
    jsr put
    lda term_low,x
    asl
    ora #1
    jsr put
    lda #$a2
    jsr put
    lda #0
    jmp put

!zone use_special_access
use_special_access:
    lda term_kind,x
    cmp #term_string_character
    bne +
    lda #object_string_character
    jmp require_control_version
+
    cmp #term_pointer_read
    bcc .string
    sbc #term_pointer_read
    asl                         ; checked access kinds follow the ABI version order
    adc #object_typed_pointer
    jmp require_control_version
.string:
    lda term_flags,x
    and #(term_string_index|term_string_copy|term_string_compare)
    beq .done
    lsr
    lsr
    lsr
    lsr
    sty import_saved_y          ; preserve the emitter's output cursor
    tay
    lda .versions-1,y
    jsr require_control_version
    ldy import_saved_y
.done:
    rts
.versions:
    !byte object_string_compare,object_string_copy,object_string_concat,object_strings
    !byte object_string_reference_compare,object_string_reference_copy,object_string_reference_concat
