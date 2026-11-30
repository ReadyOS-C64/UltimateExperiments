; Keep the keyword and type readers in the low compiler overlay. Their
; syntax exits may unwind Parse. Banked layout helpers return normally.
!zone read_record_field_type
read_record_field_type:
    ldx #3
-   lda array_lower,x
    pha
    dex
    bpl -
    +try_kw key_array
    bcc .array
    +try_kw key_string
    bcc .string
    jsr named_kind
    jmp .prepare
.array:
    jsr read_fixed_array_type
    jmp .prepare
.string:
    jsr read_bounded_string_type
.prepare:
    ldy #<aggregate_prepare_record_group
    jsr bank_record_layout
    bcs .bad
    ldx #0
-   pla
    sta array_lower,x
    inx
    cpx #4
    bne -
    ldy #<aggregate_commit_record_group
    jsr bank_record_layout
    bcs .bad
    rts
.bad:
    cmp #err_syntax
    bne +
    jmp syntax_at_name
+   jmp abort

!zone bank_record_layout
bank_record_layout:
    !if hosted {
        !if * <> aggregate_record_bank_entry { !error "Record bank gate moved" }
    }
    sty .call+1
    tay
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    tya
.call:
    jsr aggregate_prepare_record_group
    tay
    pla
    sta $01
    bcs .failed
    plp
    tya
    clc
    rts
.failed:
    plp
    tya
    sec
    rts

select_owned_mixed_record_field:
    tya
    ldy #<aggregate_field_select
    jsr bank_record_layout
    bcs .invalid
    sec                         ; select_record_path stops at this atomic field
    rts
.invalid:
    jmp syntax_at_name
