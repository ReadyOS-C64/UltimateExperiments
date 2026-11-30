; The raw Run seed contains the call targets and a small installer.
; Each block supplies its own operation and eight slot-specific pages.
!if max_modules <> 8 { !error "buffer gate index requires eight slots" }
!if <buffer_gates { !error "buffer gate table must be page-aligned" }
gate_buffer_fetch: jmp buffer_fetch
gate_buffer_stash: jmp buffer_stash
gate_buffer_read: jmp buffer_read
gate_buffer_write: jmp buffer_write

!zone install_buffer_gates
install_buffer_gates:
    ldx #0
    lda #gate_buffer_fetch-buffer_gates-4
.block:
    ldy #>buffer_ram
.gate:
    pha                            ; keep the relative branch offset
    lda #$a0                       ; LDY #owner page
    sta buffer_gates,x
    tya
    sta buffer_gates+1,x
    lda #$d0                       ; the page is nonzero, so BNE always takes
    sta buffer_gates+2,x
    pla
    sta buffer_gates+3,x
    sec
    sbc #4
    inx
    inx
    inx
    inx
    iny
    iny
    cpy #(>buffer_ram)+max_modules*buffer_pages
    bne .gate
    cpx #buffer_gate_size
    beq .done
    clc
    adc #3                         ; the next trampoline is three bytes later
    bne .block
.done:
    rts
