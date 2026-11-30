!cpu 6510
!ifndef hosted { hosted = 0 }
!source "src/usedlookup.asm"
window_pages = $10
; Immutable phase and provider seeds share one packed REU region.
cache_first_page = $25
cache_extension_pages = 4
cache_extension_halves = 2*cache_extension_pages
overflow_extension = $80     ; extension is in the slot's compiler-bank page
max_terms = 176
max_call_keys = 137
max_bodies = 8
max_filename = 16

; Use an address range inside ReadyOS's application footprint where practical.
; Linker saves and restores these shared indirect pointer pairs.
ptr = $fb
aux = $fd
window = $4000
source = $8000
source_pages = 21
source_cpu_pages = 9           ; permanently visible before the Parse helper window
source_limit = source_pages*$100-1
source_cpu_limit = source_cpu_pages*$100-1
source_extension = source+source_cpu_pages*$100
source_extension_pages = source_pages-source_cpu_pages
library_stage_window = $4900
library_stage_terms = $5300  ; aliases idle compiler terms, after cache move staging
library_stage_compiler = $5900
library_stage_deep = $4600    ; spare Run pages after the disk overlay
library_stage_upper = $9300  ; deepest parent also borrows the first fixed upper page
library_filenames = $5c00     ; eight 32-byte frames in idle argument scratch
array_data_ram = $b000        ; first page of each private array arena
array_upper_ram = $a800       ; second page of each private array arena
parse_source_arena = array_upper_ram+$100
array_wide_ram = $a700        ; banked wide array access
array_image_ram = $a600       ; banked array initializer validation and copy
for_parser_ram = $a000        ; banked parser helpers for counted loops
array_reference_ram = $a200   ; banked reference capture and typed call parsing
array_code_ram = $bf00        ; array access helpers under BASIC ROM
array_gate_ram = $9f00        ; visible entry stubs bank in the helpers
compiler_high_ram = $b800     ; RAM under BASIC, visible only during a build
parse_helpers_ram = $8900
parse_helpers_end = $9300
parse_metadata_ram = $6500
library_disk_ram = $c000      ; visible RAM inside the ReadyOS app snapshot
library_disk_limit = $c600    ; start of the ReadyOS shim
app_high_ram = $ca00         ; app-managed RAM above the ReadyOS shim
app_high_end = $d000
high_run_end = $ce00          ; Parse reloads the part of high RAM borrowed by Run
high_run_pairs = (high_run_end-app_high_ram)/$200
host_high_stage = $5700      ; candidate, call, and library scratch are idle on suspend
load_stage = $5000              ; aliases idle compiler scratch
string_concat_buffer = load_stage ; page stack used only during Run
string_concat_pages = 12       ; $5000-$5bff while compiled code runs
string_character_buffer = string_concat_buffer+string_concat_pages*$100
body_start = parse_metadata_ram+$20
body_end = body_start+max_bodies
body_types = body_end+max_bodies
body_count = body_types+max_bodies
private_names = body_count+1   ; implementation-only names, indexed by routine ID
state_bodies = private_names+max_bodies*8
variable_imports = $9500       ; typed keys in the first borrowed upper execution pair
call_names = $5900             ; typed external call occurrences, packed six-bit names
call_key_size = 13             ; two eight-character names plus full byte signature
primary_call_keys = 80
compiler_key_ram = call_names+primary_call_keys*call_key_size
module_ram = $6000             ; eight pages, also usable as four pairs
overflow_call_names = module_ram+<compiler_key_ram
overflow_call_end = overflow_call_names+(max_call_keys-primary_call_keys)*call_key_size
externs = $5300                ; alias names, adjacent to the constant table
branch_mode = $4f80            ; shared between Parse return flow and Emit branches
cache_move_stage = $5200       ; temporary CPU page for a compact extension move
max_named_declarations = 16
declaration_names = cache_move_stage ; parser-only, before cache placement uses it
constant_values = declaration_names+max_named_declarations*8
declaration_types = constant_values+max_named_declarations*2
declaration_shapes = declaration_types+max_named_declarations
meta = $5600                   ; metadata precedes the two adjacent code pages
object = meta+$100
object_extension = object+$100
magic = meta
m_size = meta + 3
m_relocs = meta + 4
m_imports = meta + 5
m_unit = meta + 6
m_exports = meta + 14
m_entry_pages = meta + 15     ; v8 export offset high bits in ordinal order
exports = meta + 16            ; 4 x (name[8], type, entry offset)
imports = exports + 40         ; inline import table or compact unit-name table
parse_scanner_ram = imports    ; Parse needs only the header and exports
relocs = imports + 136         ; versions 6–12: 32 x (operand offset, kind)
; Relocations: zero = page scratch, 1..max_imports = named import.
rel_local_call = $80
rel_near_var = $81
rel_far_read = $82
rel_far_write = $83
rel_jump = $84
rel_word_inc = $85
rel_far_byte_inc = $86
rel_far_word_inc = $87
rel_multiply = $88
rel_divide = $89
rel_modulo = $8a
rel_stack_guard = $8b
rel_image_word = $8c
rel_image_high = $8d
rel_second_page = $40          ; v8 operand offset bit 8
term_variable = 4
var_reu = $80
var_external = $40
var_array = $20
var_boolean = $10
var_string = $08
var_pointer = $04
var_record = var_array|var_pointer
var_record_array = var_record|var_string
term_string_index = $40
term_string_copy = $20
term_string_compare = $10
term_string_concat = term_string_copy|term_string_compare
term_string_reference_copy = term_string_index|term_string_copy
term_string_reference_compare = term_string_index|term_string_compare
term_string_reference_concat = term_string_index|term_string_concat
term_widened = $01
term_operator_mask = $06       ; $00 multiply, $02 divide, $04 remainder
term_arity_mask = $07
argument_byte = $08           ; term flag for a byte argument in a word slot
state_setter = $80
provider_array = $10
provider_array_wide = $80     ; in the second provider byte, with the heap bits
provider_vars = $20
provider_buffer = $40
provider_buffer_transfer = $80
heap_provider_alloc = 1
heap_provider_word = 2
heap_provider_transfer = 4
heap_window_providers = heap_provider_alloc|heap_provider_word|heap_provider_transfer
term_literal = 0
term_subtract = $80
term_external = 1
term_local = 2
term_parameter = 3
term_group = 5
term_pointer_read = 6
term_pointer_write = 7
term_pointer_address = 8
term_strided_record = 9
term_strided_pointer = 10
term_string_character = 11
max_args = 3
max_expression_depth = 8
signature_type_mask = 3
signature_arity_mask = $0c
signature_array = $20
signature_array_word = $40
signature_string = $10
signature_pointer = $40       ; without the array bit
signature_pointer_word = $10
signature_array_mask = signature_array|signature_array_word|signature_string
string_reference_bound = $80     ; high byte of a reference's capacity word
string_character_bound = $81     ; right word contains a character and a zero high byte
array_capture = $10           ; ask the gate to construct an invocation reference
array_reference = $20         ; shape carries the caller's slot in bits 1..3
array_string_mode = array_capture|array_reference
array_string_copy_mode = array_string_mode|4
array_string_compare_mode = array_string_mode|8
array_string_copy = $80|array_string_copy_mode
array_string_concat_first = $80|array_string_compare_mode|2
array_string_concat_next = array_string_concat_first+2
array_string_concat_last = array_string_concat_next+2
array_string_reference_copy = $d0 ; write mode, with the captured owner bit clear
array_string_reference_compare = $50 ; ORs into a captured left shape to give $70-$7f
array_pointer_read = $12     ; bit 0 selects a word pointee
array_pointer_borrowed = $40 ; pointer access takes the owner from the handle
array_pointer_capture = $16
array_element_address = $04
array_strided_index = $08
array_address_signature = $20 ; parser-only flag in an array call
object_version = 7
object_extended = 8
object_far_increment = 9
object_far_increment_extended = 10
object_procedure = 11
object_procedure_extended = 12
object_packed = 13
object_packed_extended = 14
object_more_imports = 15
object_more_imports_extended = 16
object_unit_names = 17
object_unit_names_extended = 18
object_many_imports = 19
object_many_imports_extended = 20
object_subtraction = 21
object_multiply = 23
object_division = 25
object_initial_values = 27
object_sparse_initial = 29
object_array_initial = 31
object_array_slice = 33
object_array_abi = 35
object_counted = 37
object_boolean = 39
object_boolean_state = 41
object_strings = 43
object_string_copy = 45
object_string_compare = 47
object_string_concat = 49
object_string_reference = 51
object_string_reference_copy = 53
object_string_reference_compare = 55
object_string_reference_concat = 57
object_typed_pointer = 59
object_pointer_write = 61
object_array_pointer = 63
object_strided_record = 65
object_strided_pointer = 67
object_pointer_argument = 69
object_routine_locals = 71
object_string_character = 73
object_image_relocation = 75
object_raw_near = 77
object_latest = 78
; All accepted even versions from 8 onward carry a second code page.
!macro extended_object {
    lda magic+2
    cmp #object_extended
    bcc +
    and #1
+}
type_byte = 1
type_word = 2
type_procedure = 3
boolean_type_flag = $80
type_boolean = boolean_type_flag|type_byte
constant_boolean = boolean_type_flag
signature_boolean_setter = boolean_type_flag|type_procedure|4
max_vars = 8
max_routine_locals = 8
local_stack_tag = $80
local_word_tag = $40
pointer_frame_tag = $40       ; use a frame slot for an owned handle in a pointer gate
max_relocs = 32
max_packed_relocs = 64
max_exports = 4
legacy_imports = 8
inline_imports = 10
unit_name_count = imports
import_pack_work = call_names ; canonical import packing follows the final emit pass
max_imports = 13
record_names = externs+max_imports*8
max_modules = 8
array_arena_bytes = 2*max_modules*$100
cache_extension_page = cache_first_page + max_modules*2
heap_code_pages = 2
heap_data_page = cache_extension_page + cache_extension_pages
heap_pages = 16
heap_slots = 8
far_var_data_page = heap_data_page + heap_pages
reu_bytes = (far_var_data_page+1)*$100
!if hosted {
parser_helpers_reu = 0        ; separate ReadyOS app-owned bank
} else {
parser_helpers_reu = reu_bytes ; standalone bank zero, after the existing extent
}
parse_helpers_reu = parser_helpers_reu+$700
emit_cache_reu = parse_helpers_reu+parse_helpers_end-parse_helpers_ram
parse_cache_reu = emit_cache_reu+$1000
edit_cache_reu = parse_cache_reu+$1100
disk_cache_reu = edit_cache_reu+$700
scanner_cache_reu = disk_cache_reu+$600
lookup_cache_reu = scanner_cache_reu+$300
compiler_cache_end = lookup_cache_reu+$200
; Align eight private pages so the slot number can select a page with OR.
cache_overflow_reu = (compiler_cache_end+$800) & $f800
source_extension_reu = cache_overflow_reu+max_modules*$100
source_reu_end = source_extension_reu+source_extension_pages*$100
buffer_backing_reu = source_extension_reu+$e00
source_stage_end = load_stage+source_cpu_pages*$100
; Emit initializes its branch modes after unpacking. The packed image can
; stage over the stale Parse links and routine names above the code window.
emit_packed_end = load_stage
parse_packed_end = load_stage+$80 ; argument records follow the borrowed area
asm_opcode_token_bytes = $2ce
asm_macro_map_token_bytes = $a9
; Fit the phase, opcode, and scanner streams before the unchanged REU tail.
scanner_token_bytes = $356
phase_token_budget = $21b4-scanner_token_bytes-asm_opcode_token_bytes
asm_encoder_token_bytes = $568
asm_layout_token_bytes = $22a
asm_owned_token_bytes = $1b1
asm_macro_token_bytes = $508
asm_validate_token_bytes = $100
asm_header_token_bytes = $1c0
asm_record_seed_capacity = $dd
asm_pointer_seed_capacity = $fa
asm_header_packed_ram = declaration_names-asm_header_token_bytes
!if <declaration_names { !error "assembly header checksum must end at a page boundary" }
asm_macro_control_pages = 8
!if hosted {
    asm_abi_token_bytes = $90e
    disk_seed_capacity = $46c
} else {
    asm_abi_token_bytes = $90f
    disk_seed_capacity = $470
}
asm_abi_snapshot_ram = window
asm_layout_snapshot_ram = asm_abi_snapshot_ram+asm_abi_token_bytes
asm_snapshot_ram = asm_layout_snapshot_ram+asm_layout_token_bytes
disk_snapshot_ram = asm_snapshot_ram+asm_encoder_token_bytes
!if hosted {
    ; Precog stashes CPU $1000 at its app bank's offset zero.
    disk_seed_reu = (disk_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_owned_reu = disk_seed_reu+disk_seed_capacity
    asm_record_snapshot_ram = module_ram
    asm_pointer_snapshot_ram = asm_record_snapshot_ram+asm_record_seed_capacity
    asm_header_snapshot_ram = parse_helpers_end
    asm_macro_snapshot_ram = asm_pointer_snapshot_ram+asm_pointer_seed_capacity
    asm_validate_snapshot_ram = $6700
    asm_macro_control_snapshot_ram = source+source_pages*$100
    asm_macro_map_snapshot_ram = asm_macro_control_snapshot_ram+asm_macro_control_pages*$100
    asm_record_reu = (asm_record_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_pointer_reu = (asm_pointer_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_header_reu = (asm_header_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_macro_reu = (asm_macro_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_validate_reu = (asm_validate_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_macro_control_reu = (asm_macro_control_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_macro_map_seed_reu = (asm_macro_map_snapshot_ram-$1000-readyos_tail) & $ffff
    ; This scratch is between the bankless ABI loan and macro work.
    asm_macro_library_reu = $aa00
    asm_initializer_reu = $6e00
    !if disk_snapshot_ram+disk_seed_capacity+asm_owned_token_bytes > host_high_stage { !error "assembly tools cross ReadyOS high staging" }
    asm_layout_reu = (asm_layout_snapshot_ram-$1000-readyos_tail) & $ffff
    asm_abi_reu = (asm_abi_snapshot_ram-$1000-readyos_tail) & $ffff
} else {
    disk_seed_reu = $f600+asm_encoder_token_bytes
    asm_owned_reu = $bb40
    asm_pointer_reu = $bd00
    asm_validate_reu = $bf00
    asm_record_reu = $be00
    asm_header_reu = $a000
    asm_macro_reu = asm_header_reu+asm_header_token_bytes
    asm_macro_control_reu = $a800
    asm_macro_map_seed_reu = asm_macro_reu+asm_macro_token_bytes
    asm_macro_library_reu = $6000
    asm_initializer_reu = $cf00
    asm_layout_reu = $b000         ; standalone bank one, below Edit and archives
    asm_abi_reu = asm_layout_reu+asm_layout_token_bytes
}
asm_encoder_reu = (disk_seed_reu-asm_encoder_token_bytes) & $ffff
buffer_code_ram = window+$220  ; lazy code in the Run phase's unused window
buffer_gates_ram = $4900       ; compiler and disk can reclaim these Run-only gates
buffer_ram = $7000
buffer_pages = 2
buffer_bytes = buffer_pages*$100
parse_flow_reu = buffer_backing_reu+max_modules*buffer_bytes
source_stage_extension = buffer_ram+buffer_bytes
term_archive_ram = source_stage_extension+source_extension_pages*$100 ; after the backed disk staging area
body_archive_reu = parse_flow_reu+high_run_end-app_high_ram
body_archive_stride = $a00   ; ten aligned REU pages per routine
!if hosted {
    body_archive_bank0_slots = max_bodies ; relative to the ReadyOS compiler bank
    edit_arena_reu = body_archive_reu+max_bodies*body_archive_stride
} else {
    body_archive_bank0_slots = 6
    body_archive_bank1_reu = $e000
    edit_arena_reu = $d000        ; bank one, below the last two routine slots
}
heap_ram = window+$80
aggregate_declarations_ram = $6a00
string_compare_ram = $6b97
heap_state = $6c00
; Activation state follows the heap directory in snapshot RAM.
runnable_closures = $6c41
activation_slot = runnable_closures+max_modules
activation_root = activation_slot+1
required_slots = activation_root+1
required_providers = required_slots+1
required_heap_providers = required_providers+1
reachable_deps = required_heap_providers+1
pending_closure = reachable_deps+1
module_exports = $6c50         ; published records are bounded by the slot's export count
registry_stride = 9             ; name and signature
module_exports_end = module_exports+max_modules*max_exports*registry_stride
link_error_name = $6dcb
module_pages = link_error_name+18
execution_page_flags = module_pages+max_modules
reloc_work = $5f00
; These tables are written by validation and binding after cold seeding.
resolved_lo = reloc_work+max_packed_relocs*2
resolved_hi = resolved_lo+max_imports
validation_work = resolved_hi+max_imports
; The shell initializes this after transferring the bootstrap seeds.
source_filename = $5fa8
; Populated only by Ctrl-L, after cold seeding.
library_stack_names = source_filename+max_filename+1
argument_end = parse_packed_end
term_next = argument_end+max_terms ; next sibling term index
variable_source_lo = term_next+max_terms
variable_source_hi = variable_source_lo+max_vars
array_base_hi = variable_source_hi+max_vars
array_span_hi = array_base_hi+max_vars
import_source_lo = parse_metadata_ram
import_source_hi = import_source_lo+max_imports
var_names = parse_metadata_ram-$100
var_kinds = var_names+max_vars*8
var_count = var_kinds+max_vars
body_stmts = var_count+2
body_stmt_end = body_stmts+max_bodies
statement_count = body_stmt_end+max_bodies
max_statements = 160
term_low = record_names+max_statements ; lanes share an unscaled term index
term_high = term_low+max_terms
statement_kind = $9300
statement_first = statement_kind+max_statements
statement_mid = statement_first+max_statements
body_local_counts = statement_mid+max_statements
body_local_initials = $6480
; Borrow this Run pair through Emit. Keep the preferred pair at $9500.
statement_workspace = $9700
statement_end = statement_workspace
statement_target = statement_end+max_statements
term_kind = statement_target+max_statements ; reuses the former branch endpoint page lane
; Emit takes the field table and reuses the now-idle typed alias page.
statement_code = record_names
statement_code_page = parse_metadata_ram+$81
branch_target = statement_code_page+max_statements
; The assembler consumes these records before common finalization takes them.
asm_body_begin_lo = statement_code_page
asm_body_begin_hi = asm_body_begin_lo+max_bodies
asm_body_end_lo = asm_body_begin_hi+max_bodies
asm_body_end_hi = asm_body_end_lo+max_bodies
asm_parameters = term_low     ; owns the obsolete term lanes after declarations
; The emitter reuses parser-only alias and constant storage.
body_return = externs
body_return_page = body_return+max_bodies
body_entries = body_return_page+max_bodies
body_entry_pages = body_entries+max_bodies
routine_local_names = branch_mode+max_statements
routine_local_types = routine_local_names+max_routine_locals*8
branch_end = declaration_names
branch_return_tag = $f0
extern_keys = parse_metadata_ram+$123 ; typed aliases follow the assembly verification code
stmt_assign = 0
stmt_result = 1
stmt_jump = 2
stmt_eq = 3
stmt_ne = 4
stmt_lt = 5
stmt_le = 6
stmt_gt = 7
stmt_ge = 8
stmt_call = 9
stmt_return = 10
stmt_kind_mask = $3f
stmt_for = $40
stmt_word = $80
stmt_continue = $80          ; temporary flag on pending loop jumps
loop_outside = $ff
max_nesting = 8
state_width = 2*max_vars
far_var_bytes = state_width*max_modules
tail_seed_reu = far_var_data_page*$100+far_var_bytes
initial_near = meta+$100-2*state_width
initial_far = initial_near+state_width
initial_count = meta+$ff
array_init_length = meta+$fe  ; payload image length low byte; v31/32 use zero for 256
array_init_offset = meta+$fd
array_init_high = meta+$fc    ; v33/34: offset high in bit 0, length high in bit 1
array_initial_work = $6300    ; borrow only when a build needs aggregate initializers
initial_work = $5e98
phase_scratch = initial_work+2*state_width ; transient locals, reused after each phase returns
; Both emitters retain reachability through compilation. Disk is idle.
body_marks = $5ed4
export_source_lo = $5ee0        ; interface declarations plus the implementation boundary
export_source_hi = export_source_lo+max_exports+1
body_calls = export_source_hi+max_exports+1
body_variables = body_calls+max_bodies
term_paging = body_variables+max_bodies ; bit 7 pages, bit 6 learns for the editor, bit 0 signals table overflow
paged_branch_changed = term_paging+1
paged_reloc_start = paged_branch_changed+1
source_paging_hint = paged_reloc_start+1 ; $80 once this source buffer has used paging
has_initializer = var_count+1
near_vars = $6e00
; Directory records occupy the upper half of the near-variable page.
module_names = near_vars+max_modules*state_width
module_sum = module_names+max_modules*8
module_sum_hi = module_sum+max_modules
module_providers = module_sum_hi+max_modules
module_heap_providers = module_providers+max_modules
module_export_counts = module_heap_providers+max_modules
module_extensions = module_export_counts+max_modules
module_compact_size = module_extensions+max_modules ; final-page prefix, full page, or implicit extension
module_deps = module_compact_size+max_modules
far_var_ram = $6f00
provider_ram = $6900
single_execution_pages = max_modules
upper_execution_pairs = 5
fixed_execution_pages = single_execution_pages+upper_execution_pairs
run_execution_pairs = 3
run_window_flags_end = fixed_execution_pages+run_execution_pairs
upper_run_pairs = 6
parse_helpers_pairs = (parse_helpers_end-parse_helpers_ram)/$200
banked_run_pairs = 3
banked_run_flags = run_window_flags_end
banked_run_flags_end = banked_run_flags+parse_helpers_pairs+banked_run_pairs+high_run_pairs
banked_run_ram_end = compiler_high_ram+2*banked_run_pairs*$100
execution_pages = run_window_flags_end+upper_run_pairs+banked_run_pairs+high_run_pairs
run_dll_ram = window+$300
run_dll_end = run_dll_ram+2*run_execution_pairs*$100
placement_ram = $6800
array_initial_upper = placement_ram-$100
extended_ram = $9500           ; preferred pool for wide execution pages
extended_end = extended_ram+2*upper_execution_pairs*$100
parse_lookup_ram = extended_end-$200
term_workspace_ram = parse_lookup_ram-$400 ; two upper DLL pairs owned by Parse and Emit
asm_encoder_ram = extended_ram
asm_validate_packed_ram = object
asm_encoder_packed_ram = parse_lookup_ram-asm_encoder_token_bytes
asm_opcode_ram = call_names
asm_macro_ram = asm_encoder_ram
asm_macro_packed_ram = emitter_imports-asm_macro_token_bytes
asm_macro_text = $a000
asm_macro_text_bytes = $1000
asm_macro_text_reu = $7000
asm_macro_map_reu = $9000
asm_macro_control_ram = buffer_ram
asm_macro_library = $c000
asm_macro_library_pages = 3
asm_macro_library_count = 2
!if asm_macro_library < asm_macro_text+asm_macro_text_bytes { !error "virtual macro inputs overlap" }
!if hosted {
    !if asm_macro_library_reu < asm_macro_map_reu+asm_macro_text_bytes { !error "macro library overlaps the source map" }
} else {
    !if asm_macro_library_reu+asm_macro_library_pages*asm_macro_library_count*$100 > asm_macro_text_reu { !error "macro libraries overlap expansion output" }
}
asm_macro_map_ram = $5c54
asm_macro_map_packed_ram = emitter_imports
asm_source_page = $5500
asm_opcode_packed_ram = compiler_key_ram-asm_opcode_token_bytes
asm_layout_ram = module_ram
asm_layout_workspace = asm_layout_ram+$300
asm_layout_end = asm_layout_ram+$400
asm_layout_packed_ram = asm_layout_end-asm_layout_token_bytes
asm_abi_ram = buffer_ram+buffer_bytes
asm_abi_end = term_archive_ram
asm_abi_packed_ram = asm_abi_end-asm_abi_token_bytes
asm_owned_ram = statement_kind
asm_owned_end = extended_ram
asm_owned_packed_ram = buffer_ram
asm_opcode_reu = phase_token_budget
term_flags = term_workspace_ram
term_products = term_flags+max_terms
term_source_lo = term_products+max_terms
term_attributes = term_source_lo+max_terms ; five-bit source page above arity bits
asm_validate_ram = parse_lookup_ram-$100
emitter_imports = parse_lookup_ram-$100 ; Parse has parked this pair before Emit uses it
record_init_helpers_ram = parse_lookup_ram+$100
asm_pointer_ram = buffer_ram
asm_record_ram = buffer_ram+$100
asm_record_scratch = body_local_initials
asm_macro_map_end = body_local_initials+$20
boot_high_stage = extended_ram
boot_stage = library_disk_ram   ; Run seed transfers before the DLL disk image installs
boot_upper_stage = parse_helpers_end
boot_mid_stage = source
phase_edit = 0
phase_parse = 1
phase_emit = 2
phase_run = 3
phase_disk = 4
phase_count = 5
!if (phase_edit <> 0) | (phase_parse <> 1) | (phase_emit <> 2) | (phase_run <> 3) | (phase_disk <> 4) { !error "packed phase tables require Edit, Parse, Emit, Run, Disk order" }
err_reu = 1
err_syntax = 2
err_limit = 3
err_link = 4
err_empty = 5
err_cache = 6
err_call_cycle = 7
err_arguments = 8
err_heap_full = 9
err_heap_handle = 10
err_heap_range = 11
err_source_io = 12
err_source_text = 13
err_source_exists = 14
err_buffer_range = 15
err_divide_zero = 16
err_unit_in_use = 17
err_source_untitled = 18
err_run_export = 19
err_ambiguous_use = 20
err_used_unit = 21
err_array_range = 22
err_pointer_range = 23
err_stack = 24
err_assembly_pending = 25     ; an assembly construct is not implemented
key_edit = 5
key_edit_error = 7
key_status = 4
key_load_dll = 9
key_load_library = 12
key_save_dll = 15
key_save_compact = 16
key_unload_dll = 21
key_reload_source = 25
key_list_dlls = 23
key_park_dll = 18
key_update_source = 11
key_run_export = 6
key_editor_find_next = 14

!macro kw .word {
    ldx #(.word-keywords)
    jsr expect_word
}
!macro try_kw .word {
    ldx #(.word-keywords)
    jsr match_word
}
!macro punctuation .char {
    lda #.char
    jsr expect_char
}
!if hosted = 0 {
* = $0801
!word basic_end
!word 10
!byte $9e
!text "4096"
!byte 0
basic_end: !word 0
}

* = $1000
!source "src/standalone.asm"
!source "src/resident.asm"
!source "src/compilerunpack.asm"
!if * > window { !error "resident code overlaps the overlay window" }

!source "src/bootstrap_unpack.asm"
!source "src/bootstrap.asm"
boot_stream:

; Seed binaries live in the PRG only for bootstrap. They are fetched back into
; the same RAM window by phase, use no private ZP, and return before any switch.
seed_editor:
!pseudopc window {
    !source "src/editor.asm"
}
end_editor:
seed_parser:
!pseudopc window {
    !source "src/parser.asm"
    !source "src/stringselect.asm"
    !source "src/uses.asm"
    !source "src/stringlookahead.asm"
    !source "src/stringcondition.asm"
    !source "src/parsepointer.asm"
    !source "src/routinelocals.asm"
    !source "src/stringcharacter.asm"
    !source "src/constantoperand.asm"
}
end_parser:
seed_emitter:
!pseudopc window {
    !source "src/emitter.asm"
asm_macro_bridge:
    !source "src/asmmacrobridge.asm"
}
end_emitter:
editor_size = end_editor-seed_editor
editor_boot_stage = source_stage_extension
editor_seed_ram = editor_boot_stage+$700
editor_arena_stage = editor_seed_ram+$100
; Stage only within the Run pairs that the decoded editor already evicts.
edit_packed_end = run_dll_ram+((window+editor_size-run_dll_ram+$1ff)/$200)*$200
parser_size = end_parser-seed_parser
emitter_size = end_emitter-seed_emitter
shell_help_descriptor = phase_count
parse_scanner_descriptor = phase_count+1
scanner_cache_descriptor = phase_count
lookup_cache_descriptor = scanner_cache_descriptor+1
high_parser_cache_descriptor = lookup_cache_descriptor+1
extra_parser_cache_descriptor = high_parser_cache_descriptor+1
flow_parser_cache_descriptor = extra_parser_cache_descriptor+1
end_parser_cache_descriptors = flow_parser_cache_descriptor+1
!if window+parser_size >= parse_packed_end { !error "parser code leaves no room for the final packed token" }
!if (parse_packed_end < run_dll_end) | (emit_packed_end < run_dll_end) { !error "compiler staging must cover the Run window" }
!if edit_packed_end > emit_packed_end { !error "packed editor exceeds the phase window" }
!if window+editor_size > edit_packed_end { !error "editor parking must cover its decoded pages" }
seed_disk:
!pseudopc window {
    !source "src/sourceio.asm"
}
end_disk:
disk_size = end_disk-seed_disk
phase_seed_delta = end_disk-seed_editor-phase_token_budget ; Disk has a separate backing address
disk_packed_end = window+((disk_size+$ff)/$100)*$100
!if disk_packed_end > library_stage_deep { !error "packed disk phase overlaps library staging" }
seed_asm_header:
!pseudopc branch_mode {
    !source "src/asmheader.asm"
}
end_asm_header:
asm_header_size = end_asm_header-seed_asm_header
!if branch_mode > asm_header_packed_ram { !error "assembly header starts within its packed input" }
!if asm_header_packed_ram+asm_header_token_bytes > declaration_names { !error "assembly header input overlaps declarations" }
asm_guard_ram = asm_body_end_hi+max_bodies
seed_asm_guard:
!pseudopc asm_guard_ram {
    !source "src/asmguard.asm"
}
end_asm_guard:
seed_asm_validate:
!pseudopc asm_validate_ram {
    !source "src/asmvalidate.asm"
}
end_asm_validate:
asm_validate_size = end_asm_validate-seed_asm_validate
!if asm_validate_ram+asm_validate_size > parse_lookup_ram { !error "discarded-body validator overlaps Parse lookups" }
asm_guard_size = end_asm_guard-seed_asm_guard
!if asm_guard_ram+asm_guard_size > extern_keys { !error "assembly tool verification overlaps typed aliases" }
seed_asm_encoder:
!pseudopc asm_encoder_ram {
    !source "src/asmencode.asm"
}
end_asm_encoder:
!if asm_encoder_ram+end_asm_encoder-seed_asm_encoder > emitter_imports { !error "assembler encoder overlaps unpacked imports" }
seed_asm_opcodes:
!pseudopc asm_opcode_ram {
    !source "src/asmopcodes.asm"
    !source "src/asmexpression.asm"
}
end_asm_opcodes:
asm_opcode_size = end_asm_opcodes-seed_asm_opcodes
asm_opcode_seed_delta = asm_opcode_size-asm_opcode_token_bytes
!if asm_opcode_ram+asm_opcode_size > compiler_key_ram { !error "assembler expressions overlap the key codec" }
seed_asm_layout:
!pseudopc asm_layout_ram {
    !source "src/asmlayout.asm"
}
end_asm_layout:
asm_layout_size = end_asm_layout-seed_asm_layout
!if asm_layout_ram+asm_layout_size > asm_state_keys { !error "layout overlaps assembly state keys" }

!if asm_layout_ram+asm_layout_size > asm_layout_workspace { !error "assembler layout overlaps branch records" }
seed_asm_abi:
!pseudopc asm_abi_ram {
    !source "src/asmabi.asm"
}
end_asm_abi:
asm_abi_size = end_asm_abi-seed_asm_abi
!if asm_abi_ram+asm_abi_size > asm_abi_end { !error "assembly ABI overlaps compiler archive helpers" }
seed_asm_owned:
!pseudopc asm_owned_ram {
    !source "src/asmowned.asm"
}
end_asm_owned:
asm_owned_size = end_asm_owned-seed_asm_owned
!if asm_owned_ram+asm_owned_size > asm_owned_end { !error "owned-reference tool exceeds its execution pair" }
seed_asm_pointer:
!pseudopc asm_pointer_ram {
    !source "src/asmpointer.asm"
}
end_asm_pointer:
asm_pointer_size = end_asm_pointer-seed_asm_pointer
!if asm_pointer_size > asm_pointer_seed_capacity { !error "pointer tool exceeds its seed capacity" }
!if asm_owned_token_bytes > buffer_bytes { !error "owned-reference staging exceeds the buffer window" }
seed_asm_record:
!pseudopc asm_record_ram {
    !source "src/asmrecord.asm"
}
end_asm_record:
asm_record_size = end_asm_record-seed_asm_record
!if asm_record_size > asm_record_seed_capacity { !error "record addressing overlay exceeds its seed capacity" }

seed_asm_macro:
!pseudopc asm_macro_ram {
    !source "src/asmmacro.asm"
}
end_asm_macro:
asm_macro_size = end_asm_macro-seed_asm_macro
!if asm_macro_ram+asm_macro_size > emitter_imports { !error "macro expansion tool exceeds the encoder loan" }
!if asm_macro_text < source+source_pages*$100 { !error "virtual assembly source overlaps raw text" }
!if hosted {
    !if asm_validate_snapshot_ram+asm_validate_token_bytes > placement_ram { !error "validator crosses the ReadyOS seed shadow" }
    !if asm_macro_snapshot_ram+asm_macro_token_bytes > asm_validate_snapshot_ram { !error "macro tool crosses the parked ReadyOS DLL range" }
} else {
    !if asm_macro_map_seed_reu+asm_macro_map_token_bytes > asm_layout_reu { !error "macro tool overlaps the standalone layout seed" }
}
seed_asm_macro_map:
!pseudopc asm_macro_map_ram {
    !source "src/asmmacromap.asm"
}
end_asm_macro_map:
asm_macro_map_size = end_asm_macro_map-seed_asm_macro_map
!if asm_macro_map_ram < asm_opcode_ram+asm_opcode_size { !error "macro map overlaps opcode tools" }
!if asm_macro_map_ram+asm_macro_map_size > compiler_key_ram { !error "macro map overlaps compiler key codec" }
seed_parse_scanner:
!pseudopc parse_scanner_ram {
    !source "src/parsescan.asm"
    !source "src/recordshape.asm"
    !source "src/recordlayout.asm"
}
end_parse_scanner:
seed_parse_lookup:
!pseudopc parse_lookup_ram {
    !source "src/parselookup.asm"
    !source "src/widenoperand.asm"
    !source "src/recordfields.asm"
}
end_parse_lookup:
parse_scanner_size = end_parse_scanner-seed_parse_scanner
parse_lookup_size = end_parse_lookup-seed_parse_lookup
asm_encoder_size = end_asm_encoder-seed_asm_encoder
parse_scanner_offset = seed_parse_scanner-seed_editor-phase_seed_delta-asm_header_size-asm_guard_size-asm_validate_size-asm_encoder_size-asm_opcode_seed_delta-asm_layout_size-asm_abi_size-asm_owned_size-asm_pointer_size-asm_record_size-asm_macro_size-asm_macro_map_size
scanner_packed_end = call_names+$100 ; call records are still empty when Parse enters
scanner_packed_ram = scanner_packed_end-scanner_token_bytes
compiler_seed_delta = phase_seed_delta+asm_header_size+asm_guard_size+asm_validate_size+asm_encoder_size+asm_opcode_seed_delta+asm_layout_size+asm_abi_size+asm_owned_size+asm_pointer_size+asm_record_size+asm_macro_size+asm_macro_map_size+parse_scanner_size+parse_lookup_size-scanner_token_bytes
!if scanner_packed_ram < parse_scanner_ram { !error "packed scanner overlaps the candidate header" }
!if scanner_packed_end > compiler_key_ram { !error "packed scanner overlaps the key codec" }
!if parse_scanner_ram+parse_scanner_size > call_names { !error "Parse scanner overlaps packed call keys" }
!if parse_lookup_ram+parse_lookup_size > record_init_helpers_ram { !error "Parse lookups overlap declaration helpers" }
!if end_editor-seed_editor > window_pages*$100 { !error "editor overlay too large" }
!if (emit_pascal_end > branch_mode) | (window+emitter_size > load_stage) { !error "emitter code overlaps branch modes or live Parse data" }
!if statement_code+max_statements > term_low { !error "statement destinations overlap expression terms" }
!if emitter_imports+max_imports*17 > parse_lookup_ram { !error "unpacked imports overlap Parse lookups" }
!if branch_end+max_statements > externs { !error "branch ends overlap routine destinations" }
!if branch_target+max_statements > array_initial_upper { !error "branch targets overlap the upper initializer" }
!if body_entry_pages+max_bodies > term_low { !error "routine destinations overlap terms" }
!if (array_initial_upper < var_names) | (array_initial_upper+$100 > placement_ram) { !error "upper initializer must be in DLL RAM parked by Parse" }
!if import_pack_work+max_imports*18 > initial_work { !error "import packing scratch overlaps scalar initializers" }
!if end_emitter-seed_emitter > window_pages*$100 { !error "emitter overlay too large" }
!if execution_page_flags+execution_pages > near_vars { !error "linker state overlaps near variables" }
!if module_deps+max_modules > far_var_ram { !error "DLL directory overlaps far variable code" }
!if window+end_disk-seed_disk > library_stage_window { !error "disk overlay overlaps library staging" }
!if max_modules <> 8 { !error "review library staging for the new slot count" }
!if library_stage_window+$900 > cache_move_stage { !error "library staging overlaps cache move workspace" }
!if cache_move_stage+$100 > library_stage_terms { !error "library staging overlaps cache move workspace" }
!if library_stage_terms+$300 > meta { !error "library staging overlaps object metadata" }
!if library_stage_compiler < object_extension+$100 { !error "library staging overlaps object pages" }
!if library_stage_compiler+$300 > reloc_work { !error "library staging overlaps relocation scratch" }
!if library_filenames < library_stage_compiler+$300 { !error "library names overlap staged objects" }
!if library_filenames+max_modules*32 > reloc_work { !error "library names overlap relocation scratch" }
!if library_filenames+max_modules*32 > compiler_key_ram { !error "library names overlap compiler key code" }
!if window+end_disk-seed_disk > library_stage_deep { !error "disk overlay overlaps deep staging" }
!if library_stage_deep+$300 > library_stage_window { !error "deep staging overlaps the first library frame" }
!if library_stage_upper < parse_helpers_end { !error "upper library frame overlaps parser helpers" }
!if library_stage_upper+$200 <> extended_ram { !error "deep frame must cross only the first fixed upper pair" }
!if (parse_helpers_end <> library_stage_upper) | (upper_run_pairs-parse_helpers_pairs <> 1) { !error "statement pair aperture must match the Run pool" }
!if var_names+$100 <> parse_metadata_ram { !error "Parse variable records must share the parked low workspace" }
!if parse_helpers_ram+2*upper_run_pairs*$100 > extended_ram { !error "borrowed upper pairs overlap fixed DLLs" }
!if (parse_helpers_end-parse_helpers_ram) & $1ff { !error "parser helper extent splits a borrowed pair" }
!if banked_run_ram_end > array_code_ram { !error "banked execution pairs overlap runtime array helpers" }
!if end_disk-seed_disk > window_pages*$100 { !error "disk overlay too large" }
!if window+window_pages*$100 > load_stage { !error "overlay and source overlap" }
!if run_dll_end > library_stage_window { !error "Run DLLs overlap library staging" }
!if run_dll_end > string_concat_buffer { !error "Run DLLs overlap string concatenation scratch" }
!if <string_concat_buffer { !error "string concatenation scratch must be page aligned" }
!if string_character_buffer+2 > compiler_key_ram { !error "string staging overlaps always-resident call helpers" }
!if module_ram+single_execution_pages*$100 > placement_ram { !error "DLL pages overlap placement code" }
!if single_execution_pages/2+upper_execution_pairs < max_modules+1 { !error "insufficient wide execution pairs" }
!if cache_extension_halves <> max_modules { !error "cache extension mask must cover every half page" }

!if max_packed_relocs*2 > $100 { !error "relocation work area exceeds one page" }
!if max_packed_relocs > 127 { !error "relocation byte cursor would wrap" }
!if <meta <> 0 { !error "metadata must be page aligned" }
!if relocs+max_relocs*2 <> meta+$100 { !error "object metadata size mismatch" }
!if cursor < reloc_work { !error "parser locals overlap live metadata" }
!if parser_scratch_end > resolved_lo { !error "parser locals exceed the idle relocation records" }
!if extern_keys+max_imports*17 > array_initial_upper { !error "typed aliases exceed their borrowed page" }
!if max_imports*17 > $100 { !error "import emitter index overflow" }
!if imports+inline_imports*19 > meta+$100 { !error "every import needs room for a relocation" }
!if max_imports >= rel_second_page { !error "import ID overlaps relocation flags" }

!if <provider_ram <> 0 { !error "provider RAM must be page aligned" }
!if placement_ram+$100 > provider_ram { !error "placement code overlaps providers" }
!if library_stack_names+max_modules*8 > module_ram { !error "library walk names overlap DLL pages" }
!if validation_work_end > source_filename { !error "linker workspace overlaps source filename" }

seed_heap_code:
!pseudopc heap_ram {
    !source "src/heap.asm"
}
end_heap_code:
!if end_heap_code-seed_heap_code > heap_code_pages*$100 { !error "heap code exceeds its REU extent" }
!if end_heap_alloc-heap_alloc > $ff { !error "heap allocator slice exceeds a single DMA length byte" }
!if end_heap_word-heap_read > $ff { !error "heap word slice exceeds a single DMA length byte" }
!if end_heap_transfer-heap_transfer > $ff { !error "heap transfer slice exceeds a single DMA length byte" }
!if declaration_shapes+max_named_declarations*4 > cache_move_stage+$100 { !error "named declarations exceed parser scratch page" }
!if array_span_hi+max_vars > cache_move_stage { !error "source offsets or array shapes overlap the parser constant table" }
!if import_source_hi+max_imports > body_start { !error "source offsets overlap body records" }
!if state_bodies+max_bodies > statement_code_page { !error "body records overlap statement addresses" }
!if asm_body_end_hi+max_bodies > branch_target { !error "assembly spans overlap the next statement lane" }
!if asm_parameters+max_bodies*max_args*8 > term_high+max_terms { !error "assembly parameters exceed the term workspace" }
!if editor_scratch_end > export_source_lo { !error "editor locals overlap export locations" }
!if (emitter_scratch_end > body_marks) | (body_marks+max_bodies > export_source_lo) { !error "reachability exceeds Emit scratch" }
!if disk_scratch_end > export_source_lo { !error "disk locals exceed their workspace" }
!if source_paging_hint+1 > reloc_work { !error "routine handoff overlaps parser locals" }
!if cache_move_stage+$100 > externs { !error "cache move staging overlaps alias names" }
!if externs+max_imports*8 > term_low { !error "alias names overlap term records" }
!if object_extension+$100 > call_names { !error "canonical extension overlaps call names" }
!if source_extension <> parse_helpers_ram { !error "source extension must begin at the borrowed Run pairs" }
!if source_stage_end > compiler_key_ram { !error "text load staging overlaps compiler key helpers" }
!if source_stage_extension+source_extension_pages*$100 > source { !error "extended text staging overlaps the source buffer" }
!if source+source_pages*$100 > extended_ram { !error "source window overlaps fixed DLL execution pairs" }
!if (asm_abi_snapshot_ram < window) | (<asm_abi_ram) | (<asm_abi_end) { !error "assembler ABI backing or buffer loan crosses a protected range" }
!if source_reu_end > buffer_backing_reu { !error "parked source overlaps REU buffer backing" }
!if term_workspace_ram < extended_ram { !error "term workspace must occupy an upper DLL pair" }
!if term_attributes+max_terms > emitter_imports { !error "term lanes overlap unpacked imports" }
!if (array_initial_work < module_ram) | (array_initial_work+$100 > var_names) { !error "lower initializer must borrow a low DLL page outside the Parse workspace" }
!if extended_end > array_gate_ram { !error "extended DLL pages overlap array gates" }
!if (max_call_keys <= primary_call_keys) | (max_call_keys > max_terms) { !error "call-key budget must fit the term budget" }
!if overflow_call_end > array_initial_work { !error "overflow call keys overlap the lower initializer" }
!if (max_statements >= branch_return_tag) | (branch_return_tag+max_bodies >= loop_outside) { !error "statement indices overlap branch or loop sentinels" }
!if var_count+2 > body_stmts { !error "variable counters overlap body statement ranges" }
!if end_heap_transfer > buffer_code_ram { !error "heap code overlaps buffer code" }
!if pending_closure+1 > module_exports { !error "heap and activation state overlap export directory" }
!if heap_state_end > runnable_closures { !error "heap state overlaps activation state" }
!if module_exports_end > link_error_name { !error "export directory overlaps linker state" }

!if far_var_bytes > $100 { !error "far variable state exceeds one page" }

!if statement_mid+max_statements > extended_ram { !error "statement records overlap the first extended DLL pair" }
!if statement_workspace <> extended_ram+$200 { !error "statement workspace must start at the second upper DLL pair" }
!if term_kind+max_terms > term_workspace_ram { !error "statement and term tables overlap" }


; Buffer provider code is shared. The data pages are private to each DLL.
seed_buffer_code:
!pseudopc buffer_code_ram {
    !source "src/buffer.asm"
}
end_buffer_code:
buffer_gates = buffer_gates_ram
buffer_gate_size = 4*max_modules*4
buffer_gate_image = buffer_gates+buffer_gate_size
seed_buffer_gates:
!pseudopc buffer_gate_image {
    !source "src/buffergates.asm"
}
end_buffer_gates:
!if run_dll_ram < buffer_code_ram+end_buffer_code-seed_buffer_code { !error "Run DLLs overlap buffer code" }
shell_help:
    !text "F1 BUILD F3 RUN F5 CLEAR F7 QUIT",13
    !text "F6",msg_release," RAM F8 NEXT ",msg_unit,13
    !text "F2 ",msg_load," ",msg_source," F4 SAVE ",msg_source,13
    !text msg_ctrl,"I ",msg_load," ",msg_dll,msg_ctrl,"O SAVE DLL",13
    !text msg_ctrl,"L ",msg_load," ",msg_library," ",msg_ctrl,"E EDIT ",msg_source,13
    !text msg_ctrl,"R",msg_release," ",msg_dll,msg_ctrl,"U UN",msg_load," DLL",13
    !text msg_ctrl,"D STATUS ",msg_ctrl,"G GO TO ERROR",13
    !text msg_ctrl,"W LIST DLLS "
    !text msg_ctrl,"K UPDATE ",msg_source,13,msg_ctrl,"Y RE",msg_load," ",msg_source
    !text " ",msg_ctrl,"F RUN EX",msg_port,13,0
end_shell_help:
shell_help_offset = shell_help-seed_editor-compiler_seed_delta
shell_help_size = end_shell_help-shell_help
shell_help_token_bytes = $9b
shell_help_packed_ram = load_stage+$100
shell_help_delta = shell_help_size-shell_help_token_bytes
!if shell_help_size > $ff { !error "shell help exceeds the printer index" }
!if shell_help_packed_ram+shell_help_token_bytes > source_stage_end { !error "packed shell help exceeds idle source load staging" }
buffer_zero_seed: !byte 0       ; fixed REU source for clearing RAM pages
seed_far_counter: !word 0       ; mutable Far state after boot
end_provider_code:
far_counter_reu = seed_far_counter-seed_editor-compiler_seed_delta-shell_help_delta
main_seed_size = end_provider_code-seed_editor-compiler_seed_delta-shell_help_delta
heap_seed_offset = seed_heap_code-seed_editor-compiler_seed_delta
buffer_seed_offset = seed_buffer_code-seed_editor-compiler_seed_delta
buffer_gate_seed_offset = seed_buffer_gates-seed_editor-compiler_seed_delta
zero_seed_offset = buffer_zero_seed-seed_editor-compiler_seed_delta-shell_help_delta

; The unused tail of the far-variable page holds the raw Run overlay.
seed_runner:
!pseudopc window {
    !source "src/runner.asm"
    !source "src/stridebounds.asm"
}
end_runner:
end_tail_seed:
!if window+end_runner-seed_runner > heap_ram { !error "runner overlaps lazy heap code" }
seed_library:
!pseudopc library_disk_ram {
    !source "src/librarydisk.asm"
    !source "src/objectio.asm"
    !source "src/libraryframe.asm"
    !source "src/arraypublish.asm"
    !source "src/storepointer.asm"
}
end_library_seed:
library_seed_size = end_library_seed-seed_library
!if library_disk_ram+library_seed_size > library_disk_limit { !error "library disk code overlaps ReadyOS shim" }
seed_compiler_high:
!pseudopc compiler_high_ram {
    !source "src/scanradix.asm"
    !source "src/declarations.asm"
    !source "src/conditionchains.asm"
    !source "src/arrayparse.asm"
    !source "src/subscripts.asm"
    !source "src/recordlookup.asm"
    !source "src/sourcepaging.asm"
; A state variable's reader and writer share one declaration location.
record_export_source:
    lda interface_offset
    sta export_source_lo,x
    lda interface_offset+1
    sta export_source_hi,x
    rts

}
end_compiler_high:
compiler_high_size = end_compiler_high-seed_compiler_high
borrowed_pointer_ram = array_code_ram-$23
!if borrowed_pointer_ram < banked_run_ram_end { !error "borrowed pointer resolver overlaps DLL execution RAM" }
!if compiler_high_ram+compiler_high_size > borrowed_pointer_ram { !error "high compiler code overlaps borrowed pointer resolver" }
!if parser_helpers_reu+compiler_high_size > $10000 { !error "parser helpers cross their REU bank" }
seed_borrowed_pointer:
!pseudopc borrowed_pointer_ram {
    !source "src/borrowpointer.asm"
}
end_borrowed_pointer:
!if borrowed_pointer_ram+end_borrowed_pointer-seed_borrowed_pointer > array_code_ram { !error "borrowed pointer resolver overlaps array helpers" }
seed_array_code:
!pseudopc array_code_ram {
    !source "src/arrays.asm"
    !source "src/callsignature.asm"
    !source "src/strideoffset.asm"
}
end_array_code:
seed_array_gates:
!pseudopc array_gate_ram {
    !source "src/arraygates.asm"
}
end_array_gates:
seed_array_wide:
!pseudopc array_wide_ram {
    !source "src/arraywide.asm"
}
end_array_wide:
seed_array_image:
!pseudopc array_image_ram {
    !source "src/arrayimage.asm"
}
end_array_image:
seed_array_reference:
!pseudopc array_reference_ram {
    !source "src/arrayreference.asm"
    !source "src/refparse.asm"
    !source "src/arraywork.asm"
    !source "src/termlocation.asm"
}
end_array_reference:
array_reference_size = end_array_reference-seed_array_reference
seed_for_parser:
!pseudopc for_parser_ram {
    !source "src/parsefor.asm"
; The compiler bank provides the retry and extended-source paths.
compile_parse:
    jsr overlay_load
!if hosted {
    ldx parser_helpers_bank
    inx
    bne +
    jmp window
+
}
    jmp compile_backed
}
end_for_parser:
for_parser_size = end_for_parser-seed_for_parser
seed_parse_helpers:
!pseudopc parse_helpers_ram {
    !source "src/parsehelpers.asm"
    !source "src/parsecase.asm"
    !source "src/parseboolvalue.asm"
    !source "src/constants.asm"
    !source "src/stringparse.asm"
    !source "src/operandwidth.asm"
    !source "src/recorddecl.asm"
    !source "src/recordarray.asm"
    !source "src/arrayoperand.asm"
    !source "src/recordindex.asm"
    !source "src/localfor.asm"
}
end_parse_helpers:
; These destinations overlap the launch image. Decode them after the
; stream cursor has passed their final addresses.
seed_placement:
!pseudopc placement_ram {
    !source "src/placement.asm"
!if hosted {
    !source "src/readyos_high.asm"
}
}
end_placement:
seed_provider_names:
!pseudopc module_exports_end {
    !source "src/providernames.asm"
}
end_provider_names:
; Fixed counter code and the adjacent string and scanner helpers share
; one cold block. Counter state is initialized only on first use.
seed_counter_helpers:
!pseudopc provider_ram {
    !source "src/counters.asm"
    !source "src/stringcopy.asm"
    !source "src/scannerload.asm"
compiler_window_limit:
    inc term_paging
    jmp limit
}
end_counter_helpers:
!if provider_ram+end_counter_helpers-seed_counter_helpers > aggregate_declarations_ram { !error "counter helpers overlap aggregate declarations" }
seed_aggregate_declarations:
!pseudopc aggregate_declarations_ram {
    !source "src/arraydecl.asm"
    !source "src/runproviders.asm"
    !source "src/stringname.asm"
!if hosted {
stage_macro_control_seed:
    ; An unparked source can occupy this shadow until the app suspends.
    ldx #phase_run
    jsr sync_source_extension
    lda #>asm_header_snapshot_ram
    ldy #>(asm_macro_map_snapshot_ram+$100-asm_header_snapshot_ram)
    jmp stage_compiler_seeds
}
}
end_aggregate_declarations:
!if aggregate_declarations_ram+end_aggregate_declarations-seed_aggregate_declarations > string_compare_ram { !error "aggregate declarations overlap string comparison" }
seed_string_compare:
!pseudopc string_compare_ram {
    !source "src/stringcompare.asm"
}
end_string_compare:
!if string_compare_ram+end_string_compare-seed_string_compare > heap_state { !error "string comparison overlaps heap provider state" }
seed_far_helpers:
!pseudopc far_var_ram {
    !source "src/farvars.asm"
    !source "src/scancondition.asm"
    !source "src/emitstoragetype.asm"
finish_body_records:
    bit term_paging
    bpl +
    jmp archive_body_records
+   rts
}
end_far_helpers:
!if far_var_ram+end_far_helpers-seed_far_helpers > buffer_ram { !error "far helpers overlap private buffers" }
seed_compiler_keys:
!pseudopc compiler_key_ram {
    !source "src/parsecallkey.asm"
    !source "src/stringoperands.asm"
}
end_compiler_keys:
seed_record_init_helpers:
!pseudopc record_init_helpers_ram {
    !source "src/recordinitrows.asm"
}
end_record_init_helpers:
seed_app_high:
!pseudopc app_high_ram {
    !source "src/parseflow.asm"
    !source "src/parseexit.asm"
    !source "src/extensionplacement.asm"
    !source "src/booleanconstants.asm"
    !source "src/conditionwidth.asm"
}
end_app_high:
seed_term_archive:
!pseudopc term_archive_ram {
    !source "src/termarchive.asm"
    !source "src/editarena.asm"
unpack_asm_header:
    jsr checksum_asm_header
    bne +
    jmp unpack_two_staged_blocks
+   lda #err_reu
    jmp abort
}
end_term_archive:
!if term_archive_ram+end_term_archive-seed_term_archive > source { !error "compiler archive helpers overlap the source buffer" }
seed_edit_extension:
!pseudopc window+editor_size {
    !source "src/editmodal.asm"
}
end_edit_extension:
editor_cached_size = editor_size+end_edit_extension-seed_edit_extension
!if editor_boot_stage+editor_cached_size > editor_seed_ram { !error "editor cache staging overlaps its installer" }
!if window+editor_cached_size > edit_packed_end { !error "cached editor exceeds Edit's Run parking range" }
seed_editor_installer:
!pseudopc editor_seed_ram {
    !source "src/editcache.asm"
}
end_editor_installer:
!if editor_seed_ram+end_editor_installer-seed_editor_installer > editor_arena_stage { !error "editor installer overlaps its arena seed" }
seed_editor_arena:
!pseudopc array_upper_ram {
    !source "src/editreu.asm"
    !source "src/parsearena.asm"
}
end_editor_arena:
editor_arena_size = end_editor_arena-seed_editor_arena
!if editor_arena_size > $ff { !error "editor arena seed exceeds one page" }
!if editor_arena_stage+$100 > term_archive_ram { !error "editor arena staging overlaps archive helpers" }
!if (edit_arena_reu & $ff) | (edit_arena_reu+array_arena_bytes > $10000) { !error "editor arena crosses its REU bank" }
!if array_upper_ram+array_arena_bytes <> compiler_high_ram { !error "editor loan must cover exactly the aggregate arena" }
!if parse_source_arena+source_extension_pages*$100 > compiler_high_ram { !error "extended source exceeds the aggregate arena" }
!if hosted = 0 {
    !if edit_arena_reu+array_arena_bytes > body_archive_bank1_reu { !error "editor loan overlaps the routine archive" }
}
app_high_size = end_app_high-seed_app_high
app_high_pages = (app_high_size+$ff)/$100
!if high_run_end > choose_extension { !error "Run pairs overlap the resident extension allocator" }
!if high_run_end-app_high_ram > app_high_size { !error "flow cache extends past initialized code" }
!if (high_run_end-app_high_ram) & $1ff { !error "high flow cache splits a Run pair" }
!if app_high_ram+app_high_size > app_high_end { !error "app high helpers overlap I/O" }
!if host_high_stage+app_high_pages*$100 > compiler_key_ram { !error "staged high helpers overlap the compiler key codec" }
!if window+parser_size > branch_mode { !error "Parse overlaps return-flow links" }
!if routine_local_types+max_routine_locals > argument_end { !error "routine locals overlap argument endpoints" }
!if array_origin_hi+max_vars > body_local_initials { !error "arrays overlap local frame initializers" }
!if body_local_initials+max_bodies*2*max_routine_locals > parse_metadata_ram { !error "routine initializers overlap body metadata" }
!if body_local_counts+max_bodies > extended_ram { !error "frame sizes overlap first extended DLL pair" }
record_init_helpers_size = end_record_init_helpers-seed_record_init_helpers
parse_lookup_cache_size = $100+record_init_helpers_size
!if record_init_helpers_ram+record_init_helpers_size > extended_end { !error "declaration helpers exceed their borrowed page" }
!if compiler_key_ram+end_compiler_keys-seed_compiler_keys > initial_work { !error "compiler key code overlaps initializer storage" }
!if end_placement-seed_placement > $ff { !error "placement code exceeds its CPU page" }
!if array_init_present+1 > parse_metadata_ram { !error "array descriptors overlap parse metadata" }
!if object_typed_pointer+2*(term_strided_record-term_pointer_read) <> object_strided_record { !error "strided access version is out of order" }
!if object_typed_pointer+2*(term_strided_pointer-term_pointer_read) <> object_strided_pointer { !error "strided pointer version is out of order" }
parse_helpers_size = end_parse_helpers-seed_parse_helpers
!if parse_helpers_ram+parse_helpers_size > parse_helpers_end { !error "extra parser code overlaps compiler scratch" }
!if (<boot_stage)|(<boot_upper_stage) { !error "cold staging must be page aligned" }
!if boot_high_stage+library_disk_ram-compiler_high_ram > parse_lookup_ram { !error "cold high staging overlaps parked Parse lookup memory" }
!if parse_helpers_end > boot_stage { !error "cold staging overlaps the Parse helper destination" }
!if boot_mid_stage+array_upper_ram-for_parser_ram > source_extension { !error "cold BASIC helper staging exceeds source pages" }
!if boot_upper_stage+$200 > extended_ram { !error "cold upper helper staging exceeds the source aperture" }
!if record_init_helpers_ram+$100 <> array_gate_ram { !error "upper bootstrap copy expects adjacent destinations" }
!if parser_helpers_reu+compiler_high_size > parse_helpers_reu { !error "parser helper images overlap in REU" }
!if (<parser_helpers_reu)|(<parse_helpers_reu)|(<compiler_high_ram)|(<parse_helpers_ram) { !error "both parser helper transfers must be page aligned" }
!if parse_helpers_reu+parse_helpers_size > $10000 { !error "extra parser helpers cross their REU bank" }
!if parse_helpers_reu+parse_helpers_size > emit_cache_reu { !error "parser helpers overlap decoded emitter cache" }
!if emit_cache_reu+emitter_size > parse_cache_reu { !error "decoded emitter overlaps decoded parser cache" }
!if parse_cache_reu+parser_size > edit_cache_reu { !error "decoded parser overlaps decoded editor cache" }
!if edit_cache_reu+editor_cached_size > disk_cache_reu { !error "decoded editor overlaps decoded disk cache" }
!if disk_cache_reu+disk_size > scanner_cache_reu { !error "decoded disk phase overlaps the scanner cache" }
!if scanner_cache_reu+parse_scanner_size > lookup_cache_reu { !error "decoded scanner overlaps Parse lookup cache" }
!if lookup_cache_reu+parse_lookup_cache_size > compiler_cache_end { !error "decoded lookups exceed the compiler cache" }
!if compiler_cache_end > cache_overflow_reu { !error "compiler cache overlaps overflow DLL pages" }
!if buffer_backing_reu+max_modules*buffer_bytes > $10000 { !error "buffer backing crosses the compiler REU bank" }
!if (<parse_flow_reu) | (parse_flow_reu+high_run_end-app_high_ram > $10000) { !error "high flow cache crosses the compiler REU bank" }
!if (<body_archive_reu) | (body_archive_reu+body_archive_bank0_slots*body_archive_stride > $10000) { !error "routine archives cross the compiler REU bank" }
!if hosted = 0 {
    !if (<body_archive_bank1_reu) | (body_archive_bank1_reu+(max_bodies-body_archive_bank0_slots)*body_archive_stride > $10000) { !error "routine archives cross standalone bank one" }
    !if body_archive_reu+body_archive_bank0_slots*body_archive_stride > asm_encoder_reu { !error "standalone archives overlap the assembler and Disk seeds" }
    !if disk_seed_reu+disk_seed_capacity > $10000 { !error "standalone Disk seed crosses its REU bank" }
    !if asm_abi_reu+asm_abi_token_bytes > asm_owned_reu { !error "assembly ABI and owned-reference seeds overlap" }
    !if asm_record_reu+asm_record_seed_capacity > asm_validate_reu { !error "record and validator seeds overlap" }
    !if asm_validate_reu+asm_validate_token_bytes > asm_initializer_reu { !error "validator seed overlaps initializer backing" }
    !if asm_owned_reu+asm_owned_token_bytes > asm_pointer_reu { !error "owned-reference and pointer seeds overlap" }
    !if asm_pointer_reu+asm_pointer_size > asm_record_reu { !error "pointer seed overlaps record addressing" }
    !if asm_record_reu+asm_record_size > asm_initializer_reu { !error "record seed overlaps initializer scratch" }
    !if asm_initializer_reu+$100 > edit_arena_reu { !error "initializer scratch overlaps the Edit arena" }
}
!if source_pages*$100 > body_archive_bank0_slots*body_archive_stride { !error "editor text transfer exceeds the routine archive" }
!if 9*max_terms+6*max_statements > body_archive_stride { !error "routine records exceed their REU slot" }
!if (buffer_backing_reu & $ff) | (>buffer_ram & (max_modules*buffer_pages-1)) { !error "buffer pages are misaligned" }
!if (<emit_cache_reu)|(<parse_cache_reu)|(<edit_cache_reu)|(<disk_cache_reu)|(<scanner_cache_reu)|(<lookup_cache_reu) { !error "decoded overlays must be page aligned" }
!if for_parser_ram+for_parser_size > array_reference_ram { !error "counted-loop parser overlaps reference helpers" }
!if end_array_code-seed_array_code > $ff { !error "array helper exceeds one page" }
!if end_array_gates-seed_array_gates > $ff { !error "array gates exceed one page" }
!if array_gate_ram+$100 > $a000 { !error "array gates overlap BASIC ROM" }
!if end_provider_names-seed_provider_names+module_exports_end > link_error_name { !error "provider lookup tables overlap linker state" }
!if end_array_wide-seed_array_wide > $100 { !error "wide array helper exceeds one page" }
!if end_array_image-seed_array_image > $ff { !error "array initializer helper exceeds one page" }
!if array_image_ram+$100 > array_wide_ram { !error "array initializer helper overlaps wide array helper" }
!if array_reference_ram+end_array_reference-seed_array_reference > array_image_ram { !error "reference code overlaps array initializer code" }
!if array_wide_ram+$100 > array_upper_ram { !error "wide array helper overlaps upper backing" }
!if array_upper_ram+max_modules*$100 > array_data_ram { !error "upper array backing overlaps lower backing" }
!if array_data_ram+max_modules*$100 > compiler_high_ram { !error "array state overlaps compiler helpers" }
!if array_code_ram+$100 > library_disk_ram { !error "array code overlaps DLL disk code" }
seed_asm_macro_control:
!pseudopc asm_macro_control_ram {
    !source "src/asmmacrocontrol.asm"
    !source "src/asmmacrolibrary.asm"
    !source "src/asmreach.asm"
    asm_macro_control_code_size = *-asm_macro_control_ram
    !fill asm_macro_control_pages*$100-asm_macro_control_code_size,0
}
end_asm_macro_control:
asm_macro_control_size = end_asm_macro_control-seed_asm_macro_control
!if asm_macro_control_size > asm_macro_control_pages*$100 { !error "macro control exceeds its temporary loan" }
!if asm_macro_control_ram+asm_macro_control_pages*$100 > $8000 { !error "macro control exceeds DLL buffer pages" }
!if array_upper_ram+asm_macro_control_size > array_data_ram { !error "cold macro control staging overlaps lower array data" }
!if hosted {
    !if asm_macro_library_reu+asm_macro_library_pages*asm_macro_library_count*$100 > readyos_tail { !error "macro libraries overlap the app tail" }
    !if asm_header_snapshot_ram+asm_header_token_bytes > asm_macro_control_snapshot_ram { !error "assembly header shadow overlaps macro control" }
    !if asm_macro_map_snapshot_ram <> parse_lookup_ram { !error "macro seed shadows must be contiguous" }
    !if asm_macro_map_snapshot_ram+$100 > record_init_helpers_ram { !error "macro map seed overlaps record initialization helpers" }
    !if asm_macro_map_token_bytes > $100 { !error "macro map seed exceeds its shadow page" }
    !if asm_macro_map_reu < asm_macro_control_snapshot_ram-$1000+asm_macro_control_pages*$100 { !error "macro map overlaps control seed" }
} else {
    !if asm_macro_map_seed_reu+asm_macro_map_token_bytes > asm_macro_control_reu { !error "macro map overlaps control seed" }
    !if asm_macro_control_reu+asm_macro_control_pages*$100 > asm_layout_reu { !error "macro control seed overlaps assembly Layout" }
}

; The packer writes the main REU seed as a prefix, then a compressed stream.
; The first compressed block is staged for REU before RAM installation.
boot_manifest:
!word boot_stream, seed_editor, end_provider_code-seed_editor
!word boot_stage, seed_runner, end_tail_seed-seed_runner
!word library_disk_ram, seed_library, library_seed_size
!word boot_high_stage, seed_compiler_high, compiler_high_size
!word boot_high_stage+borrowed_pointer_ram-compiler_high_ram, seed_borrowed_pointer, end_borrowed_pointer-seed_borrowed_pointer
!word boot_high_stage+array_code_ram-compiler_high_ram, seed_array_code, end_array_code-seed_array_code
!word boot_upper_stage+$100, seed_array_gates, end_array_gates-seed_array_gates
!word boot_mid_stage+array_wide_ram-for_parser_ram, seed_array_wide, end_array_wide-seed_array_wide
!word boot_mid_stage+array_image_ram-for_parser_ram, seed_array_image, end_array_image-seed_array_image
!word boot_mid_stage+array_reference_ram-for_parser_ram, seed_array_reference, array_reference_size
!word boot_mid_stage+for_parser_ram-for_parser_ram, seed_for_parser, for_parser_size
!word parse_helpers_ram, seed_parse_helpers, parse_helpers_size
!word placement_ram, seed_placement, end_placement-seed_placement
!word module_exports_end, seed_provider_names, end_provider_names-seed_provider_names
!word provider_ram, seed_counter_helpers, end_counter_helpers-seed_counter_helpers
!word aggregate_declarations_ram, seed_aggregate_declarations, end_aggregate_declarations-seed_aggregate_declarations
!word string_compare_ram, seed_string_compare, end_string_compare-seed_string_compare
!word far_var_ram, seed_far_helpers, end_far_helpers-seed_far_helpers
!word compiler_key_ram, seed_compiler_keys, end_compiler_keys-seed_compiler_keys
!word boot_upper_stage, seed_record_init_helpers, record_init_helpers_size
!word app_high_ram, seed_app_high, app_high_size
!word term_archive_ram, seed_term_archive, end_term_archive-seed_term_archive
!word editor_boot_stage+editor_size, seed_edit_extension, end_edit_extension-seed_edit_extension
!word editor_seed_ram, seed_editor_installer, end_editor_installer-seed_editor_installer
!word editor_arena_stage, seed_editor_arena, editor_arena_size
!word array_upper_ram, seed_asm_macro_control, asm_macro_control_size
end_boot_manifest:
!if main_seed_size > cache_first_page*$100 { !error "main REU seed overlaps DLL cache slots" }
!if tail_seed_reu+end_tail_seed-seed_runner > reu_bytes { !error "runner seed exceeds the far-state tail" }
!if buffer_ram+max_modules*buffer_bytes > $8000 { !error "DLL buffer pages exceed reserved RAM" }

!if (source & $fff) | (source_pages > 32) { !error "source offsets must fit in the aligned source window" }
!if (buffer_gates_ram < run_dll_end) | (buffer_gate_image+end_buffer_gates-seed_buffer_gates > string_concat_buffer) { !error "buffer gates overlap Run memory" }
!if end_buffer_gates-seed_buffer_gates > $ff { !error "buffer gates exceed one DMA slice" }

!if <variable_imports <> 0 { !error "external variable keys must be page aligned" }
!if (variable_imports <> extended_ram) | (variable_imports+max_vars*17 > statement_workspace) { !error "external variable keys must fit in the first upper execution pair" }
!if max_terms >= $ff { !error "term indexes overlap the pending body marker" }
!if private_names+max_bodies*8 > state_bodies { !error "routine names overlap state export bodies" }
!if term_high+max_terms > meta { !error "term operand lanes overlap canonical metadata" }
!if body_count+1 > private_names { !error "body count overlaps private names" }
!if import_pack_work+max_imports*18 > compiler_key_ram { !error "import packing overlaps compiler key code" }
