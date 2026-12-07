; Check and record a four-lane header while Parse's data shadow is
; visible. A is $fe for a public declaration or body and $ff for a
; private body. Both modes must preserve an earlier forward header.
!zone record_private_ordinal_header
record_private_ordinal_header:
    pha
    lda ordinal_header_refs
    ora ordinal_header_refs+1
    ora ordinal_header_refs+2
    ora ordinal_header_refs+3
    tax
    pla
    cpx #0
    beq .index
    cmp #$ff
    bne .public
    jsr guard_private_ordinal_header
    bcs .bad
    bcc .admit
.public:
    lda header_typed
.admit:
    ora declared_array
    ora assembly_source
    bne .bad
.index:
    ldx ordinal_header_body
    txa
    asl
    asl
    tay
    lda ordinal_callable_seen,x
    bne .check
    inc ordinal_callable_seen,x
    ldx #0
.save:
    lda ordinal_header_refs,x
    sta ordinal_callable_rows,y
    iny
    inx
    cpx #4
    bne .save
    beq .done
.check:
    ldx #0
.compare:
    lda ordinal_header_refs,x
    cmp ordinal_callable_rows,y
    beq .next
    stx .lane+1
    sty .body+1
    tax
    lda ordinal_callable_rows,y
    tay
    jsr match_ordinal_var_descriptors
    bcs .bad
.lane:
    ldx #0
.body:
    ldy #0
.next:
    iny
    inx
    cpx #4
    bne .compare
.done:
    lda #0
    clc
    rts
.bad:
    lda #err_syntax
    sec
    rts
