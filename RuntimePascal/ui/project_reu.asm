; The on-disk companion runs below KERNAL after the last source module.
; Its library was assembled at a page boundary, so only high bytes move.
!source "ui/project_banking.inc"

* = desktop_project_pascal
    jmp stage_reu_library
!if * <> desktop_project_pascal_nmi { !error "Project library NMI entry moved" }
    +desktop_project_nmi

!zone stage_reu_library
stage_reu_library:
    cld
    ldx #7
-   lda .library_name,x
    sta rp_wide_query_module,x
    dex
    bpl -
    jsr rp_wide_find_module
    bcs +
    lda #rp_wide_err_duplicate
    sec
    rts
+
    lda #<rp_project_reu_size
    sta rp_wide_length
    lda #>rp_project_reu_size
    sta rp_wide_length+1
    jsr rp_wide_add_provider
    bcc +
    rts
+
    sta rp_wide_query_slot
    tay
    lda #0
    sta rp_wide_export_counts,y
    tya
    asl
    asl
    asl
    tax
    ldy #0
-   lda .library_name,y
    sta rp_wide_module_names,x
    inx
    iny
    cpy #8
    bcc -

    lda rp_wide_offset+1
    clc
    adc #>(rp_image_start-rp_project_reu_base)
    sta .page_delta
    lda #<rp_project_reu_fixups
    sta .read+1
    lda #>rp_project_reu_fixups
    sta .read+2
.relocate:
    jsr .read_byte
    tay
    jsr .read_byte
    cmp #$ff                    ; end of the relocation offsets
    beq .copy_image
    clc
    adc #>rp_project_reu_image
    sta .load+2
    sta .store+2
.load:
    lda rp_project_reu_image,y
    clc
    adc .page_delta
.store:
    sta rp_project_reu_image,y
    jmp .relocate

.read_byte:
.read:
    lda rp_project_reu_fixups
    inc .read+1
    bne +
    inc .read+2
+   rts

.copy_image:
    lda $df00
    lda #<rp_project_reu_image
    sta $df02
    lda #>rp_project_reu_image
    sta $df03
    lda rp_wide_offset
    sta $df04
    lda rp_wide_offset+1
    sta $df05
    lda rp_wide_bank
    sta $df06
    lda #<rp_project_reu_size
    sta $df07
    lda #>rp_project_reu_size
    sta $df08
    lda #0
    sta $df09
    sta $df0a
    lda #$90
    sta $df01
    lda $df00
    and #$40
    beq .dma_error

    ldx #0
.export:
    ldy #0
-   lda rp_project_reu_exports,x
    sta rp_wide_query_symbol,y
    inx
    iny
    cpy #8
    bcc -
    lda rp_project_reu_exports,x
    sta rp_wide_symbol
    lda rp_project_reu_exports+1,x
    sta rp_wide_symbol+1
    stx .export_index
    lda rp_project_reu_exports+2,x
    pha
    lda rp_project_reu_exports+3,x
    tax
    pla
    jsr rp_wide_save_typed_export
    bcs .rollback
    lda .export_index
    clc
    adc #4
    tax
    cpx #rp_project_reu_export_bytes
    bcc .export
    lda #0
    clc
    rts
.dma_error:
    lda #rp_wide_err_dma
.rollback:
    dec rp_wide_count
    ldx rp_wide_offset
    stx rp_wide_size
    ldx rp_wide_offset+1
    stx rp_wide_size+1
    sec
    rts
.library_name: !text "appreu",0,0
.page_delta: !byte 0
.export_index: !byte 0

; The build appends the selected project's payload and metadata here.
