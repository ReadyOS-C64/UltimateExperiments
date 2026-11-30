; Called only with the disk overlay active. Stage a parent while visiting
; each missing child. Existing slots are never republished as dependencies.
!zone load_library
load_library:
    lda current_slot
    sta library_selection
    lda module_slots
    sta library_original_slots
    lda #0
    sta library_depth
    sta library_new_root
    sta library_root_mask
    jsr read_library_file
    bcs .failed
    jsr load_library_node
    bcc .done
.failed:
    inc library_file_error
    lda library_selection
    sta current_slot
    ldx #max_modules-1
.rollback:
    lda module_slots
    eor library_original_slots
    and slot_bits,x
    beq +
    jsr discard_slot
+   dex
    bpl .rollback
    sec
.done:
    rts

read_library_file:
    ; Save the actual filename before OPEN appends its channel suffix.
    jsr library_file_index
    ldy #0
-   lda disk_name,y
    sta library_filenames,x
    inx
    iny
    cpy name_length
    bcc -
    lda #0
    sta library_filenames,x
    lda #0
    sta data_open
    sta command_open
    jsr open_source
    bcs +
    jsr read_object
+   jsr close_source
    lda last_error
    beq +
    sec
    rts
+   clc
    rts

library_file_index:
    lda library_depth
    asl
    asl
    asl
    asl
    asl
    sta library_filename_offset
    tax
    rts

library_full:
    lda #err_limit
    jmp fail

; Validate before using the import table or opening child files.
load_library_node:
    ldx #3
-   lda ptr,x
    pha
    dex
    bpl -
    jsr validate_library_node
    php
    pla
    sta library_validation
    ldx #0
-   pla
    sta ptr,x
    inx
    cpx #4
    bne -
    lsr library_validation
    bcc +
    rts
+
    ldx library_depth
    ldy library_name_offsets,x
    ldx #0
.name:
    lda m_unit,x
    sta library_stack_names,y
    iny
    inx
    cpx #8
    bne .name
    lda #0
    sta library_import_index
.scan:
    jsr missing_library_unit
    bcs +
    ldx #publish_library
    jmp link_with_saved_zp
+
    lda last_error
    beq +
    sec
    rts
+
    lda module_count
    clc
    adc library_depth            ; each staged child needs a slot too
    adc library_new_root
    cmp #max_modules
    bcs library_full
    jsr library_child_name
    bcc +
    jmp .bad_dependency
+
    ldx library_depth
    cpx #max_modules-1
    bcs library_full
    ; Child reads replace the parent's verified disk metadata.
    lda disk_sum
    pha
    lda disk_sum+1
    pha
    lda relocation_offset
    pha
    lda library_import_index
    pha
    lda disk_compact_size
    pha
    ldy library_stage_pages,x
    cpy #>library_stage_upper
    bcs .park
    cpy #>library_stage_deep
    bne +
.park:
    tya
    pha
    clc
    adc #3
    tay
    pla
    pha
    sec
    sbc #1                       ; include a pair starting one page before
    jsr park_execution_range
    pla
    tay
+
    lda #>meta
    jsr copy_library_object
    inc library_depth
    jsr read_library_file
    bcs .unwind
    ldx #0
.match_child:
    lda m_unit,x
    cmp library_missing,x
    bne .wrong_child
    inx
    cpx #8
    bne .match_child
    jsr load_library_node
    bcs .unwind
    dec library_depth
    jsr library_file_index
    pla
    sta disk_compact_size
    ldx library_depth
    lda library_stage_pages,x
    ldy #>meta
    jsr copy_library_object
    pla
    ; The child is now registered. Check the import that needed it.
    sta library_import_index
    ; Rebuild the working relocation table from the same validated bytes.
    ; Child publication replaced the scratch table, not the staged object.
    pla
    sta relocation_offset
    tay
    lda m_relocs
    asl
    sta relocation_end
    jsr copy_relocations
    pla
    sta disk_sum+1
    pla
    sta disk_sum
    jmp .scan
.wrong_child:
    lda #err_link
    jsr fail
.unwind:
    dec library_depth
    pla
    pla
    pla
    pla
    pla
    sec
    rts
.bad_dependency:
    sta link_error_reason
    lda aux
    pha
    lda aux+1
    pha
    ldx library_import_index
    jsr object_import
    jsr describe_link_name
    pla
    sta aux+1
    pla
    sta aux
    jmp link_error

; Reject an inadmissible root before any child disk I/O.
; The walk only adds missing units. The root check covers the final commit.
validate_library_node:
    jsr validate_object
    bcc +
    lda #err_cache
    jmp fail
+   lda library_depth
    bne .valid
    lda #<m_unit
    sta aux
    lda #>m_unit
    sta aux+1
    jsr provider_namespace
    bcc .incompatible
    jsr find_module
    bcs .new_root
    lda #publish_library
    sta reload_slot
    ldx found_slot
    lda slot_bits,x
    sta library_root_mask
    jsr check_exports
    bcc .valid
    bcs .incompatible
.new_root:
    inc library_new_root
    lda module_count
    cmp #max_modules
    bcc .valid
    jmp library_full
.valid:
    clc
    rts
.incompatible:
    jmp link_error

; Check names against the active path and construct uppercase NAME.RPD.
; Reject wildcards, separators, and embedded suffix bytes.
!zone library_child_name
library_child_name:
    ldx library_depth
.frame:
    ldy library_name_offsets,x
    stx library_frame
    ldx #0
.compare:
    lda library_missing,x
    cmp library_stack_names,y
    bne .different
    iny
    inx
    cpx #8
    bne .compare
    lda #import_dependency_cycle
    sec
    rts
.different:
    ldx library_frame
    dex
    bpl .frame
    lda library_missing
    cmp #'a'
    bcc .bad
    cmp #'z'+1
    bcs .bad
    ldx #0
.next:
    lda library_missing,x
    beq .padding
    cmp #'a'
    bcc .other
    cmp #'z'+1
    bcs .bad
    and #$df
    bne .append
.other:
    cmp #'_'
    beq .append
    cmp #'0'
    bcc .bad
    cmp #'9'+1
    bcs .bad
.append:
    sta disk_name,x
    inx
    cpx #8
    bne .next
.padding:
    stx name_length
-   cpx #8
    beq .suffix
    lda library_missing,x
    bne .bad
    inx
    bne -
.suffix:
    ldx name_length
    ldy #0
-   lda library_suffix,y
    sta disk_name,x
    inx
    iny
    cpy #4
    bne -
    stx name_length
    clc
    rts
.bad:
    lda #import_invalid_disk_name
    sec
    rts

; Preserve BASIC/KERNAL zero page while using the resident lookup helpers.
; Scan from library_import_index and check imports that can bind now.
; Carry set signals a missing unit (library_missing) or a reported error.
!zone missing_library_unit
missing_library_unit:
    lda aux
    pha
    lda aux+1
    pha
.next:
    ldx library_import_index
    cpx m_imports
    beq .found_all
    jsr object_import
    jsr check_import_version
    bcs .incompatible
    jsr lookup_provider
    bcc .skip
    cmp #import_unit_missing
    bne .incompatible
    jsr find_module
    bcs .missing
    ldx found_slot
    lda slot_bits,x
    bit library_root_mask
    beq .check_export
    ldy library_depth
    bne .check_export
    lda #import_self_reference
    bne .incompatible
.check_export:
    jsr find_export
    bcs .incompatible
    ; A published dependency that reaches the old root would also reach
    ; the replacement. This applies to imports in staged children too.
    lda library_root_mask
    beq .skip
    ldx found_slot
    lda slot_bits,x
    jsr dependency_closure
    and library_root_mask
    beq .skip
    lda #import_dependency_cycle
.incompatible:
    sta link_error_reason
    jsr describe_link_name
    jsr link_error
    jmp .done
.missing:
    ldy #7
-   lda (aux),y
    sta library_missing,y
    dey
    bpl -
    sec
    jmp .done
.skip:
    inc library_import_index
    bne .next
.found_all:
    clc
.done:
    pla
    sta aux+1
    pla
    sta aux
    rts

library_stage_pages:
    !byte >library_stage_window, >(library_stage_window+$300), >(library_stage_window+$600)
    !byte >library_stage_terms, >library_stage_compiler, >library_stage_deep
    !byte >library_stage_upper
library_name_offsets:
    !byte 0,8,16,24,32,40,48,56
library_missing: !fill 8
library_suffix: !text ".RPD"
library_depth: !byte 0
library_original_slots: !byte 0
library_selection: !byte 0
library_new_root: !byte 0
library_root_mask: !byte 0
library_frame: !byte 0
library_import_index: !byte 0
library_validation: !byte 0
