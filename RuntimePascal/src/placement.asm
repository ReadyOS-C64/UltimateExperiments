; A/Y bound the inclusive start and exclusive end of pair start pages
; being reclaimed. Park the affected DLLs and preserve the caller's X.
!zone park_execution_range
park_execution_range:
    sta .first+1
    sty .end+1
    txa
    pha
    ldx #max_modules-1
.slot:
    lda module_pages,x
.first:
    cmp #0
    bcc .next
.end:
    cmp #0
    bcs .next
    jsr park_slot
.next:
    dex
    bpl .slot
    pla
    tax
    rts

; Narrow units prefer low pages and can use an upper pair if necessary.
; Wide units prefer upper pairs and fall back to aligned low pairs. With
; eight live modules and nine pairs, every replacement has an aperture.
!zone find_execution_page
find_execution_page:
    ldx #0
    lda pending_extension
    beq .scan
    ldx #single_execution_pages
.scan:
    jsr fixed_execution_flag
    beq .free
    inx
    cpx #fixed_execution_pages
    bcc .scan
    lda pending_extension
    beq .failed
    ldx #0
.pair:
    lda execution_page_flags,x
    ora execution_page_flags+1,x
    beq .free
    inx
    inx
    cpx #single_execution_pages
    bcc .pair
.failed:
    sec
    rts
.free:
    clc
    rts

!zone install_execution_page
install_execution_page:
    jsr release_execution_page
    ldy candidate_page_index
    lda candidate_page
    sta execution_page_flags,y
    sta module_pages,x
    cpy #single_execution_pages
    bcs .done
    ldx pending_extension
    beq .restore_slot
    ; The duplicate start-page marker identifies the old pair at release.
    sta execution_page_flags+1,y
.restore_slot:
    ldx pending_slot
.done:
    rts

; The first hole's neighbor was compact. Move its prefix into the other
; hole after all checks and keep the old execution pages and gates live.
!zone commit_extension_move
commit_extension_move:
    lda pending_move_to
    beq .done
    jsr cache_descriptor
    lda #>cache_move_stage
    sta dma_c64+1
    ldx pending_move_slot
    ldy module_compact_size,x
    lda module_extensions,x
    tax
    jsr extension_descriptor
    lda #$91
    jsr dma
    ldx pending_move_to
    jsr extension_descriptor
    lda #$90
    jsr dma
    lda pending_move_to
    ldx pending_move_slot
    sta module_extensions,x
.done:
    rts

; A pending Run error yields the same invalid handle as a failed index.
return_array_handle:
    lda last_error
    bne invalid_array_handle
    inx                          ; pointer high byte is the logical page plus one
    tya
    rts
invalid_array_handle:
    jmp runtime_value_error
