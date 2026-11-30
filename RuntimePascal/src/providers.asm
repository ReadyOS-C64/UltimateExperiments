; Runtime providers share the typed import table with ordinary DLLs.
; Activation fetches the lazy slices required by the runnable closure.
!zone provider_namespace
provider_namespace:
    ; The namespaces have distinct initials. A matching initial
    ; still needs an exact match, including the name's zero padding.
    ldy #0
    lda (aux),y
    ldx #0
    cmp #'s'
    beq .compare
    ldx #8
    cmp #'f'
    beq .compare
    ldx #16
    cmp #'h'
    beq .compare
    ldx #24
    cmp #'b'
    beq .compare
    ldx #32
    cmp #'a'
    bne .absent
.compare:
    inx
    iny
-   lda (aux),y
    cmp provider_names,x
    bne .absent
    inx
    iny
    cpy #8
    bne -
    txa
    lsr
    lsr
    lsr
    tax
    dex
    clc
    rts
.absent:
    sec
    rts

; aux points to a 17-byte typed import. A/Y return the entry address.
; On failure A is the reason and carry is set. Only an unclaimed unit
; name can fall through to ordinary DLL lookup.
!zone find_provider
find_provider:
    jsr lookup_provider
    bcs .failed
    lda provider_bit,x
    ora pending_providers
    sta pending_providers
    lda provider_heap_bit,x
    ora pending_heap_providers
    sta pending_heap_providers
    cpx #8
    bcc +
    jmp buffer_gate_address
+
    lda provider_entry_lo,x
    ldy provider_entry_hi,x
.failed:
    rts

; Validate the typed name without recording provider requirements.
!zone lookup_provider
lookup_provider:
    jsr lookup_provider_name
    bcs .done
    cmp (aux),y
    bne .signature
    clc
.done:
    rts
.signature:
    lda #import_signature_mismatch
    sec
    rts

; On a matching name return A=signature, X=provider index, Y=16.
lookup_provider_name:
    jsr provider_namespace
    bcs .unclaimed
lookup_provider_export:
    lda provider_group_start,x
    sta provider_index
    asl
    asl
    asl
    tay
    lda provider_group_count,x
    sta provider_left
    tya
    tax
.start:
    ldy #8
.compare:
    lda (aux),y
    cmp provider_functions,x
    bne .try_next
    inx
    iny
    cpy #16
    bne .compare
    ldx provider_index
    lda provider_signature,x
    clc
    rts
.try_next:
    txa
    and #$f8
    clc
    adc #8
    tax
    inc provider_index
    dec provider_left
    bne .start
    lda #import_export_missing
    sec
    rts
.unclaimed:
    lda #import_unit_missing
    sec
    rts

; The group start indexes these parallel tables. Names are exactly eight
; bytes and signatures are the normal packed word-call ABI.
provider_functions:
    !text "read",0,0,0,0,"next",0,0,0,0
    !text "read",0,0,0,0,"next",0,0,0,0
    !text "alloc",0,0,0,"free",0,0,0,0
    !text "read",0,0,0,0,"write",0,0,0
    !text "fetch",0,0,0,"stash",0,0,0
    !text "read",0,0,0,0,"write",0,0,0
    !text "readb",0,0,0,"readw",0,0,0,"writeb",0,0,"writew",0,0
    !text "readxb",0,0,"readxw",0,0,"writexb",0,"writexw",0
!if *-provider_functions <> 20*8 { !error "provider name table width mismatch" }

; Finish parser resolution against the listed providers. Match IDs
; 0..7 name DLL slots and 8..11 name providers. Neither lookup activates
; runtime code or changes the published dependency set.
!zone finish_used_lookup
finish_used_lookup:
    lda used_providers
    beq .copy_name
    sta used_search
    ldx #0
    stx used_slot
.next:
    lsr used_search
    bcc .advance
    ldx used_slot
    jsr lookup_provider_export
    bcs .advance
    ldx used_match
    bpl .ambiguous
    sta used_signature
    lda used_slot
    ora #max_modules
    sta used_match
.advance:
    inc used_slot
    lda used_search
    bne .next
.copy_name:
    ldx used_match
    bmi .absent
    lda #<module_names
    ldy #>module_names
    cpx #max_modules
    bcc .table
    lda #<provider_names
    ldy #>provider_names
.table:
    sta .read+1
    sty .read+2
    txa
    asl
    asl
    asl
    and #(max_modules*8-1)
    tax
    ldy #0
.read:
    lda module_names,x
    sta import_name,y
    inx
    iny
    cpy #8
    bne .read
    lda used_signature
    clc
    rts
.absent:
    lda #0
    sec
    rts
.ambiguous:
    lda #err_ambiguous_use
    sec
    rts

; Inputs A/X handle. Returns X=slot and carry clear, or A=error, carry set.
!zone heap_validate
heap_validate:
    tay
    dey
    cpy #heap_slots
    bcs .bad
    txa
    cmp heap_gen,y
    bne .bad
    lda heap_counts,y
    beq .bad
    sty heap_slot
    tya
    tax
    clc
    rts
.bad:
    lda #err_heap_handle
    sec
    rts

reset_heap:
    ldx #heap_first-heap_state-1
    lda #0
-   sta heap_state,x
    dex
    bpl -
    rts

heap_page_end = heap_state       ; zero if free, otherwise the block's exclusive end page
heap_gen = heap_page_end+heap_pages
heap_counts = heap_gen+heap_slots
heap_first = heap_counts+heap_slots
heap_lengths = heap_first+heap_slots
heap_lengths_hi = heap_lengths+heap_slots
heap_len = heap_lengths_hi+heap_slots
heap_need = heap_len+2
heap_slot = heap_need+1
heap_offset = heap_slot+1
heap_word = heap_offset+2
heap_command = heap_word+2
heap_state_end = heap_command+1

!zone activate_providers
activate_providers:
    lda active_providers
    eor #$ff
    and required_providers
    beq .heap
    sta providers_to_load
    and #$ff-(provider_vars|provider_array)
    beq .mark_active
    lda active_providers
    and #%0011
    bne +
    lda providers_to_load
    and #%0011
    beq +
    lda #0
    sta near_counter
    sta near_counter+1
+   lda active_providers
    and #%1100
    bne +
    lda providers_to_load
    and #%1100
    beq +
    lda #0
    sta far_counter
    sta far_counter+1
    lda #$90
    jsr far_transfer
+   lda providers_to_load
    and #provider_buffer|provider_buffer_transfer
    beq .mark_active
    ldx #0
.next:
    lda provider_load_bit,x
    and providers_to_load
    beq .skip
    jsr load_provider_slice
.skip:
    inx
    cpx #provider_load_count
    bne .next
    jsr install_buffer_gates
.mark_active:
    lda providers_to_load
    ora active_providers
    sta active_providers
.heap:
    lda active_heap_providers
    eor #$ff
    and required_heap_providers
    beq .ready
    sta providers_to_load
    ldx #provider_load_count
.next_heap:
    lda provider_load_bit,x
    and providers_to_load
    beq +
    jsr load_provider_slice
+   inx
    cpx #heap_provider_load_end
    bne .next_heap
    lda providers_to_load
    ora active_heap_providers
    sta active_heap_providers
.ready:
    clc
    rts

load_provider_slice:
    lda provider_load_lo,x
    sta dma_c64
    lda provider_load_reu_lo,x
    sta dma_reu
    lda provider_load_hi,x
    sta dma_c64+1
    lda host_reu_page
    clc
    adc provider_load_page,x
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    lda #0
    sta dma_len+1
    lda provider_size,x
    sta dma_len
    lda #$91
    jmp dma

; Share the DMA descriptor machinery with the loader. This bounce word is
; scratch and is written back immediately by a mutation.
far_transfer:
    pha
    lda #<far_counter
    sta dma_c64
    lda #>far_counter
    sta dma_c64+1
    lda #<far_counter_reu
    sta dma_reu
    lda #0
    sta dma_len+1
    lda host_reu_page
    clc
    adc #>far_counter_reu
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    lda #2
    sta dma_len
    pla
    jmp dma

provider_index: !byte 0
provider_left: !byte 0
providers_to_load: !byte 0
active_providers: !byte 0
active_heap_providers: !byte 0
near_counter: !word 0
far_counter: !word 0
provider_entry_lo: !byte <near_read,<near_next,<far_read,<far_next
    !byte <heap_alloc,<heap_free,<heap_read,<heap_write
provider_entry_hi: !byte >near_read,>near_next,>far_read,>far_next
    !byte >heap_alloc,>heap_free,>heap_read,>heap_write
provider_load_lo: !byte <buffer_fetch,<buffer_read,<buffer_gate_image
    !byte <heap_alloc,<heap_read,<heap_transfer
!macro provider_seed_bytes .shift {
    !byte ((buffer_seed_offset+buffer_fetch-buffer_code_ram) >> .shift) & $ff
    !byte ((buffer_seed_offset+buffer_read-buffer_code_ram) >> .shift) & $ff
    !byte (buffer_gate_seed_offset >> .shift) & $ff
    !byte ((heap_seed_offset+heap_alloc-heap_ram) >> .shift) & $ff
    !byte ((heap_seed_offset+heap_read-heap_ram) >> .shift) & $ff
    !byte ((heap_seed_offset+heap_transfer-heap_ram) >> .shift) & $ff
}
provider_load_hi: !byte >buffer_fetch,>buffer_read,>buffer_gate_image
    !byte >heap_alloc,>heap_read,>heap_transfer
provider_load_bit: !byte provider_buffer_transfer,provider_buffer,provider_buffer|provider_buffer_transfer
    !byte heap_provider_alloc,heap_provider_word,heap_provider_transfer
provider_load_reu_lo:
    +provider_seed_bytes 0
provider_load_page:
    +provider_seed_bytes 8
provider_size:
    !byte end_buffer_transfer-buffer_fetch,end_buffer_access-buffer_read,end_buffer_gates-seed_buffer_gates
.heap_sizes:
    !byte end_heap_alloc-heap_alloc,end_heap_word-heap_read,end_heap_transfer-heap_transfer
provider_load_count = .heap_sizes-provider_size
heap_provider_load_end = *-provider_size

!source "src/bufferbind.asm"
