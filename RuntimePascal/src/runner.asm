; X is the checked entry slot. Return its low byte in A on success.
!zone run_overlay
runner_entry:
    jsr ensure_resident
    bcs .failed
    txa
    asl
    asl
    ora run_export_index
    tax
    jsr export_gate_address
; Invoke a resident gate at A/Y. Push the staged words low byte first,
; and remove them after the callee returns, even on a runtime error.
    sta .call+1
    sty .call+2
    cld
    ldy run_arg_bytes
    beq .call
    tsx
    stx run_stack
    ldy #0
.push:
    lda run_arguments,y
    pha
    iny
    cpy run_arg_bytes
    bne .push
.call:
    jsr $ffff
    stx run_high
    ldy run_arg_bytes
    beq .result
    ldx run_stack
    txs
    ldx run_high
.result:
    ldy last_error
    beq +
    sec
    rts
+   ldy run_type
    cpy #type_procedure
    bne +
    lda #0
    sta run_high
+   clc
.failed:
    rts
