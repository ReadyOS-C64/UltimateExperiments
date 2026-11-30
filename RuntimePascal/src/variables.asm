; Initialize only the storage classes used by the published code.
!zone reset_unit_variables
reset_unit_variables:
    ; A pointer capture exposes this slot's near image to the callee,
    ; even when the generated code has no absolute near operand.
    lda magic+2
    cmp #object_pointer_argument
    bcc +
    bit pending_heap_providers
    bpl +
    inc pending_near
+
    lda pending_providers
    and #provider_vars
    ora pending_near
    bne +
    rts
+
    lda magic+2
    cmp #object_initial_values
    bcs .initialize
    lda pending_near
    beq .far
    ldx pending_slot
    lda variable_offsets,x
    tax
    ldy #state_width/4
    lda #0
-   !for lane, 0, 3 {
        sta near_vars+lane*(state_width/4),x
    }
    inx
    dey
    bne -
    beq .far
.initialize:
    lda #<initial_near
    ldy #>initial_near
    ldx magic+2
    cpx #object_sparse_initial
    bcc .set_image
    ldx reload_slot
    cpx #publish_source
    beq .expanded
    jsr expand_sparse_initial
.expanded:
    ; The emitter already left the pruned images in initial_work.
    lda #<initial_work
    ldy #>initial_work
.set_image:
    sta .read_near+1
    sty .read_near+2
    lda pending_near
    beq .far
    ldx pending_slot
    lda variable_offsets,x
    sta .write_near+1
    ldy #state_width-1
.copy_near:
.read_near:
    lda initial_near,y
.write_near:
    sta near_vars,y
    dey
    bpl .copy_near
.far:
    ldx pending_slot
    lda pending_providers
    and #provider_vars
    beq .done
    lda variable_offsets,x
    sta dma_reu
    lda host_reu_page
    clc
    adc #far_var_data_page
    sta dma_reu+1
    lda host_reu_bank
    sta dma_reu+2
    lda #state_width
    sta dma_len
    lda #0
    sta dma_len+1
    lda magic+2
    cmp #object_initial_values
    bcs +
    jmp dma_zero_reu
+
    lda .read_near+1
    clc
    adc #state_width
    sta dma_c64
    lda .read_near+2
    sta dma_c64+1
    lda #$90
    jmp dma
.done:
    rts

; Expand only when publishing. A parked DLL retains its live variables.
!zone expand_sparse_initial
expand_sparse_initial:
    jsr clear_initial_work
    lda initial_count
    beq .done
    jsr sparse_initial_start
    tay
.record:
    ldx meta,y
    iny
    lda meta,y
    sta initial_work,x
    iny
    lda meta,y
    sta initial_work+1,x
    iny
    cpy initial_record_end
    bcc .record
.done:
    rts

clear_initial_work:
    lda #0
    ldx #state_width-1
-   sta initial_work,x
    sta initial_work+state_width,x
    dex
    bpl -
    rts

variable_offsets:
!for slot, 0, max_modules-1 {
    !byte slot*state_width
}
!if >initial_near <> >initial_far { !error "canonical state images must share a page" }
!if >initial_work <> >(initial_work+state_width) { !error "expanded state images must share a page" }
!if <near_vars <> 0 { !error "near state must start on a page boundary" }
!if state_width % 4 <> 0 { !error "near state width must be a multiple of four" }
