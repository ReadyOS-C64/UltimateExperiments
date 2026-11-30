; Compact files store metadata, an $ff marker, and the live code prefix.
; Both layouts end with the checksum of the full canonical object.
; Loaded code is validated and bound only after successful file close.
!zone read_object
read_object:
    ldx #lf_source
    jsr $ffc6
    bcc +
    jmp load_io_error
+   lda #>object
    sta object_store+2
    lda #0
    sta object_index
    sta disk_compact_size
    sta checksum
    sta checksum+1
.next:
    jsr $ffcf                    ; CHRIN
.store:
    ldx object_index
object_store:
    sta object,x
    ; Fold canonical bytes into the same fingerprint used for REU restore.
    clc
    adc checksum
    sta checksum
    clc
    adc checksum+1
    sta checksum+1
    jsr $ffb7                    ; READST
    bne .early_status
    inc object_index
    bne .next
    lda object_store+2
    cmp #>object
    beq .layout
    cmp #>meta
    bne +
    +extended_object
    bne +
    lda #>object_extension
    sta object_store+2
    bne .next
+
.verify:
    jsr object_byte
    bcs object_io_error
    sta disk_sum
    lda disk_status
    bne object_bad
    jsr object_byte
    bcs object_io_error
    sta disk_sum+1
    lda disk_status
    beq object_bad
    lda checksum
    cmp disk_sum
    bne object_bad
    lda checksum+1
    cmp disk_sum+1
    bne object_bad
    ; Disk format and cache format are independent. A verified full
    ; object can use the same implicit zero tail as a compact stream.
    lda disk_compact_size
    bne .verified
    jsr cache_code_size
    bcs .verified
    jsr check_code_tail
    bcs .verified
    txa
    bne +
    ldx #implicit_extension
+
    stx disk_compact_size
.verified:
    clc
    rts
.early_status:
    ; EOI is only valid on the last checksum byte.
    and #$bf
    bne object_io_error

object_bad:
    lda #err_cache
    jmp fail

object_io_error:
    jmp load_io_error

.layout:
    lda #>meta
    sta object_store+2
    jsr $ffcf
    cmp #$ff
    beq +
    jmp .store                   ; legacy metadata starts with 'R'
+   jsr $ffb7
    bne .early_status
    lda #>meta
    jsr copy_object_page
    jsr compact_code_size
    bcs object_bad
    stx disk_compact_size
.prefix:
    jsr object_byte
    bcs object_io_error
    ldx object_index
    sta object,x
    lda disk_status
    bne object_bad
    inc object_index
    inx
    cpx m_size
    bne .prefix
    jsr object_checksum_short    ; X is the prefix length, the tail is implicit
    jmp .verify

; Status retains the EOI bit separately from transport errors.
object_byte:
    jsr $ffcf
    pha
    jsr $ffb7
    sta disk_status
    and #$bf
    beq +
    pla
    sec
    rts
+   pla
    clc
    rts

!zone stage_saved_object
stage_saved_object:
    ldx current_slot
    stx pending_slot
    jsr fetch_cached_object
    bcs .bad
    ldx current_slot
    lda checksum
    cmp module_sum,x
    bne .bad
    lda checksum+1
    cmp module_sum_hi,x
    bne .bad
    lda disk_prefix
    bne .compact
    jmp materialize_code_tail
.compact:
    jsr compact_code_size
    bcs .unavailable
    stx disk_prefix
    ldx pending_slot
    lda module_compact_size,x
    bne .ready                  ; the cached tail is already implicit
    ldx disk_prefix
    jsr check_code_tail
    bcs .unavailable
.ready:
    clc
    rts
.unavailable:
    lda #err_limit
    jmp fail
.bad:
    jmp object_bad

; Return the prefix length in X and clear carry only for eligible sizes.
compact_code_size:
    +extended_object
    beq .bad_size
cache_code_size:
    ldx m_size
    bne .prefix_size
    +extended_object
    bne .bad_size
    clc
    rts
.prefix_size:
    cpx #compact_limit+1
    rts
.bad_size:
    sec
    rts

; Check padding on the final code page and preserve the prefix length.
check_code_tail:
    +extended_object
    beq .extended
    lda #>object
    bne .patch
.extended:
    lda #>object_extension
.patch:
    sta .check+2
    txa
    tay
.check:
    lda object,y
    bne .bad_size
    iny
    bne .check
    clc
    rts

!zone write_object
write_object:
    ldx #lf_source
    jsr $ffc9
    bcc +
    jmp load_io_error
+   lda #>object
    ldx disk_prefix
    beq .begin
    lda #>meta
.begin:
    sta object_read+2
    lda #0
    sta object_index
.next:
    ldx object_index
object_read:
    lda object,x
    jsr $ffd2
    jsr $ffb7
    bne .error
    inc object_index
    bne .next
    lda disk_prefix
    beq .legacy
    lda #$ff
    jsr .write_byte
    bne .error
.prefix:
    ldx object_index
    lda object,x
    jsr .write_byte
    bne .error
    inc object_index
    lda object_index
    cmp disk_prefix
    bne .prefix
    beq .sum
.legacy:
    lda object_read+2
    cmp #>object
    bne .after_first
    lda #>meta
    bne .page
.after_first:
    cmp #>meta
    bne .sum
    +extended_object
    bne .sum
    lda #>object_extension
.page:
    sta object_read+2
    bne .next
.sum:
    lda checksum
    jsr .write_byte
    bne .error
    lda checksum+1
    jsr .write_byte
    bne .error
    rts
.write_byte:
    jsr $ffd2
    jmp $ffb7
.error:
    jmp load_io_error

dll_saved: !text 13,msg_dll,"SAV",msg_ed,13,0

; Disk serialization includes the implicit zero tail of compact objects.
!zone materialize_code_tail
materialize_code_tail:
    lda module_compact_size,x
    beq .ready
    tax
    cpx #implicit_extension
    bne .prefix
    ldx #0
    beq .extension
.prefix:
    lda #>object
    ldy pending_extension
    beq +
.extension:
    lda #>object_extension
+
    sta .tail_byte+2
    lda #0
.tail_byte:
    sta object,x
    inx
    bne .tail_byte
.ready:
    clc
    rts
