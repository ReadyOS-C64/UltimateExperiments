; Preserve the ordinal trailer state across the native typed and
; Record checkouts. These calls replace the original calls at equal width.

!zone public_prefix
public_prefix:
    lda #0
    sta public_pending_admitted
    lda magic+2
    cmp #object_ordinal_types
    bcs .ordinal
    jmp schema_code_boundary
.ordinal:
    jsr array_payload_start
    bcs .failed
    pha
    txa
    pha
    jsr mount_public_ordinal_link
    pla
    tax
    pla
    bcs .failed
    jsr open_public_ordinal_window
    bcs .failed
    pha
    txa
    pha
    jsr exchange_public_wire
    pla
    ldy saved_public_wire+ordinal_wire_flags-ordinal_wire_work
    beq .plain
    ora #$c0
    bne .invoke
.plain:
    ora #$80
.invoke:
    tax
    pla
    ldy #<schema_tool_ram
    jmp invoke_schema_tool
.failed:
    rts

!zone public_typing
public_typing:
    sty .first_import+1
    jsr typed_signature_layout
    bcs .failed
    ldy magic+2
    cpy #object_ordinal_types
    bcc .legacy
    pha
    txa
    pha
    jsr mount_public_ordinal_link
    bcs .return
    jsr exchange_public_wire
.first_import:
    ldy #0
    jsr admit_public_ordinal_window
    php
    jsr exchange_public_wire
    plp
.return:
    pla
    tax
    pla
    rts
.legacy:
    clc
.failed:
    rts

; A candidate that fails the ordinary relocation pass cannot publish
; the span staged by the typed walk.
!zone public_code_end
public_code_end:
    jsr validate_code_end
    php
    pha
    bcc .success
    lda #0
    sta public_pending_admitted
    beq .done
.success:
    lda magic+2
    cmp #object_ordinal_types
    bcs .done
    lda #0
    sta public_pending_size
    sta public_pending_size+1
    inc public_pending_admitted
.done:
    pla
    plp
    rts

; Move the complete peeled trailer state across the phase boundary.
; On ReadyOS the native Record archive can replace this entire page.
!zone exchange_public_wire
exchange_public_wire:
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    ldx #ordinal_wire_work_end-ordinal_wire_work-1
-   lda ordinal_wire_work,x
    ldy saved_public_wire,x
    sta saved_public_wire,x
    tya
    sta ordinal_wire_work,x
    dex
    bpl -
    pla
    sta $01
    plp
    rts

saved_public_wire: !fill ordinal_wire_work_end-ordinal_wire_work,0
public_pending_admitted = saved_public_wire+ordinal_wire_admitted-ordinal_wire_work
public_pending_offset = saved_public_wire+banked_ordinal_wire_offset-ordinal_wire_work
public_pending_size = saved_public_wire+banked_ordinal_wire_size-ordinal_wire_work

!macro public_ordinal_call .entry {
    php
    sei
    pha
    lda $01
    sta .port+1
    and #$fc
    sta $01
    pla
    jsr .entry
    pha
.port:
    lda #0
    sta $01
    pla
    bcs .failed
    plp
    clc
    rts
.failed:
    plp
    sec
    rts
}

!zone open_public_ordinal_window
open_public_ordinal_window:
    +public_ordinal_call open_public_ordinal_worker
!zone admit_public_ordinal_window
admit_public_ordinal_window:
    +public_ordinal_call admit_public_ordinal_worker
