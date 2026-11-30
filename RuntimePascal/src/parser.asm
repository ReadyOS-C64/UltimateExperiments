; Unit interface declares public signatures. Implementation declares externs
; and defines each public routine. Arithmetic operates on same-type terms.
!zone parse_overlay
    jmp parse
; The final letter of each keyword carries bit 7.
keywords:
key_unit: !text "uni",'t'|$80
key_interface: !text "interfac",'e'|$80
key_function: !text "functio",'n'|$80
key_procedure: !text "procedur",'e'|$80
key_byte: !text "byt",'e'|$80
key_word: !text "wor",'d'|$80
key_integer: !text "intege",'r'|$80
key_var: !text "va",'r'|$80
key_reu: !text "re",'u'|$80
key_external: !text "externa",'l'|$80
key_forward: !text "forwar",'d'|$80
key_implementation: !text "implementatio",'n'|$80
key_begin: !text "begi",'n'|$80
key_end: !text "en",'d'|$80
key_data: !text "dat",'a'|$80
key_if: !text "i",'f'|$80
key_then: !text "the",'n'|$80
key_else: !text "els",'e'|$80
key_while: !text "whil",'e'|$80
key_do: !text "d",'o'|$80
key_repeat: !text "repea",'t'|$80
key_until: !text "unti",'l'|$80
key_div: !text "di",'v'|$80
key_mod: !text "mo",'d'|$80
key_const: !text "cons",'t'|$80
key_uses: !text "use",'s'|$80
key_break: !text "brea",'k'|$80
key_continue: !text "continu",'e'|$80
key_char: !text "cha",'r'|$80
key_and: !text "an",'d'|$80
key_not: !text "no",'t'|$80
key_array: !text "arra",'y'|$80
key_of: !text "o",'f'|$80
key_for: !text "fo",'r'|$80
key_or = key_for+1
key_downto: !text "downt",'o'|$80
key_to = key_downto+4
key_case: !text "cas",'e'|$80
key_boolean: !text "boolea",'n'|$80
key_true: !text "tru",'e'|$80
key_false: !text "fals",'e'|$80
key_string: !text "strin",'g'|$80
key_nil: !text "ni",'l'|$80
key_type: !text "typ",'e'|$80
key_record: !text "recor",'d'|$80
!if *-keywords > $100 { !error "parser keyword offsets exceed one byte" }

!zone parser_parse
parse:
    tsx
    stx parse_sp
    lda #>source
    sta source_read+2
    jsr park_compiler_tables
    lda #0
    ldx #parse_reset_end-assembly_source-1
-   sta assembly_source,x
    dex
    bpl -
    sta term_count
    sta statement_count
    sta body_count
    sta var_count
    sta array_init_present
    sta for_controls
    sta has_initializer
    sta call_write+1
    ; The scanner borrows the rest of this page until Emit starts.
    ldx #imports-meta-1
-   sta meta,x
    dex
    bpl -
    ldx #max_bodies-1
-   sta body_local_counts,x
    dex
    bpl -
    lda #>call_names
    sta call_write+2
    ldx #max_bodies-1
    lda #$ff
-   sta body_start,x
    dex
    bpl -
    lda #'R'
    sta magic
    lda #'P'
    sta magic+1
    lda #object_version
    sta magic+2
    jsr parse_language_marker
    +kw key_unit
    jsr name
    ldx #7
-   lda ident,x
    sta m_unit,x
    dex
    bpl -
    +punctuation ';'
    +kw key_interface
.interface:
    jsr try_type_section
    bcc .interface
    +try_kw key_var
    ; Preserve carry from the keyword match while saving its start.
    lda token_start
    sta interface_offset
    lda token_page
    eor #>source
    sta interface_offset+1
    bcs +
    lda #1
    jsr declare_variables
    jmp .interface
+   jsr routine_keyword
    bcs .implementation
    jsr declaration
    jsr lookup_named_declaration
    bcc .interface_bad
    jsr lookup_variable
    bcc .interface_bad
    jsr lookup_export
    bcc .interface_bad
    jsr add_export
    jmp .interface
.interface_bad:
    jmp syntax
.implementation:
    ldx m_exports
    beq .interface_bad
    jsr record_export_source
    +kw key_implementation
    jsr parse_uses
.vars:
    jsr try_type_section
    bcc .vars
    +try_kw key_const
    bcs +
    jsr declare_constants
    jmp .vars
+
    +try_kw key_var
    bcs .implement
    lda #0
    jsr declare_variables
    jmp .vars
.implement:
    jsr routine_keyword
    bcc .routine
    lda assembly_source
    beq .done
    jsr asm_parse_data
    bcc .implement
    bcs .done
.routine:
    jsr declaration
    lda assembly_source
    beq +
    jsr bookmark_asm_body
+
    +try_kw key_external
    bcs .body
    jsr declare_external
    jmp .implement
.body:
    jsr parse_body
    jmp .implement
.done:
    ldx #0
-   lda body_start,x
    cmp #$ff
    beq .missing_body
    inx
    cpx body_count
    bne -
    +kw key_end
    +punctuation '.'
    jsr peek
    bne .bad
    clc
    rts
.missing_body:
    cpx m_exports
    bcc .missing_export
    lda body_end,x
    ldy body_stmts,x
    bne .position                ; absolute source page is always nonzero
.missing_export:
    lda export_source_hi,x
    ora #>source
    tay
    lda export_source_lo,x
.position:
    sta cursor
    sty source_read+2
.bad:
    jmp syntax

; Y is the next export record. Return X as its routine ID.
add_export:
    ldx m_exports
    cpx #max_exports
    bcc +
    jmp limit
+   lda #0
    sta state_bodies,x
    sta body_calls,x
    jsr record_export_source
    inc m_exports
    inc body_count
    ldx #0
-   lda ident,x
    sta exports,y
    iny
    inx
    cpx #8
    bne -
    lda declared_type
    sta exports,y
    ldx m_exports
    dex
    rts

!zone parse_body
parse_body:
    +try_kw key_forward
    lda #0
    rol                          ; one for a definition, zero for forward
    sta define_body
    jsr lookup_named_declaration
    bcc .bad
    jsr lookup_variable
    bcs +
.bad:
    jmp syntax
+   jsr lookup_routine
    bcs .private
    cmp declared_type
    bne .bad
    lda define_body
    beq .bad                     ; an existing signature is already declared
    ldx lookup_index
    jmp .start
.private:
    jsr lookup_external
    bcs +
    jmp syntax
+   lda body_count
    cmp #max_bodies
    bcc +
    jmp limit
+   tax
    inc body_count
    txa
    asl
    asl
    asl
    tay
    ldx #0
-   lda ident,x
    sta private_names,y
    iny
    inx
    cpx #8
    bne -
    ldx body_count
    dex
.start:
    lda declared_type
    sta body_types,x
    lda #0
    sta state_bodies,x
    lda body_start,x
    cmp #$ff
    bne .bad
    lda define_body
    bne .definition
    ; A pending forward has no term end or statement range yet.
    lda token_start
    sta body_end,x
    lda token_page
    sta body_stmts,x
    bne .end_declaration
.definition:
    lda assembly_source
    beq +
    jmp collect_asm_body
+
    lda term_count
    sta body_start,x
    stx active_body
    lda declared_type
    and #(signature_type_mask|boolean_type_flag)
    sta body_type
    lda statement_count
    sta body_stmts,x
    jsr declare_routine_locals
    jsr parse_statements
    lda #0
    sta routine_local_count
    ldx active_body
    lda term_count
    sta body_end,x
    lda statement_count
    sta body_stmt_end,x
    jsr summarize_body
.end_declaration:
    +punctuation ';'
    rts

; A contains the return type and lookup_index identifies the routine on hit.
; Public names are known from the interface. Private names enter at declaration.
!zone lookup_routine
lookup_routine:
    jsr lookup_export
    bcs .private
    lda exports+8,y
    rts
.private:
    lda m_exports
    sta lookup_index
.next:
    lda lookup_index
    cmp body_count
    beq .absent
    asl
    asl
    asl
    tay
    ldx #0
.compare:
    lda ident,x
    cmp private_names,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldx lookup_index
    lda body_types,x
    clc
    rts
.skip:
    inc lookup_index
    bne .next
.absent:
    sec
    rts

!zone routine_keyword
routine_keyword:
    +try_kw key_function
    bcs .procedure
    lda #0
    beq .found
.procedure:
    +try_kw key_procedure
    bcs .missing
    lda #type_procedure
.found:
    sta declared_type
.missing:
    rts

!zone declaration
declaration:
    jsr name
    lda #0
    sta declaration_arity
    sta declared_array
    sta parameter_grouped
    jsr peek
    cmp #'('
    bne .type
    jsr bump
    jsr peek
    cmp #')'
    beq .close
    ; Save the routine name while reading the parameter names.
    ldx #7
-   lda ident,x
    sta routine_name,x
    dex
    bpl -
.parameter:
    +try_kw key_var
    bcs .scalar_parameter
    jsr declare_array_parameter
    jmp .restore_name
.scalar_parameter:
    jsr name
    jsr lookup_parameter
    bcc .bad
    lda declaration_arity
    cmp #max_args
    bcs .limit
    inc declaration_arity
    ldx #0
-   lda ident,x
    sta parameter_names,y
    iny
    inx
    cpx #8
    bne -
    jsr peek
    cmp #','
    beq .group
    +punctuation ':'
    jsr parameter_declaration_type
    bcs .restore_name
    jsr peek
    cmp #';'
    bne .restore_name
    lda #0
    sta parameter_grouped
    beq .next_parameter
.group:
    inc parameter_grouped
.next_parameter:
    jsr bump
    jmp .parameter
.restore_name:
    ldx #7
-   lda routine_name,x
    sta ident,x
    dex
    bpl -
.close:
    +punctuation ')'
.type:
    lda declared_type
    bne .signature
    +punctuation ':'
    jsr scalar_kind
    sta declared_type
.signature:
    lda declaration_arity
    asl
    asl
    ora declared_type
    ora declared_array
    sta declared_type
    +punctuation ';'
    rts
.bad:
    jmp syntax
.limit:
    jmp limit

scalar_type:
    jsr scalar_kind
check_numeric_type:
    cmp #type_boolean
    beq .type_error
    rts
.type_error:
    jsr rewind_keyword
    jmp syntax

; Search the current signature's parameter names. Y is the next free offset
; on miss and X is a zero-based parameter ID on hit.
!zone lookup_parameter
lookup_parameter:
    lda #0
    sta parameter_index
.next:
    lda parameter_index
    asl
    asl
    asl
    tay
    lda parameter_index
    cmp declaration_arity
    beq .missing
    ldx #0
.compare:
    lda ident,x
    cmp parameter_names,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldx parameter_index
    clc
    rts
.skip:
    inc parameter_index
    bne .next
.missing:
    sec
    rts

; Carry clear on match. Y indexes a record, or the next free record.
!zone lookup_export
lookup_export:
    ldy #0
    sty lookup_index
.next:
    lda lookup_index
    cmp m_exports
    beq .absent
    sty scan_offset
    ldx #0
.compare:
    lda ident,x
    cmp exports,y
    bne .skip
    inx
    iny
    cpx #8
    bne .compare
    ldy scan_offset
    clc
    rts
.skip:
    lda scan_offset
    clc
    adc #10
    tay
    inc lookup_index
    bne .next
.absent:
    sec
    rts

!zone extern_decl
declare_external:
    jsr lookup_named_declaration
    bcc .duplicate
    jsr lookup_variable
    bcc .duplicate
    jsr lookup_routine
    bcc .duplicate
    jsr lookup_external
    bcc .duplicate
    lda extern_count
    cmp #max_imports
    bcs .full
    ldx #0
-   lda ident,x
    sta externs,y
    iny
    inx
    cpx #8
    bne -
    jsr qualified_name
    +punctuation ';'
    lda extern_count
    jsr external_key_offset
    ldx #0
-   lda import_name,x
    sta extern_keys,y
    iny
    inx
    cpx #16
    bne -
    lda declared_type
    sta extern_keys,y
    inc extern_count
    rts
.duplicate:
    jmp syntax
.full:
    jmp limit

!zone extern_lookup
lookup_external:
    ldy #0
    sty lookup_index
.next:
    lda lookup_index
    cmp extern_count
    beq .absent
    sty scan_offset
    ldx #0
.compare:
    lda ident,x
    cmp externs,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldy scan_offset
    clc
    rts
.skip:
    lda scan_offset
    clc
    adc #8
    tay
    inc lookup_index
    bne .next
.absent:
    sec
    rts

!zone parser_term
term:
    tax                         ; sign of this operand
    lda current_term
    pha
    jsr reserve_term
    txa
    pha
    jsr peek
    ldx constant_expression
    beq +
    pha
    jsr record_constant_term_source
    pla
+
    cmp #'('
    beq .group
    cmp #literal_quote
    beq .character
    cmp #'$'
    beq .number
    cmp #'%'
    beq .number
    cmp #'0'
    bcc .import
    cmp #'9'+1
    bcs .import
.number:
    pha
    lda expression_type
    sta literal_type
    pla
    cmp #'0'
    bcs .decimal
    jsr prefixed_number
    jmp .signed
.decimal:
    jsr number
.signed:
    pla
    bpl .literal
    lda #0
    sec
    sbc value
    sta value
    lda #0
    sbc value+1
    sta value+1
.literal:
    ldx #0                      ; literal is already signed for folding
    lda #term_literal
    beq save_term
.character:
    jsr character_number
    jmp .signed
.import:
    lda constant_expression
    beq .runtime
    jsr name
    jsr lookup_constant
    bcc +
    jmp syntax
+   jsr expression_constant
    jmp .signed
.runtime:
    jsr call_term
    beq .signed                  ; a named constant is already a literal
.save_kind:
    tay
    pla
    tax
    tya
    jmp save_term
.group:
    jsr enter_expression
    jsr bump
    jsr parse_expression
    +punctuation ')'
    dec expression_depth
    lda constant_expression
    beq .group_term
    lda current_term
    clc
    adc #1
    pha
    jsr sum_constant_terms
    pla
    sta term_count
    jmp .signed
.group_term:
    lda #term_group             ; children follow directly in the term stream
    bne .save_kind

; The statement parser already read the leading identifier.
procedure_term:
    lda current_term
    pha
    jsr reserve_term
    jsr procedure_operand
    ldx #0
save_term:
    pha
    txa
    pha
    ldx current_term
    lda term_count
    sta term_next,x
    lda value
    sta term_low,x
    lda value+1
    sta term_high,x
    lda #0
    sta term_products,x
    pla
    ora term_flags,x
    sta term_flags,x
    pla
    sta term_kind,x
    pla
    sta current_term
    rts

!zone parser_number
number:
    lda #0
    sta value
    sta value+1
.next:
    jsr read_char
    sec
    sbc #'0'
    cmp #10
    bcs .done
    sta digit
    ; 16-bit multiply by ten, checking overflow before every addition.
    asl value
    rol value+1
    bcs .range
    lda value
    sta twice
    lda value+1
    sta twice+1
    asl value
    rol value+1
    bcs .range
    asl value
    rol value+1
    bcs .range
    lda value
    adc twice
    sta value
    lda value+1
    adc twice+1
    sta value+1
    bcs .range
    lda value
    adc digit
    sta value
    bcc +
    inc value+1
    beq .range
+   jsr bump
    jmp .next
.done:
    jmp check_literal_width
.range:
    jmp limit

!zone check_literal_width
check_literal_width:
    lda literal_type
    cmp #type_word
    beq .ok
    lda value+1
    bne .range
.ok:
    rts
.range:
    jmp limit

!zone parser_import
qualified_name:
    jsr name
qualified_tail:
    ldx #7
-   lda ident,x
    sta import_name,x
    dex
    bpl -
    +punctuation '.'
    lda name_source
    pha
    lda name_source+1
    pha
    jsr name
    pla
    sta name_source+1
    pla
    sta name_source
    rts

call_term:
    jsr name
named_call_term:
    jsr record_term_source
    jmp named_call_operand

procedure_operand:
    jsr record_term_source
    lda qualified_statement
    beq named_call_operand
    jmp qualified_subscript_call

named_call_operand:
    jsr peek
    cmp #'.'
    bne +
    jmp .qualified
+
    cmp #'('
    beq .routine
    lda expression_type
    cmp #type_procedure
    beq .routine
    jsr lookup_parameter
    bcc .parameter
    jsr lookup_routine_local
    bcs +
    jmp routine_local_operand
+
    jsr lookup_variable
    bcs .constant
    jmp named_variable_operand
.parameter:
    jmp parameter_operand
.constant:
    jsr lookup_constant
    bcs .routine
    jmp expression_constant
.routine:
    jsr lookup_routine
    bcs .external
    tay
    pha                         ; declared signature
    lda lookup_index
    pha
    tya
    jsr call_arguments
    pla
    sta value
    lda #0
    sta value+1
    pla
    jsr check_call_signature
    lda #term_local
    rts
.external:
    jsr lookup_external
    bcs .used
    lda lookup_index
    jsr external_key_offset
    ldx #0
-   lda extern_keys,y
    sta import_name,x
    iny
    inx
    cpx #16
    bne -
    lda extern_keys,y
typed_call_operand:
    pha
    jsr qualified_typed_call
    pla
    jsr check_call_signature
    bcc +
    jmp store_call_signature
+
    lda #term_external
    rts
.qualified:
    jsr select_record_field
    bcs +
    jmp record_read_operand
+
    jsr qualified_tail
    lda expression_type
    cmp #type_procedure
    beq +
    jsr peek
    cmp #'('
    beq +
    jsr qualified_variable_type
    bcs +
    jsr require_operand_type
    jsr qualified_variable_id
    stx value
    lda #0
    sta value+1
    lda #term_variable
    rts
+
    jmp qualified_subscript_call
.used:
    jsr lookup_used_routine
    bcc typed_call_operand
    jsr is_length_name
    bne +
    jmp parse_string_length
+
    jmp syntax

; Arguments follow the call term. Store each end at that argument's
; first term. An inner call's arguments start on later terms.
!zone call_arguments
enter_expression:
    inc expression_depth
    lda expression_depth
    cmp #max_expression_depth+1
    bcc +
    jmp limit
+   rts

; A is an alias ordinal. Y receives its offset into the typed keys.
external_key_offset:
    sta external_ordinal
    asl
    asl
    asl
    asl
    adc external_ordinal
    tay
    rts
; Emit takes the relocation records after Parse returns.
cursor = reloc_work
expression_depth = cursor+1
current_term = expression_depth+1
extern_count = current_term+1
array_next = extern_count+1
subscript_promotion = array_next+2
declared_var_count = subscript_promotion+1
local_for_controls = declared_var_count+1
declaration_count = local_for_controls+1
record_field_count = declaration_count+1
pointer_comparison = record_field_count+1
constant_expression = pointer_comparison+1
routine_local_count = constant_expression+1
assembly_source = reloc_work-1 ; live through Emit replay and publication
!if hosted = 0 {
    !if source_paging_hint >= assembly_source { !error "routine handoff overlaps the source language flag" }
}
parse_reset_end = routine_local_count+2 ; keep the following Parse scratch addresses
parse_sp = parse_reset_end
token_char = parse_sp+1
token_start = token_char+1
token_page = token_start+1
value = token_page+1
twice = value+2
digit = twice+2
active_body = digit+1
body_type = active_body+1
expression_type = body_type+1
declared_type = expression_type+1
lookup_index = declared_type+1
scan_offset = lookup_index+1
external_ordinal = scan_offset+1
import_name = external_ordinal+1
ident = import_name+8           ; adjacent to import_name
declaration_arity = ident+8
parameter_index = declaration_arity+1
parameter_names = parameter_index+1
routine_name = parameter_names+max_args*8
actual_signature = routine_name+8
call_arity = actual_signature+1
literal_type = call_arity+1
nesting = literal_type+1
destination = nesting+1
condition_kind = destination+1
radix = condition_kind+1
radix_shift = radix+1
interface_offset = radix_shift+1
define_body = interface_offset+2
variable_first = define_body+1
variable_end = variable_first+1
variable_group_type = variable_end+1
width_groups = variable_group_type+1
qualified_statement = width_groups+1
used_units = qualified_statement+1
used_providers = used_units+1
used_search = used_providers+1
used_slot = used_search+1
used_match = used_slot+1
used_signature = used_match+1
loop_pending = used_signature+1
condition_pending = loop_pending+1
array_lower = condition_pending+1
array_span = array_lower+2
array_reference_id = array_span+2
declared_array = array_reference_id+1
boolean_target_kind = declared_array+1
string_length = boolean_target_kind+1
string_operand_shape = string_length+1
string_assignment_mode = string_operand_shape+3
record_offset = string_assignment_mode+1
record_group_start = record_offset+1
record_group_width = record_group_start+1
parameter_grouped = record_group_width+1
local_group_first = parameter_grouped+1
local_group_type = local_group_first+1
parser_scratch_end = local_group_type+1

!source "src/parsebool.asm"

!zone parse_language_marker
parse_language_marker:
    jsr peek
    ora #$20
    cmp #'a'
    bne .done
    jsr name
    ldx #7
.compare:
    lda ident,x
    cmp .marker,x
    bne .pascal
    dex
    bpl .compare
    inc assembly_source
    lda #<asm_header_packed_ram
    sta dma_c64
    lda #>asm_header_packed_ram
    sta dma_c64+1
    lda #<asm_header_reu
    sta dma_reu
    lda host_reu_page
    clc
    adc #>asm_header_reu
    sta dma_reu+1
!if hosted {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
    lda #<asm_header_token_bytes
    sta dma_len
    lda #>asm_header_token_bytes
    sta dma_len+1
    lda #$91
    jsr dma
    jmp unpack_asm_header
.pascal:
    jmp rewind_name
.done:
    rts
.marker: !text "assembly"
