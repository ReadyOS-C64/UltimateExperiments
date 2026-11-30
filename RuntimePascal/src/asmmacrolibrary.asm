; Disk input is available while Emit owns the ordinary Disk overlay's
; execution window. Borrow its IEC logical channels with the same
; read-only SEQ mode and verify the drive's command status.
macro_library_used = macro_control_digit+1
macro_library_page = macro_library_used+1
macro_library_first_page = macro_library_page+1
macro_library_length = macro_library_first_page+1
macro_library_cursor = macro_library_length+1
macro_library_end = macro_library_cursor+2
macro_library_site = macro_library_end+2
macro_library_drive = macro_library_site+2
macro_library_open_flags = macro_library_drive+1
macro_library_status = macro_library_open_flags+1
macro_library_byte = macro_library_status+1
macro_library_dos = macro_library_byte+1
macro_library_budget = macro_library_dos+1
!if macro_library_budget >= parse_metadata_ram { !error "macro library scratch overlaps Parse body metadata" }

macro_library_init:
    lda #>asm_macro_library
    sta macro_library_used
    lda #0
    sta macro_library_open_flags
    rts

; The file holds definitions and comments. Top-level code, directives
; and nested library loads are rejected while cataloging its contents.
macro_library_catalog_line:
    bpl .ok
    lda macro_input+1
    cmp #>asm_macro_library
    bcc .ok
    lda macro_line_start
    sta macro_input
    lda macro_line_start+1
    sta macro_input+1
    jsr macro_read
    cmp #';'
    beq .ok
    jmp macro_syntax
.ok:
    rts

macro_library_caret:
    lda macro_line_start+1
    cmp #>asm_macro_library
    bcc +
    lda macro_library_site
    sta source_error_offset
    lda macro_library_site+1
    eor #>source
    sta source_error_offset+1
+   rts

macro_library_return:
    lda macro_input+1
    cmp #>asm_macro_library
    bcc .done
    ldx #1
-   lda macro_library_cursor,x
    sta macro_input,x
    lda macro_library_end,x
    sta macro_end,x
    dex
    bpl -
    sec
.done:
    rts

macro_library_read_page:
    clc
    adc #(>asm_macro_library_reu)-(>asm_macro_library)
    ldy #>asm_source_page
    jsr macro_page_dma
    lda #$91
    jsr dma
    ldy macro_input
    lda #>asm_source_page
    rts

!zone macro_library_open
macro_library_open:
    lda macro_input+1
    cmp #>asm_macro_library
    bcc +
    jmp macro_syntax
+   lda macro_library_used
    cmp #>(asm_macro_library+asm_macro_library_pages*asm_macro_library_count*$100)
    bcc +
    jmp macro_overflow
+   sta macro_library_first_page
    sta macro_library_page
    jsr macro_space
    ldx #0
.name:
    cmp #'.'
    beq .store_name
    cmp #'-'
    beq .store_name
    cmp #'_'
    beq .store_name
    cmp #'0'
    bcc .end_name
    cmp #'9'+1
    bcc .store_name
    and #$df
    cmp #'A'
    bcc .end_name
    cmp #'Z'+1
    bcs .end_name
.store_name:
    cpx #16
    bcs .bad_name
    sta asm_layout_workspace,x
    inx
    jsr macro_step
    jmp .name
.end_name:
    cpx #0
    beq .bad_name
    stx macro_library_length
    jsr macro_finish_line
    ldx #1
-   lda macro_input,x
    sta macro_library_cursor,x
    lda macro_end,x
    sta macro_library_end,x
    lda macro_line_start,x
    sta macro_library_site,x
    dex
    bpl -
    jsr .open
    lda #0
    sta macro_input
    lda macro_library_first_page
    sta macro_input+1
    clc
    adc #asm_macro_library_pages
    sta macro_library_used
    rts
.bad_name:
    jmp macro_syntax

.open:
    jsr host_source_drive
    stx macro_library_drive
    lda #0
    jsr $ffbd                    ; SETNAM
    lda #lf_command
    ldx macro_library_drive
    ldy #15
    jsr $ffba                    ; SETLFS
    jsr $ffc0                    ; OPEN
    bcs .io
    inc macro_library_open_flags
    ldx macro_library_length
    lda #','
    sta asm_layout_workspace,x
    sta asm_layout_workspace+2,x
    lda #'S'
    sta asm_layout_workspace+1,x
    lda #'R'
    sta asm_layout_workspace+3,x
    txa
    clc
    adc #4
    ldx #<asm_layout_workspace
    ldy #>asm_layout_workspace
    jsr $ffbd
    lda #lf_source
    ldx macro_library_drive
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcs .io
    inc macro_library_open_flags
    jsr .check_dos
    ldx #lf_source
    jsr $ffc6                    ; CHKIN
    bcs .io
    lda #0
    sta macro_library_length
    jmp .read

.io:
    lda #err_source_io
    bne .fail
.invalid:
    lda #err_source_text
    bne .fail
.limit:
    lda #err_limit
.fail:
    pha
    jsr .close
    pla
    jmp macro_fail

.check_dos:
    ldx #lf_command
    jsr $ffc6
    bcs .io
    jsr $ffcf                    ; CHRIN
    eor #'0'
    sta macro_library_dos
    jsr $ffcf
    eor #'0'
    ora macro_library_dos
    sta macro_library_dos
    lda #80
    sta macro_library_budget
.status:
    jsr $ffcf
    sta macro_library_byte
    jsr $ffb7                    ; READST
    and #$bf
    bne .io
    lda macro_library_byte
    cmp #13
    beq .status_end
    dec macro_library_budget
    bne .status
    beq .io
.status_end:
    jsr $ffcc                    ; CLRCHN
    lda macro_library_dos
    bne .io
    rts

.read:
    jsr $ffcf
    sta macro_library_byte
    jsr $ffb7
    sta macro_library_status
    and #$bf
    bne .io
    lda macro_library_byte
    cmp #9
    beq .store
    cmp #10
    beq .store
    cmp #13
    beq .store
    cmp #32
    bcc .invalid
    cmp #127
    bcs .invalid
.store:
    ldx macro_library_length
    sta asm_layout_workspace,x
    inc macro_library_length
    bne .check_eof
    jsr .flush
    inc macro_library_page
.check_eof:
    bit macro_library_status
    bvs .finish
    lda macro_library_first_page
    clc
    adc #asm_macro_library_pages
    cmp macro_library_page
    bne .read
    jmp .limit
.finish:
    lda macro_library_length
    sta macro_end
    lda macro_library_page
    sta macro_end+1
    lda macro_library_length
    beq .close
    jsr .flush
.close:
    jsr $ffcc
    lda macro_library_open_flags
    cmp #2
    bcc +
    lda #lf_source
    jsr $ffc3                    ; CLOSE
+   lda macro_library_open_flags
    beq +
    lda #lf_command
    jsr $ffc3
    lda #0
    sta macro_library_open_flags
+   rts

.flush:
    lda macro_library_page
    clc
    adc #(>asm_macro_library_reu)-(>asm_macro_library)
    ldy #>asm_layout_workspace
    jsr macro_page_dma
    lda #$90
    jmp dma
