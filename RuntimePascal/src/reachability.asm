; Check all local bodies for recursion, then mark only the exported closure.
; The DFS hardware stack is bounded by the eight routine IDs.
!zone mark_public_roots
mark_public_roots:
    lda #0
    ldx #max_bodies-1
.clear:
    sta body_marks,x
    dex
    bpl .clear
    ldx #0
.check:
    jsr visit_body
    inx
    cpx body_count
    bne .check
    lda #0
    ldx #max_bodies-1
.reset:
    sta body_marks,x
    dex
    bpl .reset
    ldx #0
.roots:
    jsr visit_body
    inx
    cpx m_exports
    bne .roots
    rts

!zone visit_body
visit_body:
    lda body_marks,x
    cmp #2
    beq .done
    cmp #1
    beq .cycle
    inc body_marks,x
    lda body_calls,x
    beq .finish
    ldy #0
.next:
    lsr
    bcc .advance
    pha
    txa
    pha
    tya
    pha
    tax
    jsr visit_body
    pla
    tay
    pla
    tax
    pla
.advance:
    iny
    cmp #0
    bne .next
.finish:
    lda #2
    sta body_marks,x
.done:
    rts
.cycle:
    lda #err_call_cycle
    jmp abort_emit

; Inputs X=term index and Y=output cursor. Return a 1-based import ID.
; Intern by complete typed key only when emitting a reachable body.
!zone intern_import
intern_import:
    ; Preserve the output cursor while fetching the source offset.
    sty import_saved_y
    ldy emit_term_index
    lda term_source_lo,y
    sta pending_import_source
    lda term_attributes,y
    lsr
    lsr
    lsr
    sta pending_import_source+1
    lda term_high,x
    tay
    lda term_low,x
    jsr unpack_call_key
    ldy import_saved_y
intern_key:
    sty import_saved_y
    stx import_saved_x
    ldy #0
    sty import_id
.next:
    lda import_id
    cmp m_imports
    beq .new
    sty import_record
    ldx #0
.compare:
    jsr import_byte
    cmp emitter_imports,y
    bne .skip
    iny
    inx
    cpx #17
    bne .compare
    beq .found
.skip:
    lda import_record
    clc
    adc #17
    tay
    inc import_id
    bne .next
.new:
    cmp #max_imports
    bcc +
    jmp emit_limit
+   ldx #0
.copy:
    jsr import_byte
    sta emitter_imports,y
    iny
    inx
    cpx #17
    bne .copy
    jsr use_call_signature
    ldx import_id
    lda pending_import_source
    sta import_source_lo,x
    lda pending_import_source+1
    sta import_source_hi,x
    inc m_imports
.found:
    ldx import_saved_x
    ldy import_saved_y
    lda import_id
    clc
    adc #1
    rts

import_byte:
import_read:
    lda $ffff,x
    rts

use_boolean_signature:
    cmp #signature_boolean_setter
    beq .setter
    and #boolean_type_flag
    beq .done
    lda #object_boolean
    bne .select
.setter:
    lda #object_boolean_state
.select:
require_control_version:
    cmp emit_control_abi
    bcc .done
    sta emit_control_abi
.done:
    rts

import_saved_x: !byte 0
import_saved_y: !byte 0
import_record: !byte 0
import_id: !byte 0
pending_import_source: !word 0
