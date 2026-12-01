; The first Pascal module that needs these helpers copies their code
; after its private state. Every caller shares the app's launch-page
; workspace. Only that fixed workspace is addressed absolutely.
!source "src/scalarmath.asm"

rp_wide_runtime_start:
+scalar_math ~rp_wide_multiply, ~rp_wide_divide, ~rp_wide_modulo, ~rp_wide_operands, rp_wide_runtime_work, rp_wide_record_error, 1

!zone rp_wide_stack_guard
rp_wide_stack_guard:
    tsx
    cpx #$50
    bcs .safe
    lda #err_stack
rp_wide_record_error:
    ldx rp_wide_runtime_error
    bne +
    sta rp_wide_runtime_error
+   lda #0
    tax
    clc
.safe:
    rts

rp_wide_runtime_size = *-rp_wide_runtime_start
!if rp_wide_runtime_size > $ff { !error "Native scalar helpers exceed their copy loop" }
