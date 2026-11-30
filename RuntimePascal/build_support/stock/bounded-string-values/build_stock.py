"""Assemble the bounded-string Run loan against a signed compiler layout."""

from pathlib import Path
from re import search, subn
from runpy import run_path
from shutil import copyfile
from struct import pack
from subprocess import run


HERE = Path(__file__).resolve().parent


def configure_run_loan(stage, readyos, *, signature_preview=False):
    main = stage / "src/main.asm"
    loan = """
; The existing indexed Run loan ends where the frame worker begins.
string_value_checkout_ram = indexed_run_end-$6a
string_value_floor = indexed_run_end-2
string_value_floor_high = string_concat_limit
string_value_stock_stage = meta-$100
!ifdef native_fixed_array_admission {
    string_value_stock_bytes = $300
    fixed_array_bundle_checkout_ram = string_value_stock_stage+string_value_stock_bytes
} else {
    string_value_stock_bytes = $200
}
; Emit uses the same Run entries on either host. Check these addresses
; against the assembled payload before sealing it.
string_value_reserve_entry = string_concat_buffer+$07
string_value_release_entry = string_concat_buffer+$4d
string_value_snapshot_entry = string_concat_buffer+$6b
indexed_string_stock_start = meta-$300
indexed_string_stock_end = string_value_stock_stage+string_value_stock_bytes
indexed_string_stock_bytes = indexed_string_stock_end-indexed_string_stock_start
!if hosted {
    ; Use low phase scratch before the routine archive and Parse snapshot.
    indexed_string_stock_reu = asm_macro_text_reu
    !ifndef native_fixed_array_admission {
        !if indexed_string_stock_reu+indexed_string_stock_bytes > body_archive_reu {
            !error "String stock would overwrite the ReadyOS routine archive"
        }
    }
    !if indexed_string_stock_reu+indexed_string_stock_bytes > host_parse_packet_ram-$1000 {
        !error "String stock would overwrite the ReadyOS Parse snapshot"
    }
} else {
    indexed_string_stock_reu = asm_macro_text_reu+asm_macro_text_bytes-indexed_string_stock_bytes
}
; Both loans are idle after restoring the DLL closure. The ReadyOS
; frame-array worker ends before the first loan. Leave the filename intact.
string_pool_reference = source_filename-$3a
string_pool_reference_end = source_filename
string_pool_character = library_stack_names
string_pool_character_end = module_ram
string_pool_resolve = string_pool_reference
; $24 is already a direct stack-character address request.
string_pool_page_four_shape = array_reference|$0c
string_pool_prepare_character = string_pool_resolve+15
string_pool_capture_scalar = string_pool_prepare_character+28
string_pool_byte_io = string_pool_character+41
string_pool_dereference = string_concat_buffer+$cb
string_pool_write_byte = string_pool_dereference+32
; The optional hook replaces the last JMP of the normal frame worker.
string_pool_pointer_hook_end = frame_array_var_ram+frame_array_var_size+11
!if string_pool_pointer_hook+3 <> frame_array_var_ram+frame_array_var_size {
    !error "Pool pointer hook must replace the final frame worker instruction"
}
!if hosted = 0 & (string_pool_pointer_hook_end > frame_array_var_ram+$100) {
    !error "Pool pointer hook exceeds the standalone frame page"
}
!if hosted & (string_pool_pointer_hook_end > string_pool_reference) {
    !error "String reference worker crosses the frame array worker"
}
!if string_value_checkout_ram < indexed_run_ram {
    !error "String value checkout does not fit the indexed Run loan"
}
"""
    main.write_text("indexed_string_stock = 1\n" + main.read_text() + loan)
    configure_run_demand(stage, readyos)
    configure_run_start(stage, readyos)
    configure_string_scratch(stage)
    configure_pool_reference(stage, readyos)
    configure_callable_types(stage, readyos, signature_preview=signature_preview)
    if readyos:
        # The gateway owns the disk retry even if the indexed prefix
        # is already live. Keep every resident entry at its old offset.
        providers = stage / "src/providers.asm"
        text = providers.read_text()
        hook = "    beq .ready_to_run\n    bit active_heap_providers\n    bne .mounted\n"
        if "readyos_string_header_stock = 1\n" in main.read_text():
            hook += ".mount_index:\n"
        mounted = ".mounted:\n    jmp string_value_checkout_ram\n"
        if text.count(hook) != 1 or text.count(mounted) != 1:
            raise ValueError("ReadyOS string Run gateway moved")
        providers.write_text(text.replace(hook, """    bne .mount_index
    jmp .ready_to_run
    !fill 2,0
.mount_index:
""").replace(mounted, "    !fill 3,0 ; preserve the packed resident layout\n"))
    if "readyos_string_header_stock = 1\n" in main.read_text():
        source = main.read_text()
        main.write_text(source.replace("string_value_checkout_ram = indexed_run_end-$6a",
                                       "string_value_checkout_ram = indexed_run_end-$74"))
    if readyos:
        # Consume the last three gap bytes ahead of the packed frame worker.
        # The disk companion takes another staging page so its full gateway
        # and named-string packets can still follow that worker.
        source = main.read_text()
        for old, new in (("frame_array_var_packed_bytes = 204", "frame_array_var_packed_bytes = 207"),
                         ("frame_array_var_head_bytes = 152", "frame_array_var_head_bytes = 155"),
                         ("frame_array_var_reu = $0868", "frame_array_var_reu = $0865"),
                         ("resume_asm_disk_stage+$700", "resume_asm_disk_stage+$800")):
            if source.count(old) != 1:
                raise ValueError("ReadyOS frame array stock reservation moved")
            source = source.replace(old, new)
        main.write_text(source)
        # Shift the split by one byte and transfer four reserved tokens.
        # The following ABI and handoff bytes keep their existing addresses.
        resident = stage / "src/readyos_resident.asm"
        source = resident.read_text()
        header_stock = "readyos_string_header_stock = 1\n" in main.read_text()
        for name, delta in (("head_bytes", 9 if header_stock else 4),
                            ("tail_bytes", 5 if header_stock else -4)):
            source, count = subn(rf"(host_resident_{name} = \$)([0-9a-f]+)",
                                 lambda field: field[1] + f"{int(field[2], 16) + delta:x}", source)
            if count != 1:
                raise ValueError(f"ReadyOS resident {name} reservation moved")
        split = "host_resident_split = host_resident_begin+(host_resident_end-host_resident_begin)/2+62\n"
        if source.count(split) != 1:
            raise ValueError("ReadyOS resident split moved")
        source = source.replace(split, split.replace("+62", "+63+fixed_array_resident_split"))
        resident.write_text("""!ifdef native_fixed_array_signatures {
    fixed_array_resident_split = 2
} else {
    fixed_array_resident_split = 0
}
""" + source)
        reader = stage / "src/comparisonfile.asm"
        source = reader.read_text()
        old = "    ; This channel remains open across both companion packets.\n"
        if source.count(old) != 1:
            raise ValueError("ReadyOS companion checksum entry moved")
        reader.write_text(source.replace(old, "companion_checksum_entry:\n" + old))
        # The expanded checked packet exceeds the compressed launch span.
        # Backed ReadyOS fills the same REU cache via its existing disk fallback.
        packer = stage / "tools/pack_boot.py"
        state = packer.read_text()
        old = "        cold_worker = indexed_owned_seed[:size]\n"
        if state.count(old) != 1:
            raise ValueError("ReadyOS indexed cold stock producer moved")
        packer.write_text(state.replace(old, "        cold_worker = bytes(size)\n"))
    else:
        # Both stock blocks now come from the bounded Run file reader.
        bootstrap = stage / "src/bootstrap.asm"
        source = bootstrap.read_text()
        source = source.replace("    boot_indexed_run_stock = boot_record_stock+1\n", "")
        source = source.replace("boot_direct_seeds = boot_indexed_run_stock+1",
                                "boot_direct_seeds = boot_record_stock+1")
        for part in "<>":
            source = source.replace(f",{part}indexed_boot_stock_reu", "")
        bootstrap.write_text(source)
        # Reclaim starts at fixed addresses in the cold bootstrap.
        source = main.read_text()
        old = '    !source "src/standalone-drive.asm"\n'
        if source.count(old) != 1:
            raise ValueError("Standalone drive shim padding moved")
        main.write_text(source.replace(old, "    !fill 6,0\n" + old))
        checkout = stage / "src/indexed-run-checkout.asm"
        checkout.write_text("indexed_bundle_reader = catalog_native_entry+6\n" + checkout.read_text())
    configure_fixed_array_admission(stage / "src", readyos)


def configure_callable_types(stage, readyos, *, signature_preview=False):
    source = stage / "src"
    main = source / "main.asm"
    text = main.read_text()
    if "native_record_values = 1\n" not in text or (readyos and "native_pascal_record_results = 1\n" not in text):
        return
    main.write_text("bounded_routine_type_reader = 1\n" + text)
    if readyos:
        with main.open("a") as stream:
            stream.write("read_routine_value_type = saved_result_emit_limit-15\n")
    else:
        reader = HERE.parent / "record-value-frames" / "routine-value-type.asm"
        copyfile(reader, source / reader.name)
        declarations = source / "recordinitrows.asm"
        text = declarations.read_text()
        old = "\npointer_named_kind:\n"
        if text.count(old) != 1:
            raise ValueError("Standalone declaration type reader moved")
        declarations.write_text(text.replace(old, f'\n!source "src/{reader.name}"\n' + old))
    result = source / ("recordresults.asm" if readyos else "privatepointerresult.asm")
    text = result.read_text()
    old = "    jsr pointer_named_kind\n"
    if text.count(old) != 1:
        raise ValueError(f"Routine result type reader moved in {result.name}")
    result.write_text(text.replace(old, "    jsr read_routine_value_type\n"))
    if "native_pascal_record_results = 1\n" in main.read_text():
        configure_header_stock(stage, result, readyos, signature_preview=signature_preview)


def configure_standalone_fixed_array_compiler(source):
    main = source / "main.asm"
    text = main.read_text()
    pages = "    record_value_file_pages = record_value_base_pages+3+bounded_signature_stock_pages\n"
    if text.count(pages) != 1:
        raise ValueError("Standalone Record compiler stock extent moved")
    main.write_text(text.replace(pages, """    !ifdef native_fixed_array_compiler {
        ; Cold checkout consumes this stock before the Assembly graph uses its cache.
        record_value_file_pages = record_value_base_pages+3+bounded_signature_stock_pages+fixed_array_compiler_pages
    } else {
""" + pages + "    }\n"))


def configure_header_stock(stage, result, readyos, *, signature_preview):
    source = stage / "src"
    if signature_preview:
        main = source / "main.asm"
        setup = """native_string_signature_rows = 1
!ifdef native_fixed_array_compiler {
    native_fixed_array_actuals = 1
    native_fixed_array_results = 1
}
"""
        if readyos:
            configure_readyos_fixed_array_qualifier(source)
        else:
            setup += """bounded_signature_head_pages = 4
!ifdef native_fixed_array_signatures {
    bounded_signature_middle_pages = 1
    bounded_signature_stock_pages = 9
} else {
    bounded_signature_stock_pages = 8
}
"""
        main.write_text(setup + main.read_text())
        copyfile(HERE.parent / "fixed-array-values" / "compiler-entries.asm",
                 source / "fixed-array-compiler-entries.asm")
        for name in ("row-access.asm", "row-address.asm", "wire-publisher.asm", "native-header.asm",
                     "capture-shape.asm"):
            copyfile(HERE.parent / "fixed-array-values" / name, stage / f"fixed-array-{name}")
    for name in ("native-string-header.asm", "native-string-signatures.asm", "native-string-signature-mount.asm",
                 "native-bounded-stock-read.asm", "native-bounded-actual.asm", "native-bounded-result.asm",
                 "native-bounded-emit.asm", "native-bounded-assignment.asm",
                 "native-bounded-sequence.asm", "native-bounded-consumer.asm", "native-asm-bounded.asm",
                 "native-asm-bounded-prepared.asm",
                 "asm-bounded-stock-unpack.asm",
                 "bounded-signature-publisher.asm",
                 "standalone-bounded-stock-mount.asm", "string-value-emit.asm",
                 "routine-string-capacities.asm"):
        copyfile(HERE / name, stage / name)
    with (source / "main.asm").open("a") as stream:
        stream.write("\nnative_string_header_stock = 1\n")
        if readyos:
            stream.write("""
readyos_string_header_stock = 1
readyos_comparator_pending = heap_state-1
""")
        if signature_preview:
            stream.write("""
bounded_signature_rows = $e000
header_string_capacity = parameter_kind_scratch+2
bounded_signature_body_bytes = (max_args+1)*max_bodies
bounded_signature_alias_rows = bounded_signature_rows+bounded_signature_body_bytes
bounded_signature_ram = bounded_signature_alias_rows+(max_args+1)*max_imports
banked_save_bounded_signature = bounded_signature_ram
banked_check_bounded_signature = bounded_signature_ram+$28
banked_capture_bounded_formals = bounded_signature_ram+$44
banked_capture_bounded_result = bounded_signature_ram+$59
banked_read_bounded_signature = bounded_signature_ram+$68
banked_read_string_actual_capacity = bounded_signature_ram+$75
banked_install_bounded_veneer = bounded_signature_ram+$9e
banked_set_bounded_call_arity = banked_install_bounded_veneer+6
banked_save_bounded_import = banked_set_bounded_call_arity+3
banked_count_extended_import = banked_save_bounded_import+3
bounded_string_parse_ram = bounded_signature_rows+$100
bounded_string_emit_ram = bounded_signature_rows+$200
!ifdef bounded_signature_middle_pages {
    bounded_compiler_split_ram = bounded_signature_rows+$560
    bounded_compiler_tail_ram = bounded_signature_rows+$700
} else {
    bounded_compiler_split_ram = bounded_string_emit_ram+$2e0-$220*hosted
    bounded_compiler_tail_ram = bounded_signature_rows+$880
}
bounded_result_parse_ram = bounded_signature_rows+$400
bounded_assignment_ram = bounded_signature_rows+$600
bounded_publisher_ram = $ec00
asm_bounded_gate_rows = $ef00
!ifdef native_fixed_array_compiler {
    !ifndef native_fixed_array_signatures { !error "Fixed-array compiler requires checked signatures" }
    !source "src/fixed-array-compiler-entries.asm"
    asm_bounded_worker_ram = fixed_array_compiler_limit
} else {
    asm_bounded_worker_ram = $f000
}
asm_bounded_stock_stage = $f800
asm_bounded_stock_end = $fc00
asm_bounded_call_mode = abi_call_reference_words
asm_bounded_direct_command = 1
asm_bounded_prepared_command = 2
bounded_publisher_decoder = schema_publisher_ram+schema_publisher_pages*$100-$20
bounded_actual_veneer = phase_scratch
bounded_emit_veneer = private_names
emit_bounded_entry = bounded_emit_veneer+34
!ifdef native_fixed_array_compiler {
    copy_bounded_emit_veneer = bounded_result_parse_ram+$126
} else {
    copy_bounded_emit_veneer = bounded_result_parse_ram+$120
}
term_bounded_string_actual = $fe
term_bounded_string_result = $fd
term_bounded_string_copy = $fc
term_bounded_string_piece = $fb
!ifdef native_fixed_array_actuals {
    term_fixed_array_actual = $fa
    banked_fixed_array_origin = banked_capture_bounded_formals+3
}
!ifdef native_fixed_array_results {
    term_fixed_array_result_copy = $f9
    term_fixed_array_result_call = $f8
    bounded_parse_array_assignment = $fa
}
!ifdef native_fixed_array_signatures {
    object_fixed_array_value = object_string_value+2
    !if type_boolean >= ($80|typed_argument_byte_array) { !error "Managed kinds must follow the raw Boolean kind" }
    !source "src/fixed-array-signature-rows.asm"
    !if hosted {
        bounded_publisher_bank_stage = schema_publisher_input_ram
        bounded_publisher_bank_pages = 3
        bounded_publisher_main_stage = schema_publisher_input_ram+$100
        bounded_publisher_main_pages = 7
        !if bounded_publisher_bank_stage+bounded_publisher_bank_pages*$100 > bounded_publisher_decoder | bounded_publisher_main_stage+bounded_publisher_main_pages*$100 > bounded_publisher_decoder {
            !error "Split publisher packets exceed the existing CPU loan"
        }
    }
}
bounded_copy_sequence = $ff
term_has_bounded_actual = $10
term_bounded_external = $c0
typed_bounded_string_argument = $0f
typed_bounded_string_result = $0f
bounded_result_destination = $fe
bounded_parse_assignment = $ff
bounded_parse_result_index = $fe
bounded_parse_result_length = $fd
bounded_parse_result_compare = $fc
bounded_parse_compare_suffix = $fb
reset_bounded_routine_header = string_compare_ram
read_bounded_routine_parameters = string_compare_ram+$0d
read_bounded_routine_result = string_compare_ram+$18
!ifdef native_fixed_array_signatures {
    read_routine_string_or_named = read_bounded_routine_result+$0a
}
finish_bounded_routine_header = string_compare_ram+$2d
save_bounded_signature = string_compare_ram+$32
compare_bounded_signatures = string_compare_ram+$36
check_bounded_signature = string_compare_ram+$3b
bank_bounded_signature_call = string_compare_ram+$3d
finish_bounded_program = string_compare_ram+$56
bounded_signature_pending = finish_bounded_program+1
""")
            if readyos:
                stream.write("""!ifdef native_fixed_array_compiler {
    mount_bounded_signatures = $7ae4
} else {
    mount_bounded_signatures = $7ae6
}
unpack_bounded_compiler = mount_bounded_signatures+10
read_bounded_compiler_extension = module_ram
bounded_compiler_stage = record_value_packet_ram
bounded_actual_entry = string_compare_ram+$60
banked_needs_bounded_schema = banked_install_bounded_veneer+3
declare_bounded_function_result = declare_record_nominal_stock-12
""")
            else:
                stream.write("""bounded_signature_stock_reu = record_assignment_stock_reu+$300
bounded_signature_stage = call_names
parse_bounded_program = string_compare_ram+$60
!ifdef native_fixed_array_compiler {
    fixed_array_compiler_cold_reu = bounded_signature_stock_reu+bounded_signature_stock_pages*$100
    !if fixed_array_compiler_cold_reu+fixed_array_compiler_pages*$100 > asm_graph_cache_end {
        !error "Fixed-array Pascal stock crosses the retired graph backing"
    }
}
""")
        else:
            stream.write("""
reset_bounded_routine_header = string_compare_ram
read_bounded_routine_parameters = string_compare_ram+3
read_bounded_routine_result = string_compare_ram+6
finish_bounded_routine_header = string_compare_ram+9
""")
        if not readyos:
            stream.write("routine_string_stock_reu = record_assignment_stock_reu+$300-(heap_state-string_compare_ram)\n")
    if readyos:
        reset_hook = (source / "recordparameterhooks.asm",
                      "+record_patch record_reset_header_hook,$20,reset_record_parameters\n",
                      "+record_patch record_reset_header_hook,$20,reset_bounded_routine_header\n")
        if signature_preview:
            configure_readyos_signature_hooks(source)
        configure_readyos_header_mount(source, signature_preview=signature_preview)
    else:
        reset_hook = (source / "parser.asm", "    jsr reset_record_parameters\n",
                      "    jsr reset_bounded_routine_header\n")
        if signature_preview:
            configure_standalone_signature_hooks(source)
            configure_standalone_fixed_array_compiler(source)
    for path, old, new in (
        reset_hook,
        (source / "typeddeclarations.asm", ".end:\n    +punctuation ';'\n    rts\n",
         ".end:\n    jmp finish_bounded_routine_header\n    !fill 3,$ea\n"),
        (result, "    jsr read_routine_value_type\n",
         "    jsr read_bounded_routine_result\n"),
    ):
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"Routine header hook moved in {path.name}")
        path.write_text(text.replace(old, new))
    if signature_preview:
        configure_fixed_array_bounds_reader(source / "arrayparse.asm")
        configure_fixed_array_subscripts(source / "arrayparse.asm")
        configure_fixed_array_access_gate(source)
        configure_bounded_parameter_classifier(source / "parser.asm")
        configure_bounded_actual_dispatch(source, readyos)
        configure_bounded_emit_dispatch(source, readyos)
        configure_bounded_result_parse(source, readyos)
        configure_fixed_array_result_assignment(source / "localarrayinitializer.asm")
        configure_bounded_qualified_lookup(source, readyos)
        configure_bounded_comparison(source, readyos)
        configure_assembly_bounded_calls(source)


def configure_fixed_array_subscripts(path):
    text = path.read_text()
    hook = """    ldx array_reference_id
    lda #0
    tay
    cpx #$80
    bcs .origin                 ; borrowed arrays are zero-based
"""
    if text.count(hook) != 1:
        raise ValueError("The Array subscript origin selector moved")
    path.write_text(text.replace(hook, """    ldx array_reference_id
!ifdef native_fixed_array_actuals {
    bpl .owned_origin            ; LDX already distinguishes the formal tag
    lda #<banked_fixed_array_origin
    jsr bank_bounded_signature_call
    jmp .origin
.owned_origin:
} else {
    lda #0
    tay
    cpx #$80
    bcs .origin                 ; borrowed arrays are zero-based
}
"""))


def configure_fixed_array_bounds_reader(path):
    text = path.read_text()
    start = "+   sta declared_type\n    lda #0\n    sec\n    sbc array_lower\n"
    end = "    lda declared_type\n    ora #var_array\n    rts\n\nread_bounded_string_type:"
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("Fixed-array bound reader moved")
    path.write_text(text.replace(start, """+
!ifdef native_fixed_array_signatures {
    ; Inline formal types must preserve the surrounding procedure/function kind.
    pha
    !ifndef native_fixed_array_compiler { !fill 2,$ea }
} else {
    sta declared_type
}
    lda #0
    sec
    sbc array_lower
""").replace(end, """!ifdef native_fixed_array_signatures {
    pla
    nop
    !ifndef native_fixed_array_compiler { nop }
} else {
    lda declared_type
}
    ora #var_array
    rts

read_bounded_string_type:"""))


def configure_fixed_array_access_gate(source):
    path = source / "framearrayvar.asm"
    text = path.read_text()
    start = "    jmp classify_wide_bound\n.frame_string:\n"
    if text.count(start) != 1:
        raise ValueError("Fixed-array Run access hook moved")
    path.write_text(text.replace(start, "array_value_bound_dispatch = *+1\n" + start))


def configure_assembly_bounded_calls(source):
    main = source / "main.asm"
    text = main.read_text()
    hook = "asm_value_packet_end = asm_owned_ram+$100\n"
    if text.count(hook) != 1:
        raise ValueError("Assembly bounded worker staging moved")
    main.write_text(text.replace(hook, "asm_value_packet_end = asm_owned_end\n"))
    path = source / "asmtypedcall.asm"
    text = path.read_text()
    hook = "    sta abi_call_typed\n    jsr abi_stage_argument_kinds\n"
    if text.count(hook) != 1:
        raise ValueError("Assembly typed call check moved")
    path.write_text(text.replace(hook, """    sta abi_call_typed
    tay
    jsr asm_bounded_call_gate
    bne .bad
    lda abi_call_typed
    jsr abi_stage_argument_kinds
""") + """
; The Pascal comparator has already been restored when Assembly emits.
; Use the checked Assembly worker's own bank gate.
asm_bounded_call_gate:
    php
    sei
    lda $01
    pha
    and #$fd
    ora #1                      ; keep REU I/O visible during Assembly Emit
    sta $01
    jsr asm_bounded_worker_ram
    tax
    pla
    sta $01
    plp
    txa
    rts
""")
    path = source / "asmtypedprepared.asm"
    text = path.read_text()
    start = text.index(".typed:\n    ldx #0\n")
    end = text.index(".finish:\n", start)
    path.write_text(text[:start] + """.typed:
    ldy #asm_bounded_prepared_command
    jsr asm_bounded_call_gate
    beq +
    jmp abort_emit
+   rts
""" + text[end:])

    path = source / "asmargqueue.asm"
    text = path.read_text()
    hook = "+   sta abi_prepared_kinds,x\n"
    reference = "    jsr abi_remember_prepared_kind\n    lda abi_prepared\n    clc\n"
    if text.count(hook) != 1 or text.count(reference) != 1:
        raise ValueError("Assembly prepared argument tracking moved")
    text = text.replace(reference, "    jsr abi_remember_prepared_kind ; returns the old word count with carry clear\n")
    path.write_text("asm_prepared_offsets = abi_prepared_kinds+max_args\n" + text.replace(hook, hook + """    lda abi_prepared
    sta asm_prepared_offsets,x
!if asm_prepared_offsets+max_args > initial_near {
    !error "Assembly prepared offsets overlap canonical initializers"
}
"""))


def configure_fixed_array_qualifier_scratch(path):
    text = path.read_text()
    anchor = "    qualified_object = object\n"
    if text.count(anchor) != 1:
        raise ValueError("Standalone qualifier scratch moved")
    text = text.replace(anchor, anchor + """!ifdef native_fixed_array_signatures {
    qualified_array_scratch_offset = $20
} else {
    qualified_array_scratch_offset = 0
}
""")
    for name, address in (("record_schema_work", "$7c80"), ("record_materialize_work", "$7d40"),
                          ("qualified_saved_zp", "$7d70")):
        setting = f"    {name} = {address}\n"
        if text.count(setting) != 1:
            raise ValueError(f"Standalone qualifier {name} moved")
        text = text.replace(setting, setting.rstrip() + "+qualified_array_scratch_offset\n")
    text += """
!ifdef native_fixed_array_signatures {
    !if record_annex_work_end > record_materialize_work | qualified_cache_state+5 > record_import_owners {
        !error "Fixed-array qualifier scratch overlaps the live Record tables"
    }
}
"""
    path.write_text(text)


def configure_readyos_fixed_array_qualifier(source):
    """Use the checked disk mount when the qualifier exceeds both REU loans."""
    main = source / "main.asm"
    text = main.read_text()
    replacements = (
        ("qualified_stock_pages = 7\n", """qualified_cache_pages = 7
!ifdef native_fixed_array_signatures {
    qualified_type_disk_only = 1
    qualified_stock_pages = 8
} else {
    qualified_stock_pages = qualified_cache_pages
}
"""),
        ("qualified_heap_first = heap_pages-qualified_stock_pages",
         "qualified_heap_first = heap_pages-qualified_cache_pages"),
        ("qualified_cache_reu+qualified_stock_pages*$100 >",
         "qualified_cache_reu+qualified_cache_pages*$100 >"),
        ("    host_high_stage = $5736\n", """    !ifdef native_fixed_array_signatures {
        fixed_array_packing_byte = 1
    } else {
        fixed_array_packing_byte = 0
    }
    !ifdef native_fixed_array_compiler {
        fixed_array_banked_packing_byte = 1
    } else {
        fixed_array_banked_packing_byte = 0
    }
    host_high_stage = $5736-fixed_array_packing_byte
"""),
        ("host_high_token_bytes = $4ea\n",
         "host_high_token_bytes = $4ea+fixed_array_packing_byte\n"),
        ("asm_owned_token_bytes = $1b1-15*hosted\n",
         "asm_owned_token_bytes = $1b1-15*hosted-fixed_array_packing_byte\n"),
        ("asm_typed_schema_bytes = $36",
         "asm_typed_schema_bytes = $36+fixed_array_banked_packing_byte"),
    )
    for old, new in replacements:
        if text.count(old) != 1:
            raise ValueError("ReadyOS qualifier reservation moved")
        text = text.replace(old, new)
    text, count = subn(r"(?m)^(scanner_token_bytes = .+)$",
                       r"\1+fixed_array_packing_byte", text)
    if count != 1:
        raise ValueError("ReadyOS packed scanner reservation moved")
    # Feed the extra byte to the BASIC-shadow packet while keeping
    # the downstream typed Assembly fragment sizes fixed in total.
    text, count = subn(r"(?m)^(    host_banked_token_bytes = .+)$",
                       r"\1+fixed_array_banked_packing_byte", text)
    if count != 1:
        raise ValueError("ReadyOS BASIC-shadow packet reservation moved")
    main.write_text(text)
    for name in ("asmheader.asm", "qualifiedtransfer.asm"):
        path = source / name
        text = path.read_text()
        if text.count("#qualified_stock_pages") != 1:
            raise ValueError(f"ReadyOS qualifier DMA length moved in {name}")
        path.write_text(text.replace("#qualified_stock_pages", "#qualified_cache_pages"))


def configure_bounded_qualified_lookup(source, readyos):
    image = source / "qualifiedimage.asm"
    if not readyos:
        configure_fixed_array_qualifier_scratch(image)
    text = image.read_text()
    if readyos:
        hook = "    beq +\n    jmp import_published_record_signature\n+\n"
        if text.count(hook) != 1:
            raise ValueError("ReadyOS qualified signature branch moved")
        text = text.replace(hook, "    bne import_published_record_signature\n")
    start = text.index("    lda pending_slot\n    sta qualified_cache_state\n")
    stop = text.index("    lda #$90\n", start)
    text = text[:start] + """    !if pending_slot <> checksum+2 | pending_extension <> checksum+3 {
        !error "Qualified lookup needs the contiguous cache header"
    }
    ldx #3
.save_cache:
    lda checksum,x
    sta qualified_cache_state,x
    dex
    bpl .save_cache
    lda object_code_page
    sta qualified_cache_state+4
""" + text[stop:]
    start = text.index("    lda qualified_cache_state\n    sta pending_slot\n")
    stop = text.index("    lda qualified_saved_aux\n", start)
    image.write_text(text[:start] + """    ldx #3
.restore_cache:
    lda qualified_cache_state,x
    sta checksum,x
    dex
    bpl .restore_cache
    lda qualified_cache_state+4
    sta object_code_page
""" + text[stop:])

    path = source / ("recordimplicit.asm" if readyos else "recordimplicitseed.asm")
    text = path.read_text()
    start = text.index("count_qualified_record_slots:\n")
    end = text.index("\n\n", start)
    text = text[:start] + """count_qualified_record_slots:
    lda #<banked_count_extended_import
    jmp bank_bounded_signature_call
    !fill 7,0                   ; retain the following seeded Parse entries
""" + text[end:]
    for old, new in (
        ("    jsr invoke_record_qualifier\n    ldy #0\n", """    lda #0
    ldx #max_args
-   sta header_string_capacity,x
    dex
    bpl -
    jsr invoke_record_qualifier
    ldy #0
"""),
        ("    ldx implicit_frontier\n    lda qualified_import_wire\n", """    ldx implicit_frontier
    lda #<banked_save_bounded_import
    jsr bank_bounded_signature_call
    lda qualified_import_wire
"""),
    ):
        if text.count(old) != 1:
            raise ValueError(f"Bounded alias hook moved in {path.name}")
        text = text.replace(old, new)
    path.write_text(text)
    if readyos:
        gateway = source / "qualifiedgateway.asm"
        disk_text = gateway.read_text()
        cache_gate = "!zone transfer_bankless_type_cache\n"
        cache_start = disk_text.index(cache_gate)
        text = text.replace("    jsr count_qualified_record_slots\n",
                            "    lda #<banked_count_extended_import\n    jsr bank_bounded_signature_call\n")
        start = text.index("!zone count_qualified_record_slots\n")
        end = text.index("\n\n", text.index("    !fill 7,0", start))
        path.write_text(text[:start] + disk_text[cache_start:].rstrip() + text[end:])
        disk_text = disk_text[:cache_start]
        hook = "read_qualified_file:\n    lda #.name_end-.name\n"
        close = ".close:\n    jmp close_record_stock\n"
        if disk_text.count(hook) != 1 or disk_text.count(close) != 1:
            raise ValueError("Bounded qualifier disk port hook moved")
        # Share the carry-set failure exit to keep the gateway one page.
        disk_text = disk_text.replace(".io:\n    lda #err_source_io",
                                      ".io:\nqualified_stock_io_error:\n    sec\n    lda #err_source_io")
        disk_text = disk_text.replace("    bne .bad\n", "    bne qualified_stock_io_error\n")
        disk_text = disk_text.replace(".bad:\n    sec\n    rts\n", "")
        cache_begin = "    clc\n    lda #$91\n    jsr transfer_qualified_cache\n"
        cache_end = "    lda #$90\n    jsr transfer_qualified_cache\n.decode:\n"
        if disk_text.count(cache_begin) != 1 or disk_text.count(cache_end) != 1:
            raise ValueError("ReadyOS qualifier cache hooks moved")
        start = disk_text.index(cache_begin)
        end = disk_text.index(".disk:\n", start)
        # The loaded flag retains the decoded tool across qualified lookups.
        disk_text = disk_text[:start] + """!ifdef qualified_type_disk_only {
    jmp .disk
    !fill 10,0
} else {
""" + disk_text[start:end] + "}\n" + disk_text[end:]
        disk_text = disk_text.replace(cache_end, """!ifdef qualified_type_disk_only {
    jmp .decode
    !fill 2,0
} else {
    lda #$90
    jsr transfer_qualified_cache
}
.decode:
""")
        gateway.write_text(disk_text.replace(hook, """read_qualified_file:
    lda $01
    pha
    and #$fe                    ; retain the RAM parser beneath BASIC
    ora #2                      ; qualified lookups may start beneath KERNAL
    sta $01
    lda #.name_end-.name
""").replace(close, """.close:
    jsr close_record_stock
    pla
    tay
    jmp restore_qualified_port
"""))
        parameters = source / "recordparameters.asm"
        text = parameters.read_text()
        reservation = "    !fill 8,$ea\n"
        if text.count(reservation) != 1:
            raise ValueError("Bounded qualifier interrupt restore slot moved")
        parameters.write_text(text.replace(reservation, """; KERNAL I/O can enable IRQs. Mask them before returning to a banked
; expression, and keep the checked read's carry result.
restore_qualified_port:
    and #2
    bne +
    sei
+   sty $01
    rts
"""))


def configure_fixed_array_result_assignment(path):
    text = path.read_text()
    unit = """.unit_source:
    lda destination
    bpl .bad
    jsr lookup_parameter
    bcc .bad
    jsr lookup_unit_variable
    bcs .bad
    txa
    tay
    lda destination
"""
    frame = """.unit_target:
    tay
    jsr .match_unit
    ldy #frame_string_bound
    lda local_group_type
    lsr
    bcs .frame_shape
    ldy #frame_array_swap_frame
.frame_shape:
    sty packed_copy_source_bound
    lda #$80
    sta string_operand_shape+1
    lda local_group_type
    lsr
"""
    if text.count(frame) != 1 or text.count(unit) != 1:
        raise ValueError("Whole-array assignment source moved")
    text = text.replace(frame, """
!ifdef native_fixed_array_results {
.managed:
    lda #bounded_parse_array_assignment
    jmp bounded_parse_dispatch
.unit_target:
    tay
    jsr .match_unit
    ldy #frame_array_swap_frame
.frame_shape:
    lda local_group_type
    lsr
    bcc +
    ldy #frame_string_bound
+   sty packed_copy_source_bound
    lda #$80
    sta string_operand_shape+1
} else {
""" + frame + """}
""")
    text = text.replace(unit, """.unit_source:
!ifdef native_fixed_array_results {
    ; A declared storage name takes precedence over a callable.
    jsr lookup_parameter
    bcc .bad
    jsr lookup_unit_variable
    bcs .managed
    txa
    tay
    lda destination
    bpl .bad
} else {
""" + unit.split(":", 1)[1].lstrip("\n") + """}
""")
    path.write_text(text)


def configure_bounded_result_parse(source, readyos):
    flow = source / "parseflow.asm"
    text = flow.read_text()
    hook = "select_string_assignment_mode:\n    jsr string_assignment_delimiter\n"
    if text.count(hook) != 1:
        raise ValueError("String concatenation mode hook moved")
    flow.write_text(text.replace(hook, hook + "bounded_string_mode_at_token = *\n"))
    assignment = source / "stringparse.asm"
    body = assignment.read_text()
    start = body.index(".arguments:\n", body.index("!zone parse_string_assignment_term"))
    stop = body.index(".source_ready:\n", body.index("    jsr parse_string_assignment_source\n", start))
    assignment.write_text(body[:start] + """.arguments:
    bit string_character_source
    bmi .initializer
    lda #bounded_parse_assignment
bounded_parse_dispatch:
    jmp bounded_actual_veneer

; Preserve the normal pointer path. For a bounded result the caller's
; signature sits directly beneath this check's return address.
bounded_result_or_pointer:
    cmp #typed_bounded_string_result
    beq +
    jmp private_pointer_pointee
+   pla
    pla
    pla
    tay
    lda #bounded_parse_result_index
    bne bounded_parse_dispatch

bounded_length_gate:
    lda #bounded_parse_result_length
    bne bounded_parse_dispatch

bounded_compare_gate:
    lda #bounded_parse_result_compare
    bne bounded_parse_dispatch

bounded_compare_suffix_gate:
    lda #bounded_parse_compare_suffix
    bne bounded_parse_dispatch

    !fill 39-(*-.arguments),$ea  ; retain the seeded Assembly entry addresses
.initializer:
    clc
.source_ready:
ordinary_string_assignment_arguments = *
""" + body[stop + len(".source_ready:\n"):])
    text = assignment.read_text()
    hook = "    jmp parse_length_byte\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded Length hook moved")
    assignment.write_text(text.replace(hook, "    jmp bounded_length_gate\n"))
    for name in ("pointerpostfix.asm", "publicpointercall.asm"):
        path = source / name
        text = path.read_text()
        hook = "jsr private_pointer_pointee"
        if hook not in text:
            raise ValueError(f"Bounded result index hook moved in {name}")
        path.write_text(text.replace(hook, "jsr bounded_result_or_pointer", 1))
    declaration = "pointerresultdeclare.asm" if readyos else "privatepointerresult.asm"
    path = source / declaration
    text = path.read_text()
    hook = "    !fill 5,0                   ; keep the pointer declaration entries stable\n+   cmp #var_pointer|type_byte\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded result kind hook moved")
    path.write_text(text.replace(hook,
        "+   cmp #typed_bounded_string_result\n    bne +\n    rts\n+   cmp #var_pointer|type_byte\n"))
    if not readyos:
        return                         # the standalone saved-result worker owns this entry
    emitter = source / "emitter.asm"
    text = emitter.read_text()
    hook = "    adc emit_arity\n    asl\n    adc #1\n    adc argument_stack\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded result stack offset moved")
    emitter.write_text(text.replace(hook, """    adc emit_arity
    sec                          ; set the high-byte offset's low bit
    rol
    clc                          ; the hidden ordinal wraps at 128 words
    adc argument_stack
"""))


def configure_bounded_comparison(source, readyos):
    if readyos:
        path = source / "comparison-width.asm"
        old = "    jsr condition_scalar_type\n    bcs .done\n    cmp #type_word\n"
        new = "    jsr condition_scalar_type\n    bcc +\n    lda #0\n+   cmp #type_word\n"
    else:
        path = source / "conditionwidth.asm"
        old = ".unknown:\n    sec\n    rts\n"
        new = ".unknown:\n    lda #0\n    sec\n    rts\n"
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError("Bounded comparison width hook moved")
    path.write_text(text.replace(old, new))
    path = source / "stringexpressionprobe.asm"
    text = path.read_text()
    old = "    jsr note_ordinal_name\n" + (
        "    bcc .suffix\n" if readyos else "    bcs .value\n    jmp .suffix\n")
    new = """    jsr note_ordinal_name
    bcs .value
    cmp #typed_bounded_string_result
    bne .suffix
    jsr bounded_compare_suffix_gate
    beq .suffix
    lda .marks
    ora #1                      ; force the append path for a whole call
    sta .marks
    bne .string
"""
    if readyos:
        new += ".value:\n"
    if text.count(old) != 1:
        raise ValueError("Bounded comparison operand probe moved")
    path.write_text(text.replace(old, new))
    if not readyos:
        text = path.read_text()
        hook = ".skip_suffix:\n"
        if text.count(hook) != 1:
            raise ValueError("Standalone bounded suffix scanner moved")
        path.write_text(text.replace(hook, hook + "scan_ordinal_suffix = *\n"))
    path = source / "stringexpressioncmp.asm"
    text = path.read_text()
    begin = text.index(".operand:\n")
    end = text.index(".zero:\n", begin)
    text = text[:begin] + """.operand:
    ldy .kind
    jmp bounded_compare_gate
""" + text[end:]
    old = "    lda #term_string_expression\n    ldx #0\n    jmp save_term\n"
    new = """    ldx current_term
    lda term_kind,x
    bne +
    lda #term_string_expression
+   ldx #0
    jmp save_term
"""
    if text.count(old) != 1:
        raise ValueError("Bounded comparison term hook moved")
    path.write_text(text.replace(old, new))
    with path.open("a") as stream:
        stream.write("""
; A bounded result reaches the scalar path through a character selector.
set_bounded_comparison_width:
    cmp #typed_bounded_string_result
    bne +
    lda #type_byte
+   sta expression_type
    rts
""")
    path = source / "parsehelpers.asm"
    text = path.read_text()
    old = "    jsr condition_scalar_type\n    bcs +\n    sta expression_type\n"
    if text.count(old) != 1:
        raise ValueError("Bounded scalar comparison width hook moved")
    path.write_text(text.replace(old, "    jsr condition_scalar_type\n    bcs +\n"
                                     "    jsr set_bounded_comparison_width\n"))


def configure_bounded_emit_dispatch(source, readyos):
    emitter = source / "emitter.asm"
    text = emitter.read_text()
    hook = ".call:\n    jsr emit_arguments\n    lda #$20\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded call Emit entry moved")
    text = text.replace(hook, ".call:\n    jmp emit_bounded_entry\nemit_call_target:\n    lda #$20\n")
    hook = "emit_arguments:\n    ldx emit_term_index\n    jsr record_value_call_arity\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded call argument emitter moved")
    emitter.write_text(text.replace(hook, hook + "emit_argument_span:\n"))
    publisher = source / "schemapublisher.asm"
    text = publisher.read_text()
    text = text.replace("    ldx #object_record_annex\n    lda schema_has_public_records\n"
                        "    bne .set\n    ldx #0\n",
                        "    ldx schema_has_public_records\n    beq .set\n    ldx #object_record_annex\n")
    version = "schema_annex_version" if readyos else "publisher_annex_version"
    hook = f".set:\n    stx {version}\n    pla\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded call publisher version selection moved")
    text = text.replace(hook, f""".set:
    pla
    cmp #object_string_value
    bcc +
    tax
+   stx {version}
""")
    copy = """    ldx #0
.copy_declarations:
    lda declaration_names,x
    sta schema_declarations,x
    inx
    cpx #schema_declaration_bytes
    bne .copy_declarations
    ldx #0
.copy_fields:
    lda record_names,x
    sta schema_fields,x
    inx
    cpx #record_field_bytes
    bne .copy_fields
"""
    if text.count(copy) != 1:
        raise ValueError("Publisher schema snapshot loop moved")
    text = text.replace(copy, """    !if (schema_declaration_bytes < 1) | (schema_declaration_bytes > 255) | (record_field_bytes < 1) | (record_field_bytes > 255) {
        !error "publisher snapshot needs one-byte forward indices"
    }
    ldx #$100-schema_declaration_bytes
.copy_declarations:
    lda declaration_names+schema_declaration_bytes-$100,x
    sta schema_declarations+schema_declaration_bytes-$100,x
    inx
    bne .copy_declarations
    ldx #$100-record_field_bytes
.copy_fields:
    lda record_names+record_field_bytes-$100,x
    sta schema_fields+record_field_bytes-$100,x
    inx
    bne .copy_fields
""")
    if readyos:
        text = text.replace("    bcc .patched\n.cursor:\n", "    bcc .restore_start\n.cursor:\n")
        text = text.replace("    bcs .limit\n.patched:\n    bcc .restore_start\n.limit:",
                            "    bcc .restore_start\n.limit:")
        loader = source / "schemapublishload.asm"
        loader_text = loader.read_text()
        hook = "    lda implicit_frontier\n    cmp #max_imports\n    bne .signed\n"
        if loader_text.count(hook) != 1:
            raise ValueError("Bounded call publisher checkout moved")
        loader.write_text(loader_text.replace(hook, """    lda #<banked_needs_bounded_schema
    jsr bank_bounded_signature_call
    bne .signed
"""))
    publisher.write_text(text)
    configure_bounded_signed_annex(source, readyos)
    configure_bounded_wire_kinds(source, readyos)
    configure_bounded_publisher(source, readyos)


def configure_bounded_publisher(source, readyos):
    main = source / "main.asm"
    text = main.read_text()
    stock_pages = 8 if readyos else 9
    stock = f"schema_publisher_stock_pages = {stock_pages}\n"
    if text.count(stock) != 1:
        raise ValueError("Bounded publisher input reservation moved")
    main.write_text(text.replace(stock, f"schema_publisher_stock_pages = {stock_pages+1}\n"))
    path = source / "schemapublisher.asm"
    text = path.read_text()
    start = '* = schema_publisher_ram\n'
    if text.count(start) != 1:
        raise ValueError("Bounded publisher entry moved")
    text = text.replace(start, """* = schema_publisher_ram-2
    !word bounded_publisher_stock-schema_publisher_ram

signature_wire_count = schema_tables_end-12
signature_wire_words = signature_wire_count+1
signature_emit_has_capacity = signature_wire_words+4

""" + start)
    insert = '!source "src/signaturepublish.asm"\n'
    banked = ('!source "src/signaturekind.asm"\n', '!source "src/signatureheader.asm"\n',
              '!source "src/signaturefixup.asm"\n')
    for include in banked:
        if text.count(include) != 1:
            raise ValueError(f"Bounded publisher cannot move {include}")
        text = text.replace(include, "")
    guard = next(line for line in text.splitlines() if "signature_header_work_end >" in line)
    text = text.replace(guard + "\n", "")
    text = text.replace(insert, """!macro call_bounded_publisher .worker {
    sta .argument+1
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
.argument:
    lda #0
    jsr .worker
    pla
    sta $01
    bcs .failed
    plp
    clc
    rts
.failed:
    plp
    sec
    rts
}
open_bounded_wire_header:
    +call_bounded_publisher read_bounded_wire_header
fix_bounded_wire_offsets:
    +call_bounded_publisher fix_signature_root_offsets
check_bounded_import_capacity:
    +call_bounded_publisher compare_bounded_import_capacity

""" + insert)
    text += "\nbounded_publisher_stock:\n!pseudopc bounded_publisher_ram {\n" + "".join(banked)
    text += '!source "bounded-signature-publisher.asm"\n}\n' + guard + "\n"
    # Only reachable exported and imported signatures request the new version.
    version = "schema_annex_version" if readyos else "publisher_annex_version"
    hook = f"+   stx {version}\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded publisher version selector moved")
    text = text.replace(hook, f"""+   pha
    lda signature_emit_has_capacity
    beq +
    ldx #object_string_value
+   pla
    stx {version}
""")
    hook = "    pla\n    pha\n    lsr\n    lsr\n    tax\n    lda body_record_low-typed_body_marker/4,x\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded import interning hook moved")
    text = text.replace(hook, "    pla\n    pha\n    jsr check_bounded_import_capacity\n    bcs .distinct\n" + hook)
    path.write_text(text)

    signatures = source / "signaturepublish.asm"
    text = signatures.read_text()
    for old, new in (
        ("    sta signature_emit_root_count\n", "    sta signature_emit_root_count\n    sta signature_emit_has_capacity\n"),
        ("    jsr read_record_signature_header\n", "    jsr open_bounded_wire_header\n"),
        ("    jsr fix_signature_root_offsets\n", "    jsr fix_bounded_wire_offsets\n"),
        ("    lda signature_group_count\n    beq .plain\n    pla\n", """    lda signature_wire_count
    beq .plain
    pla
    ; The trailer hook follows the low-byte store, even when it wrapped.
    tya
    bne +
    dec code_page
    dec put_byte+2
+   dey
    lda signature_group_descriptor
    jsr put
"""),
        ("    lda signature_group_count\n    asl\n", "    lda signature_wire_count\n    asl\n"),
        ("    lda signature_group_roots,x\n", "    lda signature_wire_words,x\n"),
        ("    cpx signature_group_count\n", "    cpx signature_wire_count\n"),
    ):
        if text.count(old) != 1:
            raise ValueError("Bounded signature trailer hook moved")
        text = text.replace(old, new)
    signatures.write_text(text)
    configure_fixed_array_publisher(source, readyos=readyos)

    if not readyos:
        configure_standalone_fixed_array_publisher(source)
        cold = source / "publishercold.asm"
        text = cold.read_text()
        cold.write_text(text.replace("    jsr unpack_staged_block\n", """    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    jsr unpack_two_staged_blocks
    pla
    sta $01
    plp
"""))
    configure_bounded_publisher_pack(source.parent / "tools/pack_boot.py", readyos)


def configure_fixed_array_publisher(source, *, readyos=False):
    trailer_fit = (
            (".finish:\n    ldy .cursor+1\n!if public_array_native {\n", """.finish:
    ldy .cursor+1
!ifdef native_fixed_array_signatures {
    !if public_array_native = 0 { !error "Fixed-array publication needs native Array trailers" }
    ; A public Array object always has an initializer tail.
    lda magic+2
    cmp #object_public_array
    bcc .arrays
    lda .ordinal+1
    lsr
    lsr
    sec
    sbc #1
    jsr put
schema_initializer_tail:
    jmp append_array_initial
.arrays:
    cmp #object_array_initial
    bcs schema_initializer_tail
.done:
    rts
} else {
!if public_array_native {
"""),
            (".done:\n    rts\n.records:\n", """.done:
    rts
}
.records:
"""),
            ("    sta .marker+1\n    lda #4\n    sta .stride+1\n    lda .marker+1\n", """    sta .marker+1
!ifdef native_fixed_array_signatures {
    ldy #4
    sty .stride+1
} else {
    lda #4
    sta .stride+1
    lda .marker+1
}
"""),
    ) if readyos else ()
    for name, replacements in (
        ("schemapublisher.asm", (
            ("signature_wire_words = signature_wire_count+1\n"
             "signature_emit_has_capacity = signature_wire_words+4\n", """!ifdef native_fixed_array_signatures {
    ; Trailer emission finishes before the annex encoder uses its offsets.
    signature_wire_bytes = signature_emit_offsets_lo
    signature_emit_has_capacity = signature_wire_count+1 ; selected version, or zero
    !if signature_wire_bytes+16 > signature_emit_offsets_hi {
        !error "Managed wire bytes exceed the idle annex offsets"
    }
} else {
    signature_wire_words = signature_wire_count+1
    signature_emit_has_capacity = signature_wire_words+4
}
"""),
            ("    lda signature_emit_has_capacity\n    beq +\n    ldx #object_string_value\n", """    lda signature_emit_has_capacity
    beq +
!ifdef native_fixed_array_signatures {
    tax
} else {
    ldx #object_string_value
}
"""),
        )),
        ("signaturepublish.asm", (
            ("    lda signature_wire_count\n    asl\n    asl\n", """    lda signature_wire_count
    asl
!ifndef native_fixed_array_signatures {
    asl
}
"""),
            ("    lda signature_wire_words,x\n    jsr put\n    lda #0\n    jsr put\n", """!ifdef native_fixed_array_signatures {
    lda signature_wire_bytes,x
    jsr put
} else {
    lda signature_wire_words,x
    jsr put
    lda #0
    jsr put
}
"""),
        )),
        ("emittrailers.asm", trailer_fit + (
            ("    adc #4\n    sta .ordinal+1\n", """    adc #4
!ifdef native_fixed_array_signatures {
    bcc +
    jmp emit_limit
+
}
    sta .ordinal+1
"""),
        )),
    ):
        path = source / name
        text = path.read_text()
        for old, new in replacements:
            if text.count(old) != 1:
                raise ValueError(f"Fixed-array signature publication hook moved in {name}")
            text = text.replace(old, new)
        path.write_text(text)


def configure_standalone_fixed_array_publisher(source):
    main = source / "main.asm"
    text = main.read_text()
    setting = ("schema_publisher_input_ram = schema_publisher_ram+"
               "(schema_publisher_pages-schema_publisher_stock_pages+1)*$100\n")
    if text.count(setting) != 1:
        raise ValueError("Standalone publisher packet placement moved")
    main.write_text(text.replace(setting, """schema_publisher_suffix_page = schema_publisher_pages-schema_publisher_stock_pages+1
!ifdef native_fixed_array_signatures {
    ; The first stock page retains the entry JMP and carries the stream head.
    schema_publisher_input_ram = schema_publisher_ram+$10
} else {
    schema_publisher_input_ram = schema_publisher_ram+schema_publisher_suffix_page*$100
}
"""))
    loader = source / "recordstockloader.asm"
    text = loader.read_text()
    old = "(schema_publisher_input_ram-schema_publisher_ram)/$100"
    if text.count(old) != 1:
        raise ValueError("Standalone publisher disk route moved")
    loader.write_text(text.replace(old, "schema_publisher_suffix_page"))


def configure_bounded_publisher_pack(path, readyos):
    text = path.read_text()
    helper = """def bounded_publisher_blocks(code, symbols):
    target = symbols["schema_publisher_ram"]
    split = int.from_bytes(code[:2], "little")
    if not 0 < split < len(code)-2:
        raise ValueError("Invalid banked publisher boundary")
    resident, banked = code[2:2+split], code[2+split:]
    bank = symbols["bounded_publisher_ram"]
    prefix = struct.pack("<H", bank) + pack_block(banked)
    suffix = struct.pack("<H", target) + pack_block(resident)
    if bank+len(banked) > symbols.get("record_frame_compiler_ram", symbols["asm_bounded_gate_rows"]):
        raise ValueError("Decoded publisher crosses the next banked worker")
    if unpack_stream_block(prefix, 2) != (banked, len(prefix)):
        raise ValueError("Banked publisher changes during packing")
    if target+len(resident) > symbols["bounded_publisher_decoder"]:
        raise ValueError("Decoded publisher crosses its decoder")
    return resident, prefix, suffix


def pack_bounded_publisher(code, symbols, stage):
    target = symbols["schema_publisher_ram"]
    resident, prefix, suffix = bounded_publisher_blocks(code, symbols)
    if check_in_place(suffix, stage+len(prefix), target) != resident:
        raise ValueError("Packed publisher changes decoded bytes")
    if stage+len(prefix)+len(suffix) > symbols["bounded_publisher_decoder"]:
        raise ValueError("Packed publisher crosses its decoder")
    return prefix + suffix


"""
    text = text.replace("def check_in_place(", helper + "def check_in_place(", 1)
    if readyos:
        before = """        wire = struct.pack("<H", target) + pack_block(code)
        if check_in_place(wire, stage, target) != code:
            raise ValueError("Packed record compiler changes decoded bytes")
        schema_publisher = checked_header(wire, symbols["schema_publisher_stock_pages"] * 256, 0)
"""
        after = """        publisher_bank = b""
        if "native_fixed_array_signatures" in symbols:
            resident, prefix, suffix = bounded_publisher_blocks(code, symbols)
            if symbols["bounded_publisher_main_stage"]+len(suffix) > symbols["bounded_publisher_decoder"]:
                raise ValueError("Packed publisher reaches the decoder before packet padding")
            if check_in_place(suffix, symbols["bounded_publisher_main_stage"], target) != resident:
                raise ValueError("Packed publisher changes decoded bytes")
            publisher_bank = checked_header(prefix, symbols["bounded_publisher_bank_pages"] * 256, 0)
            schema_publisher = checked_header(suffix, symbols["bounded_publisher_main_pages"] * 256, 0)
        else:
            wire = pack_bounded_publisher(code, symbols, stage)
            schema_publisher = checked_header(wire, symbols["schema_publisher_stock_pages"] * 256, 0)
"""
    else:
        before = """                        wire = struct.pack("<H", target) + pack_block(record_publisher_seed)
                        if len(wire) > loader_at - publisher_stage:
                            raise ValueError("Packed record publisher crosses its loader")
                        if check_in_place(wire, publisher_stage, target) != record_publisher_seed:
                            raise ValueError("Packed record publisher changes its code")
"""
        after = """                        wire = pack_bounded_publisher(record_publisher_seed, symbols, publisher_stage)
                        if len(wire) > loader_at - publisher_stage:
                            raise ValueError("Packed record publisher crosses its loader")
"""
    if text.count(before) != 1:
        raise ValueError("Bounded publisher pack hook moved")
    text = text.replace(before, after)
    if readyos:
        seal = "        starter = seals.with_name(\"schema-stock-start.bin\")\n"
        output = ".write_bytes(stock_start + schema_publisher)"
        if text.count(seal) != 1 or text.count(output) != 1:
            raise ValueError("ReadyOS publisher split packet outputs moved")
        text = text.replace(seal, """        if publisher_bank:
            with seals.open("a") as stream:
                stream.write(f"publisher_bank_sum = ${publisher_bank[-2]:02x}\\n"
                             f"publisher_bank_rolling = ${publisher_bank[-1]:02x}\\n")
""" + seal)
        text = text.replace(output, ".write_bytes(stock_start + publisher_bank + schema_publisher)")
    else:
        stock = "                        publisher = cold[:256] + cold[offset:]\n"
        if text.count(stock) != 1:
            raise ValueError("Standalone publisher stock ordering moved")
        text = text.replace(stock, """                        if offset < 3:
                            raise ValueError("Packed publisher crosses its entry jump")
                        publisher = cold[:256] + cold[max(256, offset):]
""")
    path.write_text(text)


def configure_fixed_array_signature_markers(source):
    fixed_arrays = HERE.parent / "fixed-array-values"
    path = source / "typedshapes.asm"
    text = path.read_text()
    start = "    tya\n    asl\n    asl\n    adc .next_marker\n"
    end = "    bcc .shape_restore\n.ordinary_sig:\n"
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("Fixed-array signature marker hook moved")
    path.write_text(text.replace(start, """!ifdef native_fixed_array_link {
    jmp .measure_signature_marker
} else {
""" + start).replace(end, """    bcc .shape_restore
}
.ordinary_sig:
""") + """
!ifdef native_fixed_array_link {
    !source "src/signature-markers.asm"
}
""")
    copyfile(fixed_arrays / "signature-markers.asm", source / "signature-markers.asm")
    copyfile(fixed_arrays / "signature-rows.asm", source / "fixed-array-signature-rows.asm")


def configure_bounded_wire_kinds(source, readyos):
    configure_fixed_array_signature_markers(source)
    copyfile(HERE.parent / "fixed-array-values" / "shape.asm", source / "fixed-array-shape.asm")
    schema = source / "schemaimage.asm"
    text = schema.read_text()
    if readyos:
        scratch = "record_schema_work = $7db0\n"
        if text.count(scratch) != 1:
            raise ValueError("ReadyOS schema validator scratch moved")
        text = text.replace(scratch, """!ifdef native_fixed_array_signatures {
    record_schema_work = $7dc0
} else {
    record_schema_work = $7db0
}
""")
    hook = '!source "src/signaturelayout.asm"\n'
    if text.count(hook) != 1:
        raise ValueError("Fixed-array schema validator hook moved")
    schema.write_text(text.replace(hook, hook + """!ifdef native_fixed_array_signatures {
    fixed_array_shape_pointer = signature_candidate
    fixed_array_validate_only = 1
    !source "src/fixed-array-shape.asm"
}
"""))
    main = source / "main.asm"
    text = main.read_text()
    if readyos:
        old = "typed_abi_extension_bytes = $be"
        new = """!ifdef native_fixed_array_link {
        ; The compact schema validator leaves space for this longer suffix.
        typed_abi_extension_bytes = $10c
    } else {
        typed_abi_extension_bytes = $d8
    }"""
        layout = (
            ("schema_seed_pages = 8", "schema_seed_pages = 9"),
            ("!if qualified_heap_first <> 1 { !error \"the type cache must leave the first heap page free\" }",
             "!if qualified_heap_first <> 0 { !error \"the type cache must fit all preview Heap pages\" }"),
        )
        for before, after in layout:
            if text.count(before) != 1:
                raise ValueError("Bounded object schema stock reservation moved")
            text = text.replace(before, after)
        header = source / "asmheader.asm"
        header_text = header.read_text()
        loop = "    bne .occupied\n    dex\n    bne -\n"
        if header_text.count(loop) != 1:
            raise ValueError("ReadyOS qualified cache ownership scan moved")
        header.write_text(header_text.replace(loop, "    bne .occupied\n    dex\n    bpl -\n"))
    else:
        old = "typed_abi_token_bytes = $330\n    typed_abi_end = cache_move_stage+$200"
        new = """!ifdef native_fixed_array_link {
        ; Borrow the idle fifth CPU page while the typed tool is mounted.
        typed_abi_token_bytes = $384
        typed_abi_end = cache_move_stage+$300
    } else {
        typed_abi_token_bytes = $344
        typed_abi_end = cache_move_stage+$200
    }"""
    if text.count(old) != 1:
        raise ValueError("Bounded object typed worker reservation moved")
    main.write_text(text.replace(old, new))
    path = source / "typedabi.asm"
    text = path.read_text()
    result = "    cmp #pointer_result_word\n    bne .bad\n.pointer:\n"
    if text.count(result) != 1:
        raise ValueError("Bounded object result validation moved")
    text = text.replace(result, """    cmp #pointer_result_word
    beq .pointer
    cmp #typed_bounded_string_result
    bne .bad
    pha
    lda magic+2
    cmp #object_string_value
    pla
    bcs .result
    bcc .bad
.pointer:
""")
    argument = """    cmp #typed_argument_limit+1
    bne .invalid
    lda magic+2
    cmp #object_record_signature
    bcs .word
"""
    if text.count(argument) != 1:
        raise ValueError("Bounded object argument validation moved")
    path.write_text(text.replace(argument, """    cmp #typed_bounded_string_argument
    beq .bounded
    cmp #typed_argument_limit+1
    bne .invalid
    lda magic+2
    cmp #object_record_signature
    bcs .word
    bcc .invalid
.bounded:
    lda magic+2
    cmp #object_string_value
    bcs .pair
""").replace("    inx\n.word:\n", ".pair:\n    inx\n.word:\n"))


def configure_bounded_signed_annex(source, readyos):
    for name, old, new in (
        ("encodeannex.asm", "    lda signature_emit_root_count\n    beq .bad_bound\n",
         "    lda signature_emit_root_count\n"),
        ("encodeannex.asm", "    lda record_annex_signed\n    beq +\n    jsr encode_signature_roots\n",
         "    lda signature_emit_root_count\n    beq +\n    jsr encode_signature_roots\n"),
        ("annex.asm", "    ldy #0\n    lda rs_cursor\n    cmp rs_end\n    bne .count\n"
         "    lda rs_cursor+1\n    cmp rs_end+1\n    beq .bad\n.count:\n!ifdef record_signature_annex {\n"
         "    jsr read_signature_annex_counts\n} else {\n",
         "!ifdef record_signature_annex {\n"
         "    jsr read_signature_annex_counts ; the checked reader handles an empty extent\n} else {\n"
         "    ldy #0\n    lda rs_cursor\n    cmp rs_end\n    bne .count\n"
         "    lda rs_cursor+1\n    cmp rs_end+1\n    beq .bad\n.count:\n"),
        ("annex.asm", "    ora annex_count\n    beq .bad\n    lda annex_count\n",
         "    lda annex_count          ; validate_signature_groups checks versions with no roots\n"),
        ("signaturevalidate.asm", "    lda (signature_candidate),y\n    beq .bad_header\n",
         "    lda (signature_candidate),y\n    beq .no_groups\n"),
        ("signaturevalidate.asm", ".finish:\n    lda sv_seen\n    beq .bad\n    jmp finish_record_signature_layout\n",
         ".finish:\n    lda sv_seen\n    bne .checked\n.no_groups:\n    lda magic+2\n"
         "    cmp #object_string_value\n    bcc .bad\n.checked:\n    jmp finish_record_signature_layout\n"),
    ):
        path = source / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"Bounded string signed annex hook moved in {name}")
        path.write_text(text.replace(old, new))
    publisher = source / "schemapublisher.asm"
    text = publisher.read_text()
    branch = ".restore_start" if readyos else ".patched"
    hook = f"    sta magic+2\n    cmp #object_record_signature\n    bcc {branch}\n.cursor:\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded string signature fixup hook moved")
    publisher.write_text(text.replace(hook, f"    sta magic+2\n    lda signature_emit_root_count\n    beq {branch}\n.cursor:\n"))


def configure_bounded_actual_dispatch(source, readyos):
    typed = source / "typedparse.asm"
    text = typed.read_text()
    hook = "    lda compile_arg_words-1,y\n    jsr set_record_call_arity\n"
    if text.count(hook) != 1:
        raise ValueError("Bounded external arity hook moved")
    typed.write_text(text.replace(hook, "    lda #<banked_set_bounded_call_arity\n    nop\n"
                                      "    jsr bank_bounded_signature_call\n"))
    reference = source / "refparse.asm"
    text = reference.read_text()
    anchor = ".expected: !byte 0\n.forwarded_slot:"
    if text.count(anchor) != 1:
        raise ValueError("Array argument expected-kind byte moved")
    reference.write_text(text.replace(anchor, ".expected: !byte 0\narray_argument_expected = .expected\n.forwarded_slot:"))
    text = reference.read_text()
    for anchor, label in (
        ("    stx .forwarded_slot\n", "append_forwarded_array_actual"),
        ("    stx array_reference_id\n    lda term_count\n", "append_owned_array_actual"),
    ):
        if text.count(anchor) != 1:
            raise ValueError(f"Array argument construction moved at {label}")
        text = text.replace(anchor, f"{label} = *\n" + anchor)
    reference.write_text(text)
    public = source / ("publicarraycallers.asm" if readyos else "publicarrayparse.asm")
    text = public.read_text()
    old = "    sta .expected+1\n" if readyos else "    sta .expected\n"
    if text.count(old) != 1:
        raise ValueError("Public Array argument dispatch moved")
    entry = "bounded_actual_entry" if readyos else "bounded_actual_veneer"
    text = text.replace(old, f"    jmp {entry}\nunpooled_array_actual:\n")
    if readyos:
        text = text.replace(".expected:\n    cmp #0\n", "    cmp array_argument_expected\n")
        text = text.replace("    cmp #type_word\n    lda #signature_array\n    bcc +\n",
                            "    lsr                        ; byte is odd, word is even\n"
                            "    lda #signature_array\n    bcs +\n")
    else:
        text = text.replace("cmp .expected", "cmp array_argument_expected")
        text = text.replace(".expected: !byte 0\n", "")
    text = text.replace(".span: !word 0", ".span: !word 0\npublic_array_actual_span = .span")
    public.write_text(text)


def configure_bounded_parameter_classifier(parser):
    text = parser.read_text()
    start = text.index("    ldx #typed_argument_boolean\n")
    end = text.index("\nscalar_type:\n", start)
    reference = text[text.index(".reference:\n", start):end]
    reference = reference.replace(".kind_done:\n    txa\n    rts\n", "")
    parser.write_text(text[:start] + """!ifndef native_fixed_array_signatures {
    ldx #typed_argument_boolean
}
    cmp #type_boolean
    beq .kind_done
!ifdef native_fixed_array_signatures {
    bcs .managed_kind
    cmp #type_word+1
    bcc .scalar_kind
} else {
    ldx #typed_argument_string
    cmp #var_array|var_string|type_byte
    beq .kind_done
    ; The named type reader yields a nonzero kind or diagnoses the source.
    cmp #type_word+1
    bcc .scalar_kind
}
    sbc #var_pointer|type_byte
    cmp #2
    bcs .bad_kind
    adc #typed_argument_byte_pointer
    rts
!ifdef native_fixed_array_signatures {
.managed_kind:
    and #$7f
    clc
    rts
}
.scalar_kind:
    eor #type_byte|type_word
    rts
.kind_done:
!ifdef native_fixed_array_signatures {
    lda #typed_argument_boolean
} else {
    txa
}
    rts
""" + reference + text[end:])


def configure_readyos_signature_hooks(source):
    for name, old, new in (
        ("parser.asm", "    +punctuation '.'\n    jsr peek\n", "    +punctuation '.'\nrecord_program_end_hook:\n    jsr peek\n"),
        ("typeddeclarations.asm", "    lda ident                      ; synthetic state names carry bit seven\n",
         "    jsr save_bounded_signature      ; returns ident, including synthetic state names\n"),
        ("typeddeclarations.asm", "    jsr declare_function_result\n", "    jsr declare_bounded_function_result\n"),
        ("recordresults.asm", "declare_record_pointer_result:\n",
         "declare_record_pointer_result:\n"
         "    !if * <> declare_bounded_function_result { !error \"bounded result reader moved\" }\n"),
        ("recordparameterhooks.asm", "record_compare_header_hook,$20,compare_record_parameters\n",
         "record_compare_header_hook,$20,compare_bounded_signatures\n"),
        ("recordparameterhooks.asm", "record_result_declare_hook,$20,declare_record_pointer_result\n",
         "record_program_end_hook,$20,finish_bounded_program\n"),
    ):
        path = source / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"ReadyOS signature hook moved in {path.name}")
        path.write_text(text.replace(old, new))


def configure_standalone_signature_hooks(source):
    for name, old, new in (
        ("parser.asm", "    +punctuation '.'\n    jsr peek\n", "    +punctuation '.'\n    jsr finish_bounded_program\n"),
        ("typeddeclarations.asm", "    lda ident                      ; synthetic state names carry bit seven\n",
         "    jsr save_bounded_signature      ; returns ident, including synthetic state names\n"),
        ("parsecalltypes.asm", "    jmp compare_record_parameters\n", "    jmp compare_bounded_signatures\n"),
        ("main.asm", "phase_token_budget = $220c-", "phase_token_budget = $2214-"),
        ("main.asm", "scanner_stock_bytes = scanner_token_bytes+$50\n",
         "scanner_stock_bytes = scanner_token_bytes+$51\n"),
        ("main.asm", "record_value_file_pages = record_value_base_pages+3\n",
         "record_value_file_pages = record_value_base_pages+3+bounded_signature_stock_pages\n"),
        ("main.asm", "record_assignment_stock_reu+$300 > asm_graph_cache_reu",
         "record_assignment_stock_reu+$300+bounded_signature_stock_pages*$100 > asm_graph_cache_reu+$200"),
        ("recordstockloader.asm", "    jsr .transfer_page\n    inc record_stock_loaded\n", """    jsr .transfer_page
    ; Decode the verified pages beneath KERNAL before marking stock loaded.
    lda #>bounded_signature_stock_reu
    sta dma_reu+1
    lda #>bounded_signature_stage
    sta dma_c64+1
    lda #bounded_signature_head_pages
    sta dma_len+1
    lda #$91
    jsr dma
    jsr bounded_signature_stage
    inc record_stock_loaded
"""),
    ):
        path = source / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"Standalone signature hook moved in {path.name}")
        path.write_text(text.replace(old, new))


def configure_readyos_header_mount(source, *, signature_preview):
    prelude_pages = 4 if signature_preview else 2
    if signature_preview:
        main = source / "main.asm"
        text = main.read_text()
        field = "asm_typed_parse_bytes = $57+2*public_array_native-public_array_callers"
        schema = "asm_typed_schema_bytes = $36"
        typed = "asm_typed_token_bytes = $336"
        if any(text.count(entry) != 1 for entry in (field, schema, typed)):
            raise ValueError("ReadyOS typed Parse stock split moved")
        # The Parse helper packet needs room for the selector gates.
        # Keep the assembler's key shadow stable and put its suffix in
        # the measured slack of the checked schema seed.
        main.write_text(text.replace(field, field + "-10").replace(
            typed, typed + "+28").replace(schema, schema + "+38"))
    for name, old, new in (
        ("main.asm", "record_value_parse_prelude_end = record_value_packet_ram+$100\n",
         f"record_value_parse_prelude_end = record_value_packet_ram+${prelude_pages}00\n"),
        ("named-string-entries.asm", "named_string_worker_ram = $033c\n",
         "named_string_worker_ram = $033f\n"),
        ("named-string-entries.asm", "> $03fc", "> $03fe"),
        ("named-string-readyos.asm", "named_string_handoff_bytes = $5a\n",
         "named_string_handoff_bytes = $4c\n"),
        ("providers.asm", "indexed_activation_site:\n    lda required_heap_providers\n",
         """indexed_activation_site:
    lda required_providers
    bit readyos_comparator_pending
    bne .mount_index
    lda required_heap_providers
"""),
        ("providers.asm", """    and #$ff-(provider_vars|provider_array)
    beq .mark_active
    lda providers_to_load
    and #%0011
""", """    and #%0011
"""),
        ("providers.asm", "    bne .mounted\n    jsr prepare_indexed_gateway\n",
         "    bne .mounted\n.mount_index:\n    jsr prepare_indexed_gateway\n"),
        ("stringcompare.asm", """.prefix:
    plp
    beq .equal
    bcc .less
    bcs .greater
.different:
    pla                          ; discard the length flags
    bcc .less
""", """.prefix:
    plp
    beq .equal
    bne .ordered
.different:
    pla                          ; discard the length flags
.ordered:
    bcc .less
"""),
    ):
        path = source / name
        text = path.read_text()
        if text.count(old) != 1:
            raise ValueError(f"ReadyOS string header placement moved in {name}")
        path.write_text(text.replace(old, new))
    packer = source.parent / "tools/pack_boot.py"
    text = packer.read_text()
    old = "0x033C <= target < end <= 0x03FC"
    if text.count(old) != 1:
        raise ValueError("ReadyOS named-string cold bounds moved")
    packer.write_text(text.replace(old, "0x033C <= target < end <= 0x03FE"))
    with (source / "stringcompare.asm").open("a") as stream:
        stream.write("\n; The checked comparator restores the complete shared slot.\n"
                     "!fill heap_state-*,0\n")


def configure_string_scratch(stage):
    dispatch = stage / "src/stringreference.asm"
    source = dispatch.read_text()
    guard = "    bit wide_array_mode\n    bpl +\n    ldy last_error\n    bne .range\n"
    old = ".reference:\n" + guard + "+   jsr array_reference_mode\n"
    entry = "dispatch_wide_operation:\n    txa\n"
    if source.count(old) != 1 or source.count(entry) != 1:
        raise ValueError("String write dispatch guard moved")
    # Check for a pending error before a whole-string result copy can write
    # to its destination. Reuse the borrowed-store guard without growing Run.
    source = source.replace(old, ".reference:\n    jsr array_reference_mode\n")
    dispatch.write_text(source.replace(entry, "dispatch_wide_operation:\n" + guard + "+   txa\n"))

    concat = stage / "src/stringconcat.asm"
    source = concat.read_text()
    old = "    cmp #>string_character_buffer\n"
    if source.count(old) != 1:
        raise ValueError("String concatenation page guard moved")
    concat.write_text(source.replace(old, "string_concat_limit = *+1\n" + old))

    compare = stage / "src/stringexpressionrun.asm"
    source = compare.read_text()
    old = "#>string_character_buffer\n"
    if source.count(old) != 3:
        raise ValueError("String comparison page guards moved")
    source = source.replace(old, "string_concat_limit\n")
    old = "    clc\n    adc string_expression_origin,x\n"
    if source.count(old) != 1:
        raise ValueError("String comparison address calculation moved")
    source = source.replace(old, "    ; expression_origin_at returned carry clear.\n"
                                 "    adc string_expression_origin,x\n")
    # Encode less/equal/greater as 0/1/2 in the old comparison extent.
    start = source.index(".prefix:\n")
    stop = source.index(".range:\n", start)
    tail = """.prefix:
    plp
    beq .equal
    bne .order
.different:
    pla                         ; discard the length flags and preserve byte order
.order:
    lda #0
    rol
    asl
    cmp #1                      ; restore the original comparison carry
    bne .return                 ; the result is zero or two
.equal:
    lda #1
.return:
    ldx #0
    rts
"""
    compare.write_text(source[:start] + tail + source[stop:])

    runner = stage / "src/runner.asm"
    source = runner.read_text()
    old = "runner_entry:\n    jsr ensure_resident\n"
    new = """runner_entry:
    lda #>string_character_buffer
    sta string_concat_limit
    jsr ensure_resident
"""
    if source.count(old) != 1:
        raise ValueError("String workspace reset site moved")
    source = source.replace(old, new)
    before_call = "    ldy run_arg_bytes\n    beq .call\n    tsx\n    stx run_stack\n"
    if before_call in source:
        source = source.replace(before_call, "    tsx\n    stx run_stack\n    ldy run_arg_bytes\n    beq .call\n")
    if source.count("    tsx\n    stx run_stack\n    ldy run_arg_bytes\n    beq .call\n") != 1:
        raise ValueError("Run stack save moved")
    old = "    stx run_high\n    ldy run_arg_bytes\n    beq .result\n"
    if source.count(old) != 1:
        raise ValueError("Run stack cleanup moved")
    # Run saves SP even for zero arguments. Always restore it and use the
    # five recovered bytes for the reset. The snapshot return stays put.
    runner.write_text(source.replace(old, "    stx run_high\n"))


def configure_pool_reference(stage, readyos):
    main = stage / "src/main.asm"
    source = main.read_text()
    source, count = subn(r"(?m)^(access_captured_frame_string = frame_string_pair_ram\+\$)([0-9a-f]+)$",
                         lambda entry: entry[1] + f"{int(entry[2], 16) - 1:x}", source)
    if count != 1:
        raise ValueError("Captured string entry address moved")
    main.write_text(source)
    resolver = stage / "src/framestringpair.asm"
    source = resolver.read_text()
    # The resolver keeps aux and returns A/X. None of its callers retain
    # ptr across this call, including the Record copy that fills ptr next.
    capacity = ".capacity: !byte 0\n"
    if source.count(capacity) != 1:
        raise ValueError("String resolver capacity scratch moved")
    source = source.replace(capacity, "").replace("sty .capacity", "sty ptr").replace("ldy .capacity", "ldy ptr")
    start = source.index("    txa\n    and #$f0\n")
    stop = source.index(".bad:\n", start)
    source = source[:start] + """    txa
    eor #array_reference
    cmp #$10
    bcs .bad
    lsr                         ; owner in A, physical page bit in carry
    bpl .page
.owned:
    tya
    bne .bad
    txa
    lsr
    lda wide_array_slot
.page:
    bcc .lower
    ora #>array_upper_ram
    tax
    pla
    tay
    clc
    adc ptr
    bcs .bad_frame
    tya
    rts
.lower:
    ; A one-byte offset and capacity can cross only into the upper page.
    ora #>array_data_ram
    tax
    pla
    rts                         ; carry clear from the branch to .lower
""" + source[stop:]
    old = "    cpx #0\n    bne .bad_frame\n"
    if source.count(old) != 1:
        raise ValueError("Captured string shape check moved")
    source = source.replace(old, "    cpx #0\n    bne .pool\n")
    old = "    jmp validate_frame_string_address\n"
    if source.count(old) != 1:
        raise ValueError("Frame string validation entry moved")
    source = source.replace(old, old + """.pool:
    ; Without a live value, this entry can still contain Link scratch.
    ldy #>string_character_buffer
    cpy string_concat_limit
    beq .bad_frame
    ldy ptr
    jmp string_pool_resolve
""")
    old = """    lda wide_array_mode
    cmp #array_reference|array_element_address
    beq .span
    and #$0f
    bne .range
.span:
"""
    new = """    lda #$0f-array_element_address
    bit wide_array_mode
    bne .pool_character
"""
    if source.count(old) != 1:
        raise ValueError("Captured string character entry moved")
    source = source.replace(old, new)
    # A direct stack-character address request has a nonzero slot lane.
    source, count = subn(r"(\.header:\n(?:    bmi \.range\n)?)    tax\n    beq \.address\n",
                         lambda header: header[1] + "    ora wide_array_slot\n    beq .address\n", source)
    if count != 1:
        raise ValueError("Captured string length entry moved")
    source += """.pool_character:
    jmp enter_pool_string_character
"""
    resolver.write_text(source)

    frame = stage / "src/framearrayvar.asm"
    source = frame.read_text()
    old = """    ora #array_element_address
    sta wide_array_mode
"""
    if source.count(old) != 1:
        raise ValueError("Captured string address mode moved")
    # Stack character addresses already carry the request in the slot lane.
    # Keep the original mode for the borrowed stack path.
    source = source.replace(old, "")
    failure = ".range" if readyos else ".string_range"
    old = f"    cmp #array_reference\n    bne {failure}\n    ldx #array_element_address/2"
    if source.count(old) != 1:
        raise ValueError("Borrowed frame character address check moved")
    source = source.replace(old, old.replace(f"bne {failure}", "bne enter_pool_string_character"))
    old = f"{failure}:\n    jmp string_range_error\n"
    new = f"""; The pool utility lives in scratch that may contain linker data.
enter_pool_string_character:
    ldy #>string_character_buffer
    cpy string_concat_limit
    bne +
{failure}:
    jmp string_range_error
+   jmp string_pool_prepare_character
"""
    if source.count(old) != 1:
        raise ValueError("Frame string range thunk moved")
    frame.write_text(source.replace(old, new))

    pointers = stage / "src/borrowpointer.asm"
    source = pointers.read_text()
    old = ".invalid:\n    jmp invalid_pointer\n"
    if source.count(old) != 1:
        raise ValueError("Borrowed scalar reference fallback moved")
    pointers.write_text(source.replace(old, "string_pool_pointer_hook = *\n" + old))


def configure_run_start(stage, readyos):
    cache = stage / "src/cache.asm"
    source = cache.read_text()
    old = "    ldx activation_root\n    lda required_slots\n"
    new = """    ldx activation_root
    ; The pool lives in writable scratch. Mount it for every demanding Run.
    bvs .ready
    lda required_slots
"""
    if source.count(old) != 1:
        raise ValueError("Run activation finish moved")
    source = source.replace(old, new)
    if readyos:
        old = """    txa
    pha
    jsr link_with_saved_zp
    pla
    tax
    bcs .done
"""
        if source.count(old) != 1:
            raise ValueError("ReadyOS dependency restore moved")
        source = source.replace(old, """    jsr link_with_saved_zp
    ldx reload_slot
    bcs .done
""")
        old = "    sta required_heap_providers\n    ldx #0\n"
        if source.count(old) != 1:
            raise ValueError("ReadyOS dependency initialization moved")
        source = source.replace(old, "    sta required_heap_providers\n    tax\n")
    else:
        old = """    stx activation_slot
    jsr link_with_saved_zp
    bcs .done
    ldx activation_slot
"""
        if source.count(old) != 1:
            raise ValueError("Standalone dependency restore moved")
        source = source.replace(old, """    txa
    pha
    jsr link_with_saved_zp
    pla
    tax
    bcs .done
""")
    cache.write_text(source)

    if readyos:
        providers = stage / "src/providers.asm"
        source = providers.read_text()
        old = "    bne .ready_to_run\n    jsr prepare_indexed_gateway"
        if source.count(old) != 1:
            raise ValueError("ReadyOS indexed entry moved")
        source = source.replace(old, "    bne .mounted\n    jsr prepare_indexed_gateway")
        old = """    jmp indexed_gateway_ram
.ready_to_run:
    clc
.done:
    rts
    !fill 4,0                ; keep the next resident entry at its fixed address
"""
        new = """    jmp indexed_gateway_ram
.mounted:
    jmp string_value_checkout_ram
.ready_to_run:
    clv
    clc
.done:
    rts
"""
        if source.count(old) != 1:
            raise ValueError("ReadyOS indexed gate tail moved")
        providers.write_text(source.replace(old, new))


def configure_run_demand(stage, readyos):
    main = stage / "src/main.asm"
    source = main.read_text()
    old = "object_typed_end = object_record_signature+2\n"
    new = """object_string_value = object_record_signature+2
object_typed_end = object_string_value+2
provider_string_value = $20 ; second provider byte; needs the indexed Run loan
!if object_typed_end <> object_string_value+2 { !error "Revisit string Run demand for new object versions" }
"""
    if source.count(old) != 1:
        raise ValueError("Bounded string object versions moved")
    main.write_text(source.replace(old, new))
    if readyos:
        linker = stage / "src/linklookup.asm"
        source = linker.read_text()
        old = """    ldy magic+2
    cpy #object_image_relocation
    bcc +
    bit m_entry_pages
    bpl +
    lda #$08                    ; checked pointer catalog
+   sta pending_heap_providers
"""
        new = """    ldy magic+2
    cpy #object_string_value
    bcc +
    lda #provider_string_value|provider_array_indexed
+   cpy #object_image_relocation
    bcc +
    bit m_entry_pages
    bpl +
    ora #$08                    ; checked pointer catalog
+   sta pending_heap_providers
"""
        if source.count(old) != 1:
            raise ValueError("ReadyOS DLL demand binding moved")
        source = source.replace(old, new)
        # Keep the linker inside its fixed resident snapshot. Shift the
        # validated relocation page bit directly into the address carry.
        old = """    lda reloc_work+1,x
    and #rel_second_page
    beq .first_operand_page
    lda candidate_page
    clc
    adc #1
    bne .operand_page
.first_operand_page:
    lda candidate_page
.operand_page:
"""
        new = """!if rel_second_page <> $40 { !error "Relocation page bit moved" }
    lda reloc_work+1,x
    and #rel_second_page
    asl
    asl
    lda candidate_page
    adc #0
"""
        if source.count(old) != 1:
            raise ValueError("ReadyOS relocation page selection moved")
        linker.write_text(source.replace(old, new))
def configure_fixed_array_admission(source, readyos):
    """Allow the finished Run profile to opt in to the two array versions."""
    main = source / "main.asm"
    text = main.read_text()
    old = """object_typed_end = object_string_value+2
provider_string_value = $20 ; second provider byte; needs the indexed Run loan
!if object_typed_end <> object_string_value+2 { !error "Revisit string Run demand for new object versions" }
"""
    new = """provider_string_value = $20 ; second provider byte; needs the indexed Run loan
!ifdef native_fixed_array_admission {
    !ifndef native_fixed_array_signatures { !error "Fixed-array admission requires exact signature validation" }
    !ifndef native_fixed_array_link { native_fixed_array_link = 1 }
    object_typed_end = object_fixed_array_value+2
    provider_array_value = $40
} else {
    object_typed_end = object_string_value+2
}
!ifdef native_fixed_array_link {
    !ifndef native_fixed_array_signatures { !error "Fixed-array Link requires the checked schema validator" }
}
"""
    if text.count(old) != 1:
        raise ValueError("The signed managed version interval moved")
    main.write_text(text.replace(old, new))

    providers = source / "runproviders.asm"
    text = providers.read_text()
    line = "run_heap_providers = heap_window_providers|provider_array_indexed\n"
    if text.count(line) != 1:
        raise ValueError("The per-Run provider invalidation mask moved")
    providers.write_text(text.replace(line, """!ifdef native_fixed_array_admission {
    run_heap_providers = heap_window_providers|provider_array_indexed|provider_array_value
} else {
    run_heap_providers = heap_window_providers|provider_array_indexed
}
"""))

    if readyos:
        linker = source / "linklookup.asm"
        text = linker.read_text()
        line = "    lda #provider_string_value|provider_array_indexed\n"
        if text.count(line) != 1:
            raise ValueError("ReadyOS managed provider demand moved")
        linker.write_text(text.replace(line, line + """!ifdef native_fixed_array_admission {
    cpy #object_fixed_array_value
    bcc +
    ora #provider_array_value
}
"""))

        providers = source / "providers.asm"
        text = providers.read_text()
        sites = (
            ("    bne .mount_index\n    jmp .ready_to_run\n    !fill 2,0\n.mount_index:\n",
             """!ifdef native_fixed_array_admission {
    beq .ready_to_run
} else {
    bne .mount_index
    jmp .ready_to_run
    !fill 2,0
}
.mount_index:
"""),
            ("    !fill 3,0 ; preserve the packed resident layout\n.ready_to_run:\n",
             """!ifndef native_fixed_array_admission {
    !fill 3,0 ; preserve the packed resident layout
}
.ready_to_run:
"""),
        )
        for old, new in sites:
            if text.count(old) != 1:
                raise ValueError("Fixed-array provider fall-through moved")
            text = text.replace(old, new)
        providers.write_text(text)
    runner = source / "runner.asm"
    text = runner.read_text()
    hook = "    stx run_high\n"
    if text.count(hook) != 1:
        raise ValueError("Fixed-array Run return slot moved")
    runner.write_text(text.replace(hook, "fixed_array_run_return_patch = *\n" + hook))


def assemble_stock_block(stage, acme, name, address, assembly, definitions):
    source = stage / f"{name}.asm"
    binary = stage / f"{name}.raw"
    source.write_text(f'''!source "app.sym"
{definitions}
* = {address}
!source "{HERE / assembly}"
''')
    run([acme, "-f", "plain", "--strict-segments", "-l", source.with_suffix(".sym"),
         "-o", binary, source.name], cwd=stage, check=True)
    return binary.read_bytes()


def extend_indexed_worker(stage, output, layout, boot, acme, indexed_worker):
    workspace = layout["string_concat_buffer"]
    checkout = layout["string_value_checkout_ram"]
    floor = layout["string_value_floor"]
    worker = assemble_stock_block(stage, acme, "string-value-worker", "string_concat_buffer",
                                  "string-value-pool.asm",
                                  "string_value_source = ptr\nstring_value_external_floor = 1")
    if len(worker) > 256:
        raise ValueError("String value worker exceeds its Run scratch page")
    wire = pack("<H", workspace) + boot["pack_block"](worker)
    if boot["check_in_place"](wire, layout["string_value_stock_stage"], workspace) != worker:
        raise ValueError("String value worker stock changes its decoded bytes")
    worker_symbols = (stage / "string-value-worker.sym").read_text()
    for operation in ("reserve", "release", "snapshot"):
        name = f"string_value_{operation}"
        entry = search(rf"\b{name}\s*=\s*\$([0-9a-f]+)", worker_symbols)
        if entry is None or int(entry[1], 16) != layout[name + "_entry"]:
            raise ValueError(f"{name} does not match the compiler's Run entry")
    span = search(r"\bstring_value_span\s*=\s*\$([0-9a-f]+)", worker_symbols)
    if span is None:
        raise ValueError("String value span entry is missing")
    stock_stage = layout["string_value_stock_stage"]
    stock_size = layout["string_value_stock_bytes"]
    for name in ("string_pool_reference", "string_pool_character", "string_pool_pointer_hook"):
        path = name.replace("_", "-")
        output_code = assemble_stock_block(stage, acme, path, name, path + ".asm",
                                           f"string_value_span = ${span[1]}")
        begin = layout[name]
        end = begin + len(output_code)
        if end > layout[name + "_end"]:
            raise ValueError(f"{name} exceeds the idle Link lanes")
        if begin < stock_stage + stock_size and stock_stage < end:
            raise ValueError(f"{name} overlaps its packed worker input")
        block = pack("<H", begin) + boot["pack_block"](output_code)
        if boot["unpack_stream_block"](block, 2) != (output_code, len(block)):
            raise ValueError(f"{name} stock changes its decoded bytes")
        wire += block
    if "native_fixed_array_admission" in layout:
        arrays = run_path(str(HERE.parent / "fixed-array-values" / "run_stock.py"))
        array_output = output / "array-run"
        native_symbols = arrays["read_symbols"](stage / "string-value-worker.sym")
        arrays["build_run_stock"](array_output, layout | native_symbols,
                                  bool(layout["hosted"]), acme)
        fixed_checkout = array_output / "fixed-array-run-checkout.prg"
        if "record_aggregate_run_loan" in layout:
            aggregate = run_path(str(HERE.parent / "public-record-abi" / "aggregate_run_stock.py"))
            record_output = output / "record-run"
            aggregate["build_stock"](stage / "app.sym", array_output / "fixed-array-run-worker.sym", record_output, acme)
            raw_checkout = aggregate["build_seed"](layout, fixed_checkout, record_output, acme)
        else:
            raw_checkout = fixed_checkout.read_bytes()
        begin, payload = int.from_bytes(raw_checkout[:2], "little"), raw_checkout[2:]
        if begin < stock_stage + stock_size or begin != layout["fixed_array_bundle_checkout_ram"]:
            raise ValueError("Fixed-array checkout overlaps its indexed bundle input")
        block = pack("<H", begin) + boot["pack_block"](payload)
        if boot["unpack_stream_block"](block, 2) != (payload, len(block)):
            raise ValueError("Fixed-array checkout changes during indexed bundle packing")
        wire += block
    definitions = ""
    if "readyos_string_header_stock" in layout:
        raw = (stage / "app.raw.prg").read_bytes()
        origin = int.from_bytes(raw[:2], "little") - 2
        comparator = raw[layout["seed_string_compare"]-origin:layout["end_string_compare"]-origin]
        begin = layout["compare_checked_strings"]
        if (not comparator or comparator[-1] != 0
                or begin + len(comparator) != layout["heap_state"]):
            raise ValueError("String comparator no longer identifies the restored Run slot")
        offset = stock_size - 2 - len(comparator)
        if len(wire) > offset - 2 or offset // 256 != stock_size // 256 - 1 or len(comparator) > 128:
            raise ValueError(f"String comparator crosses the last checked Run page "
                             f"({len(wire)} packed; {offset-2} available before comparator)")
        # The same footer seals the full packet and the raw comparator
        # suffix. Bring the two rolling sums to the suffix's starting salt
        # before appending it. Pool-only damage then leaves the suffix valid.
        prefix = wire.ljust(offset - 2, b"\0")
        low, rolling = boot["rolling_sum"](prefix)
        salt = offset & 255
        wire = prefix + bytes(((-low - rolling) & 255, (salt + rolling) & 255)) + comparator
        definitions = (f"string_comparator_stock = string_value_stock_stage+{offset}\n"
                       f"string_comparator_bytes = {len(comparator)}\n")
    stock = boot["checked_header"](wire, stock_size, 0)
    if definitions and boot["rolling_sum"](stock[offset:], offset & 255) != (0, 0):
        raise ValueError("String comparator suffix does not match the checked footer")
    print(f"String value Run stock uses {len(wire)} packed bytes of {stock_size - 2} available.")
    seal = int.from_bytes(stock[-2:], "little")
    loader = assemble_stock_block(stage, acme, "string-value-checkout", "string_value_checkout_ram",
                                  "string-value-native-run.asm",
                                  definitions + f"string_value_stock_seal = ${seal:04x}")
    checkout_offset = checkout - layout["indexed_run_ram"]
    if len(loader) > floor - checkout or len(indexed_worker) > checkout_offset:
        raise ValueError("String value checkout overlaps the indexed worker or its cursor")
    (output / "probe.string-value").write_bytes(stock)
    combined = indexed_worker.ljust(checkout_offset, b"\0") + loader
    return combined.ljust(layout["indexed_run_end"] - layout["indexed_run_ram"], b"\0")
