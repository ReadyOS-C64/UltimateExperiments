; The shell messages are loaned to Build until its normal return. Keep
; the Emit result on the caller's stack until the original seed is safe.
!ifndef macro_graph_spill {
    lda #<return_macro_loans
    sta restore_asm_buffer_call
    lda #>return_macro_loans
    sta restore_asm_buffer_call+1
    lda asm_buffer_loan
    ora #$40
    sta asm_buffer_loan
    rts
}

return_macro_loans:
!ifndef macro_graph_spill {
    ; With no ordinary loan, Layout can still occupy the return code's RAM.
    lda asm_buffer_loan
    and #$81
    beq .restore
    jsr restore_asm_loans
}
.restore:
    jsr restore_macro_stock
    bcc .done
    ldx #<.message
    ldy #>.message
    jsr say
.wait:
    jsr $ffe4
    cmp #13
    bne .wait
    beq .restore
.done:
!ifdef macro_graph_spill {
    lda #<return_compiler_tool
    sta compiler_return_call
    lda #>return_compiler_tool
    sta compiler_return_call+1
    jmp return_compiler_tool
} else {
    lda #<restore_asm_loans
    sta restore_asm_buffer_call
    lda #>restore_asm_loans
    sta restore_asm_buffer_call+1
    rts
}
.message: !text 13,"RPMACR? RETURN",13,0

!if return_macro_loans <> macro_worker_ram {
!ifdef macro_graph_spill { !error "graph must arm the first byte of the shelved worker" }
}

!source "readyos-macro-stock.asm"
!if * > macro_worker_limit { !error "Macro recovery worker crosses the idle shell loan" }
