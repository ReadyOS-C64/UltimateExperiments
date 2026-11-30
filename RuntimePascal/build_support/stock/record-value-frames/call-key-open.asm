!macro open_call_spill {
!zone open_spill_key
open_spill_key:
    lda call_write+2
    cmp #>compiler_key_ram
    bcc .done
    bne .overflow
    lda call_write+1
    cmp #<compiler_key_ram
    bne .done
    ldy #>overflow_call_names
    bne .stage
.overflow:
    tay
    lda call_write+1
    ; The first matching low byte among these consecutive keys is the cap.
    cmp #<overflow_call_end
    bne .stage
    jmp limit
.stage:
    jmp stage_spill_key
.done:
    rts
}

