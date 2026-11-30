; Public record arguments stay owner-bearing until the call lowering
; can safely project or reborrow them.
!zone check_record_forward_scope
check_record_forward_scope:
    ldy public_record_forward
    bne .allowed
    ldy active_body
    cpy m_exports
    bcc .invalid
.allowed:
    jmp check_owned_comparison

.invalid:
    jmp pointer_syntax
