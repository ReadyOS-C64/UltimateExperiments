"""Build the checked ReadyOS private Record compiler loan."""

from os import environ
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from struct import pack
from subprocess import run


HERE = Path(__file__).resolve().parent
COMMON = run_path(str(HERE / "native_standalone.py"))
PARSE_ROUTES = COMMON["PARSE_ROUTES"] + COMMON["PACKED_PARSE_ROUTES"] + (
    "record_value_operand", "record_value_width")
PUBLIC_PARSE_ROUTES = COMMON["PUBLIC_PARSE_ROUTES"]
EMIT_ROUTES = COMMON["EMIT_ROUTES"]
SNAPSHOT_FIELDS = ("emit_record_snapshot", "emit_record_argument_kind",
                   "record_value_call_arity", COMMON["GUARD_ROUTE"])
SNAPSHOT_ROUTES = SNAPSHOT_FIELDS + ("install_record_snapshot",)
STOCK_FIELDS = ("record_value_emit_bytes", "record_value_stock_low", "record_value_stock_high",
                "record_value_emit_low", "record_value_emit_high")
EMIT_PRELUDE_FIELDS = ("record_value_emit_prelude_low", "record_value_emit_prelude_high")
PARSE_PRELUDE_FIELDS = ("record_value_parse_prelude_low", "record_value_parse_prelude_high")
RESULT_FIELD_PARSE_ROUTES = COMMON["RESULT_FIELD_PARSE_ROUTES"][:2] + ("verified_leaf",)
edit = COMMON["edit"]
read_symbols = COMMON["read_symbols"]
write_routes = COMMON["write_routes"]


def configure(stage, *, record_results=False):
    source = stage / "src"
    routes = dict.fromkeys(PARSE_ROUTES + EMIT_ROUTES + SNAPSHOT_ROUTES, 0x6000)
    routes.update(zip(STOCK_FIELDS, (103, 0, 0, 0, 0)))
    if record_results:
        routes.update(dict.fromkeys((COMMON["RESULT_PARSE_ROUTE"], COMMON["RESULT_EMIT_ROUTE"]), 0x6000))
        routes.update(dict.fromkeys(COMMON["RESULT_ASSIGNMENT_ROUTES"] +
                                    ("read_readyos_assignment_emit", "emit_record_call_snapshot",
                                     "emit_pascal_record_guard"), 0x6000))
        routes.update(dict.fromkeys(EMIT_PRELUDE_FIELDS, 0))
        routes.update(dict.fromkeys(PARSE_PRELUDE_FIELDS, 0))
        routes.update(dict.fromkeys(RESULT_FIELD_PARSE_ROUTES + COMMON["RESULT_FIELD_EMIT_ROUTES"]
                                    + ("classify_result_write",), 0x6000))
        routes.update(dict.fromkeys(COMMON["FORMAL_COPY_ROUTES"], 0x6000))
        COMMON["configure_result_routes"](source, hosted=True)
        COMMON["configure_result_fields"](source, hosted=True)
    write_routes(stage, routes)
    copyfile(HERE / "call-key-open.asm", source / "call-key-open.asm")
    main = source / "main.asm"
    if record_results:
        edit(main, "parse_saved_borrowed_value = saved_result_emit_ram+16\n",
             "parse_saved_borrowed_value = expand_parse_scanner\n")
        edit(main, "local_record_app_tail_bytes = $a6+7\n", "local_record_app_tail_bytes = $a6+17\n")
    edit(main, "array_initial_work = $6300", '''native_record_values = 1
; The checked shell restore covers both reader fragments and Emit dispatch.
record_value_loader_ram = host_shell_begin
record_value_loader_tail_ram = saved_result_emit_ram
; Both readers borrow the shell and provider bytes returned by Build.
record_value_dispatch_ram = shell_command_build
record_value_emit_ram = provider_ram+$90
record_value_packet_ram = call_names
!ifdef native_pascal_record_results {
    native_record_result_fields = 1
    record_result_leaf_tag = local_result_id-max_routine_locals
    record_value_parse_prelude_end = record_value_packet_ram+$100
    read_readyos_record_values = record_value_emit_ram
    record_value_parse_failed = record_value_loader_tail_ram
    record_value_packet_end = record_value_packet_ram+$400
    record_result_parse_ram = saved_result_emit_ram
    record_result_parse_tail_bytes = 32
    parse_pascal_record_value = record_result_parse_ram
    record_result_call_child = provider_ram+$ec
    record_result_call_row = record_result_call_child+10
    record_value_emit_stage = module_ram
    record_value_emit_prelude_end = array_initial_work
    record_value_emit_end = array_initial_work
} else {
    record_value_packet_end = record_value_packet_ram+$300
    record_value_emit_stage = module_ram+$100
    record_value_emit_end = record_value_emit_stage+$100
}
load_private_record_values = record_value_loader_ram
emit_record_argument_span = emit_local_assignment
!source "src/record-value-entries.asm"
!if (<record_value_packet_ram) | (record_value_packet_end > compiler_key_ram) {
    !error "private Record input overlaps the key codec or is not page aligned"
}
array_initial_work = $6300''')
    COMMON["configure_call_keys"](source, gateway_extent=40)
    COMMON["configure_record_formals"](source, hosted=True)
    COMMON["configure_packed_arguments"](source, hosted=True)
    COMMON["configure_emit_routes"](source)
    copyfile(HERE / "record-argument-span.asm", stage / "record-argument-span.asm")

    edit(source / "recordhooks.asm", "    lda #0\n    sta record_qualifier_loaded\n",
         "    jsr load_private_record_values\n")
    edit(source / "recordhooks.asm", "    jsr restore_nested_record_tool\n",
         "    jsr install_record_snapshot\n")
    edit(source / "loadnestedrecord.asm", "    jsr unpack_staged_block\n", "    jsr unpack_two_staged_blocks\n")
    edit(source / "loadnestedrecord.asm", "    jmp unpack_two_staged_blocks\n",
         "    lda #3\n    jmp unpack_staged\n")
    hooks = source / "recordparameterhooks.asm"
    for point, old, new in (
        ("record_parameter_kind_hook,$20", "declare_record_parameter", "declare_record_value_parameter"),
        ("record_parameter_note_hook,$20", "note_record_parameter", "note_record_value_parameter"),
        ("record_export_signature_hook,$20", "save_record_parameters", "record_value_export_signature"),
        ("record_alias_signature_hook,$20", "save_record_alias", "record_value_alias_signature"),
        ("record_parameter_operand_hook,$4c", "record_parameter_operand", "record_value_operand"),
        ("record_parameter_width_hook,$20", "record_parameter_width", "record_value_width"),
        ("record_local_select_hook,$20", "select_stack_or_unit_record", "record_value_marked_select"),
        ("record_local_read_field_hook,$4c", "read_stack_or_unit_record", "read_selected_record_value"),
        ("record_local_width_select_hook,$20", "select_stack_or_unit_record", "record_value_marked_select"),
        ("record_local_store_select_hook,$20", "select_stack_or_unit_record", "record_value_marked_select"),
    ):
        edit(hooks, f"+record_patch {point},{old}\n", f"+record_patch {point},{new}\n")

    edit(source / "recordparameters.asm", '''select_record_argument:
    cmp #typed_argument_record_pointer
    bne +
    jmp compile_record_argument
+   sta parser_scratch_end
    jmp compile_reference_argument+3
''', '''select_record_argument:
    jmp select_record_value_argument
    !fill 8,$ea
''')
    edit(stage / "tools/pack_boot.py", "    nested = checked_header(nested, capacity, 0)\n", '''    if "native_record_values" in symbols:
        driver = (Path(__file__).resolve().parents[1] / "record-value-loader.bin").read_bytes()
        offset = len(nested)
        target = symbols["record_value_loader_ram"]
        if not driver or target + len(driver) > symbols["record_value_loader_tail_ram"]:
            raise ValueError("Private Record driver crosses its shell loan")
        nested += struct.pack("<H", target) + pack_block(driver)
        if unpack_stream_block(nested, offset + 2) != (driver, len(nested)):
            raise ValueError("Private Record driver does not round trip")
    nested = checked_header(nested, capacity, 0)
''')
    edit(stage / "tools/pack_boot.py", '''    frame_arguments = frame_arguments.ljust(256, b"\\0")
''', '''    if "native_record_values" in symbols:
        tail = (Path(__file__).resolve().parents[1] / "record-value-loader-tail.bin").read_bytes()
        target = symbols["record_value_loader_tail_ram"]
        if not tail or target + len(tail) > symbols["record_value_dispatch_ram"]:
            raise ValueError("Private Record loader tail crosses its shell loan")
        offset = len(frame_arguments)
        frame_arguments += struct.pack("<H", target) + pack_block(tail)
        if (len(frame_arguments) > 256
                or unpack_stream_block(frame_arguments, offset + 2) != (tail, len(frame_arguments))):
            raise ValueError("Private Record driver tail exceeds the checked frame page")
    frame_arguments = frame_arguments.ljust(256, b"\\0")
''')


def assemble_worker(stage, name, code, *, fields=(), includes=(), defines=()):
    source = stage / f"record-value-{name}.asm"
    image = source.with_suffix(".bin")
    layout = source.with_suffix(".sym")
    base = stage / "record-value-layout.sym"
    if defines:
        filtered = stage / f"record-value-{name}-layout.sym"
        filtered.write_text("".join(line + "\n" for line in base.read_text().splitlines()
                                    if line.split()[0] not in defines))
        base = filtered
    source.write_text(f'!source "{base.name}"\n' + code)
    include_flags = [flag for directory in (HERE, *includes) for flag in ("-I", directory)]
    run([environ.get("ACME", "acme"), *include_flags, "-f", "plain", "--strict-segments",
         "-l", layout, "-o", image, source], cwd=stage, check=True)
    symbols = read_symbols(layout)
    return image.read_bytes(), {name: symbols[name] for name in fields}


def build_workers(stage):
    original = stage / "record-stock.sym"
    symbols = read_symbols(original)
    public = PUBLIC_PARSE_ROUTES if "public_record_value_abi" in symbols else ()
    parse_routes = PARSE_ROUTES + public
    record_results = "native_pascal_record_results" in symbols
    snapshot_fields = SNAPSHOT_FIELDS
    bounded_strings = "native_string_signature_rows" in symbols
    decoded_stock = "stock_cache_enabled" in symbols and bounded_strings
    ordinal_emit = None
    ordinal_emit_stock = b""
    ordinal_emit_seal = ""
    if "ordinal_emit_stock_ram" in symbols:
        ordinal_emit = run_path(str(HERE.parent / "ordinal-types/ordinal_private_emit_transport.py"))
        ordinal_emit_stock = ordinal_emit["build_native_emit_stock"](stage, symbols, environ.get("ACME", "acme"))
        ordinal_emit_seal = (
            f"ordinal_emit_disk_low = {ordinal_emit_stock[-2]}\n"
            f"ordinal_emit_disk_high = {ordinal_emit_stock[-1]}\n"
        )
    loader_fields = ("install_record_snapshot",)
    if record_results:
        parse_routes += COMMON["FORMAL_COPY_ROUTES"] + ("parse_record_storage_value", COMMON["RESULT_PARSE_ROUTE"])
        snapshot_fields += (COMMON["RESULT_EMIT_ROUTE"], "emit_record_call_snapshot",
                            "emit_nonlocal_frame_slot")
    displaced = set(parse_routes + EMIT_ROUTES + snapshot_fields + loader_fields
                    + STOCK_FIELDS + EMIT_PRELUDE_FIELDS + PARSE_PRELUDE_FIELDS
                    + ("load_private_record_values",))
    (stage / "record-value-layout.sym").write_text("\n".join(
        line for line in original.read_text().splitlines()
        if line.strip() and line.split()[0].split("+", 1)[0] not in displaced
    ) + "\n")
    if bounded_strings:
        names = ("save_string_signature", "check_string_signature", "bounded_signature_mismatch",
                 "end_bounded_signature_worker", "bounded_actual_veneer_stock", "bounded_actual_veneer_bytes",
                 "bounded_emit_veneer_stock", "bounded_emit_veneer_bytes")
        signatures, signature_routes = assemble_worker(
            stage, "string-signatures", '!source "native-string-signatures.asm"\n',
            includes=(stage,), fields=names, defines=names)
        bank = symbols["bounded_signature_ram"]
        parse_offset = signature_routes["bounded_actual_veneer_stock"] - bank
        parse_veneer = signatures[parse_offset:parse_offset+signature_routes["bounded_actual_veneer_bytes"]]
        emit_offset = signature_routes["bounded_emit_veneer_stock"] - bank
        emit_veneer = signatures[emit_offset:emit_offset+signature_routes["bounded_emit_veneer_bytes"]]
    parse, routes = assemble_worker(stage, "parse", '''record_value_pass = 1
record_value_canonical = record_parameter_canonical
call_spill_split = 1
!source "private-value-worker.asm"
call_spill_ram = *
!source "call-key-spill.asm"
''', fields=parse_routes)
    emit_code_routes = tuple(name for name in EMIT_ROUTES if name not in SNAPSHOT_FIELDS)
    emit, emit_routes = assemble_worker(stage, "emit", '''record_value_pass = 2
record_value_worker_ram = record_value_emit_ram
!source "private-value-worker.asm"
''', fields=emit_code_routes)
    snapshot_source = '''* = module_ram
!source "record-argument-dispatch.asm"
!source "record-packed-argument-emit.asm"
!source "record-call-arity.asm"
!source "record-frame-guard.asm"
'''
    if record_results:
        snapshot_source += ('!source "emit-record-result.asm"\n'
                            '!source "emit-record-result-offset.asm"\n')
    snapshot, snapshot_routes = assemble_worker(stage, "snapshot", snapshot_source,
                                                fields=snapshot_fields)
    boot = run_path(str(stage / "tools/pack_boot.py"))
    emit_ram = symbols["record_value_emit_ram"]
    emit_stage = symbols["record_value_emit_stage"]
    emit_end = symbols["record_value_emit_end"]
    spill_ram = read_symbols(stage / "record-value-parse.sym")["call_spill_ram"]
    emit_workers = ((symbols["module_ram"], snapshot), (emit_ram, emit))
    if record_results:
        saved_source = HERE.parent / "saved-function-result" / "emit-tool.asm"
        span = emit_routes["emit_record_argument_span_bytes"]
        saved_emit, _ = assemble_worker(stage, "saved-emit",
                                        f'emit_record_argument_span_bytes = ${span:04x}\n'
                                        f'!source "{saved_source}"\n',
                                        includes=(saved_source.parent,))
        spill = parse[spill_ram-symbols["module_ram"]:]
        # The two external blocks give the in-place blocks a head start.
        # Restore the call-key codec after its page has staged the packet.
        emit_workers = ((symbols["saved_result_emit_ram"], saved_emit),
                        (emit_ram, emit), (symbols["module_ram"], snapshot), (spill_ram, spill))
    emit_packet, emit_offset = pack_workers(boot, emit_workers, emit_stage, emit_end,
                                            align_end=record_results)
    emit_low, emit_high = emit_packet[-2:]
    emit_seal = dict(record_value_emit_low=emit_low, record_value_emit_high=emit_high)
    emit_prelude = b""
    prelude_seal = {}
    if record_results:
        fields_ram = symbols["emit_special_variable"]
        field_names = RESULT_FIELD_PARSE_ROUTES
        if "record_whole_result_fields" in symbols:
            field_names += ("check_record_result_owner", "classify_result_write")
        fields, field_routes = assemble_worker(
            stage, "result-fields", f"* = ${fields_ram:04x}\n"
            '!source "parse-record-result-fields.asm"\n',
            fields=field_names, defines=field_names)
        if fields_ram + len(fields) > symbols["acquire_nested_record_tool"]:
            raise ValueError("Record result fields cross the inactive pointer emitter")
        routes.update(field_routes)
        emit_names = ("emit_record_assignment_operand", "read_readyos_assignment_emit",
                      "emit_pascal_record_guard", "emit_record_result_initializer")
        assignment, assignment_routes = assemble_worker(
            stage, "assignment-emit",
            f'emit_record_call_snapshot = ${snapshot_routes["emit_record_call_snapshot"]:04x}\n'
            f'record_value_emit_offset = {emit_offset}\n'
            + "".join(f"{name} = {value}\n" for name, value in emit_seal.items())
            + ordinal_emit_seal
            + '* = try_record_copy_statement\n'
            '!source "emit-record-result-assignment.asm"\n'
            '!source "emit-record-result-guard.asm"\n'
            '!source "emit-record-result-fields.asm"\n'
            '!source "readyos-assignment-emit-read.asm"\n',
            fields=emit_names, defines=emit_names)
        assignment_ram = symbols["try_record_copy_statement"]
        if assignment_ram + len(assignment) > symbols["checked_record_pointer"]:
            raise ValueError("Record assignment emitter crosses its retired Parse loan")
        parse_ram = symbols["packed_parameter_count"]
        parse_extent = symbols["record_assignment_parse_limit"] - parse_ram
        offset = symbols["seed_local_record_tool"] + parse_ram - symbols["local_record_tool_ram"]
        stock = (stage / "record-stock.bin").read_bytes()
        core = stock[offset:offset+parse_extent]
        fields_offset = symbols["seed_local_record_tool"] + fields_ram - symbols["local_record_tool_ram"]
        pointer_emit = stock[fields_offset:fields_offset+len(fields)]
        if len(core) != parse_extent or len(pointer_emit) != len(fields):
            raise ValueError("Record assignment frame-emitter restore is incomplete")
        emit_prelude_workers = ((parse_ram, core), (assignment_ram, assignment), (fields_ram, pointer_emit))
        if bounded_strings:
            emit_prelude_workers += ((symbols["bounded_emit_veneer"], emit_veneer),)
        emit_prelude, _ = pack_workers(boot, emit_prelude_workers,
                                       emit_stage, symbols["record_value_emit_prelude_end"])
        prelude_seal = dict(zip(EMIT_PRELUDE_FIELDS, emit_prelude[-2:]))
        routes.update(assignment_routes)
    loader_source = ("".join(f"{name} = {value}\n" for name, value in (emit_seal | prelude_seal).items())
                     + '!source "readyos-value-emit-loader.asm"\n')
    if record_results:
        loader_source += ('!fill record_result_call_child-*,0\n'
                          '!source "parse-record-call-child.asm"\n')
    emit_loader, loader_routes = assemble_worker(stage, "emit-loader", loader_source,
                                                 fields=loader_fields)
    parse_limit = symbols["array_initial_work"] - symbols["module_ram"]
    emit_extent = max(len(emit), len(emit_loader))
    if (not 0 < len(parse) <= parse_limit or not 0 < len(snapshot) <= emit_end - emit_stage
            or (not record_results and emit_end > spill_ram)
            or emit_ram + emit_extent > symbols["provider_ram"] + 256):
        raise ValueError("Private Record worker escaped its ReadyOS loan")
    parse_workers = ((symbols["module_ram"], parse), (emit_ram, emit_loader))
    if record_results:
        result_source = routes.pop("parse_record_storage_value")
        result_parser, _ = assemble_worker(
            stage, "result-parse", f'parse_record_storage_value = ${result_source:04x}\n'
            '* = record_result_parse_ram\n'
            '!source "parse-record-result.asm"\n')
        result_ram = symbols["record_result_parse_ram"]
        parser_limit = symbols.get("read_routine_value_type", symbols["saved_result_emit_limit"])
        if result_ram + len(result_parser) > parser_limit:
            raise ValueError(f"Record result parser crosses the ReadyOS shell loan ({len(result_parser)} bytes)")
        split = len(result_parser) - symbols["record_result_parse_tail_bytes"]
        if split <= 0:
            raise ValueError("Record result parser needs both stock fragments")
        result_tail = (result_ram + split, result_parser[split:])
        assignment_names = COMMON["RESULT_ASSIGNMENT_ROUTES"][:2]
        assignment, assignment_routes = assemble_worker(
            stage, "assignment-parse", '* = packed_parameter_count\n'
            '!source "parse-record-result-assignment.asm"\n',
            fields=assignment_names, defines=assignment_names)
        if len(assignment) > parse_extent:
            raise ValueError("Record assignment parser crosses its frame-emitter loan")
        parse_workers += ((parse_ram, assignment),)
        routes.update(assignment_routes)
        if "bounded_routine_type_reader" in symbols:
            # The string reader shares the checked Parse loan with the
            # Record result parser. The call-key worker stays in place.
            reader, _ = assemble_worker(stage, "routine-value-type",
                                        f"* = ${parser_limit:04x}\n"
                                        '!source "routine-value-type.asm"\n',
                                        defines=("read_routine_value_type",))
            if parser_limit + len(reader) > symbols["saved_result_emit_limit"]:
                raise ValueError("Routine value type reader crosses the ReadyOS shell loan")
            parse_workers += ((parser_limit, reader),)
    packet, _ = pack_workers(boot, parse_workers,
                              symbols["record_value_packet_ram"], symbols["record_value_packet_end"])
    parse_prelude = b""
    bounded_packet = b""
    parse_prelude_seal = {}
    decoded_workers = []
    if record_results:
        classifier_ram = symbols["asm_header_ram"]
        if "record_whole_result_fields" not in symbols:
            classifier, classifier_route = assemble_worker(
                stage, "result-write",
                f'verified_leaf = ${field_routes["verified_leaf"]:04x}\n'
                '* = asm_header_ram\n!source "record-result-write-classifier.asm"\n',
                fields=("classify_result_write",), defines=("classify_result_write", "verified_leaf"))
        else:
            classifier, classifier_route = assemble_worker(
                stage, "result-write-mark",
                '* = asm_header_ram\n!source "record-result-field-mark.asm"\n',
                fields=("mark_record_field_write",), defines=("mark_record_field_write",))
        if classifier_ram + len(classifier) > symbols["branch_mode"]:
            raise ValueError("Record result flow marker crosses its Pascal-only Parse loan")
        routes.update(classifier_route)
        continuation, _ = assemble_worker(
            stage, "parse-read",
            f"record_value_stock_low = {packet[-2]}\n"
            f"record_value_stock_high = {packet[-1]}\n"
            f"record_value_parse_blocks = {len(parse_workers)}\n"
            '!source "readyos-record-values-read.asm"\n')
        start = symbols["read_readyos_record_values"]
        if start + len(continuation) > symbols["record_result_call_child"]:
            raise ValueError("Record Parse reader crosses its temporary provider loan")
        prelude_workers = ((start, continuation), (fields_ram, fields),
                           (classifier_ram, classifier), result_tail)
        if "readyos_string_header_stock" in symbols:
            header, _ = assemble_worker(stage, "string-header",
                                        '!source "native-string-header.asm"\n',
                                        includes=(stage,))
            prelude_workers += ((symbols["string_compare_ram"], header),)
        if bounded_strings:
            packet_end = symbols["record_value_parse_prelude_end"]
            bank = symbols["bounded_signature_ram"]
            rows = symbols["bounded_signature_rows"]
            extension = symbols["bounded_compiler_split_ram"]
            tail = symbols["bounded_compiler_tail_ram"]
            signature_bytes = bytes(bank-rows) + signatures[:extension-bank]
            stage_ram = symbols["bounded_compiler_stage"]
            parts = []
            extra_end = b"\0\0\0\0" if "record_frame_compiler_ram" in symbols else b""
            for address, data in ((extension, signatures[extension-bank:tail-bank]),
                                  (tail, signatures[tail-bank:])):
                stream = address.to_bytes(2, "little") + boot["pack_block"](data)
                if boot["unpack_stream_block"](stream, 2) != (data, len(stream)):
                    raise ValueError("Bounded compiler extension changes during packing")
                stream += extra_end
                extent = (len(stream) + 257) & ~255
                if stage_ram + extent > symbols["record_value_packet_end"]:
                    raise ValueError("Bounded compiler extension exceeds the reused Parse staging pages")
                parts.append(boot["checked_header"](stream, extent, 0))
            first, second = parts
            bounded_packet = first + second
            decoded_packets = [first, second]
            array_packet_fields = ""
            if "native_fixed_array_compiler" in symbols:
                compiler = run_path(str(HERE.parent / "fixed-array-values" / "compiler_stock.py"))
                helpers = read_symbols(stage / "record-value-string-signatures.sym")
                bindings = helpers | routes if "record_arena_compiler_ram" in helpers else helpers
                arrays = compiler["build_compiler_stock"](stage, bindings, boot)
                main_pages = symbols.get("fixed_array_compiler_main_pages", symbols["fixed_array_compiler_pages"])
                main_array_stock = arrays[:main_pages * 256]
                fixed_end = symbols["fixed_array_compiler_pages"] * 256
                aggregate_stock = arrays[len(main_array_stock):fixed_end]
                arena_stock = arrays[fixed_end:]
                copy_bytes = symbols.get("record_field_copy_stock_pages", 0) * 256
                copy_stock = arena_stock[len(arena_stock)-copy_bytes:]
                arena_stock = arena_stock[:len(arena_stock)-copy_bytes]
                if stage_ram + max(map(len, (main_array_stock, aggregate_stock, arena_stock, copy_stock))) > symbols["record_value_packet_end"]:
                    raise ValueError("Fixed-array Pascal stock crosses the Record staging loan")
                if "ordinal_loop_ram" in symbols:
                    ordinal = run_path(str(HERE.parent / "ordinal-types/counted_step_stock.py"))
                    copy_stock = ordinal["readyos_ordinal_gateway"](stage, symbols, copy_stock, boot)
                    arrays = arrays[:-len(copy_stock)] + copy_stock
                bounded_packet += arrays
                decoded_packets.extend((main_array_stock, aggregate_stock, arena_stock, copy_stock))
                array_packet_fields = (
                    f"fixed_array_compiler_packet_end = ${stage_ram + len(main_array_stock):04x}\n"
                    f"fixed_array_compiler_seal_low = {main_array_stock[-2]}\n"
                    f"fixed_array_compiler_seal_high = {main_array_stock[-1]}\n"
                )
                if aggregate_stock:
                    array_packet_fields += (
                        f"aggregate_layout_packet_end = ${stage_ram + len(aggregate_stock):04x}\n"
                        f"aggregate_layout_seal_low = {aggregate_stock[-2]}\n"
                        f"aggregate_layout_seal_high = {aggregate_stock[-1]}\n"
                    )
                if arena_stock:
                    array_packet_fields += (
                        f"record_arena_packet_end = ${stage_ram + len(arena_stock):04x}\n"
                        f"record_arena_seal_low = {arena_stock[-2]}\n"
                        f"record_arena_seal_high = {arena_stock[-1]}\n"
                    )
                if copy_stock:
                    array_packet_fields += (
                        f"record_field_copy_packet_end = ${stage_ram + len(copy_stock):04x}\n"
                        f"record_field_copy_seal_low = {copy_stock[-2]}\n"
                        f"record_field_copy_seal_high = {copy_stock[-1]}\n"
                    )
                if "ordinal_loop_ram" in symbols:
                    ordinal_packet, ordinal_fields = ordinal["readyos_ordinal_packet"](stage, symbols)
                    bounded_packet += ordinal_packet
                    decoded_packets.append(ordinal_packet)
                    array_packet_fields += ordinal_fields
                if "native_ordinal_parse_stock" in symbols:
                    ordinal_parse = run_path(str(HERE.parent / "ordinal-types/ordinal_parse_stock.py"))
                    parse_packet, parse_fields = ordinal_parse["readyos_packet"](stage, symbols)
                    bounded_packet += parse_packet
                    if "ordinal_readyos_callable_parse" in symbols:
                        # Each callable group has its own three-page seal.
                        decoded_packets.extend(parse_packet[offset:offset+768]
                                               for offset in range(0, len(parse_packet), 768))
                    else:
                        decoded_packets.append(parse_packet)
                    array_packet_fields += parse_fields
                if ordinal_emit is not None:
                    ordinal_emit_packet, ordinal_emit_fields = ordinal_emit["readyos_packet"](
                        stage, symbols, environ.get("ACME", "acme"))
                    bounded_packet += ordinal_emit_packet
                    array_packet_fields += ordinal_emit_fields
            extension_reader, _ = assemble_worker(
                stage, "bounded-stock-read",
                f"bounded_compiler_packet_end = ${stage_ram + len(first):04x}\n"
                f"bounded_compiler_seal_low = {first[-2]}\n"
                f"bounded_compiler_seal_high = {first[-1]}\n"
                f"bounded_compiler_tail_end = ${stage_ram + len(second):04x}\n"
                f"bounded_compiler_tail_seal_low = {second[-2]}\n"
                f"bounded_compiler_tail_seal_high = {second[-1]}\n"
                + array_packet_fields + '!source "native-bounded-stock-read.asm"\n', includes=(stage,))
            banked_stream = rows.to_bytes(2, "little") + boot["pack_block"](signature_bytes)
            if boot["unpack_stream_block"](banked_stream, 2) != (signature_bytes, len(banked_stream)):
                raise ValueError("Bounded signature worker changes during packing")
            banked_stream += extra_end
            banked_stage = packet_end - 2 - len(banked_stream)
            if banked_stage < symbols["record_value_packet_ram"]:
                raise ValueError("Bounded signature worker exceeds the checked Parse prelude")
            install, _ = assemble_worker(
                stage, "string-signature-install",
                f"bounded_signature_packed_stage = ${banked_stage:04x}\n"
                '!source "native-string-signature-mount.asm"\n',
                includes=(stage,), defines=("bounded_signature_packed_stage",))
            scratch = symbols["mount_bounded_signatures"]
            if scratch != symbols["acquire_nested_record_tool"] or scratch + len(install) > symbols["restore_nested_record_tool"]:
                raise ValueError("Bounded signature staging crosses the nested Record checkout")
            prelude_workers += ((scratch, install), (symbols["read_bounded_compiler_extension"], extension_reader),
                                (symbols["bounded_actual_veneer"], parse_veneer))
            parse_prelude, _ = pack_workers(boot, prelude_workers,
                                            symbols["record_value_packet_ram"], packet_end - len(banked_stream))
            parse_prelude = boot["checked_header"](parse_prelude[:-2] + banked_stream,
                                                  packet_end - symbols["record_value_packet_ram"], 0)
            if decoded_stock:
                decoded_workers.extend(prelude_workers)
                decoded_workers.append((rows, signature_bytes))
                for helper_packet in filter(None, decoded_packets):
                    decoded_workers.extend(unpack_workers(boot, helper_packet))
                if ordinal_emit is not None:
                    decoded_workers.append((symbols["ordinal_emit_suffix_ram"],
                                            ordinal_emit_packet[:symbols["ordinal_emit_suffix_bytes"]]))
            routes.update(signature_routes, bounded_signature_packed_stage=banked_stage)
        else:
            parse_prelude, _ = pack_workers(
                boot, prelude_workers,
                symbols["record_value_packet_ram"], symbols["record_value_parse_prelude_end"])
        parse_prelude_seal = dict(zip(PARSE_PRELUDE_FIELDS, parse_prelude[-2:]))
    parse_stock = parse_prelude + bounded_packet + packet
    if decoded_stock:
        decoded_workers.extend(parse_workers)
        if "readyos_scalar_reference" in symbols:
            scalar_reference, _ = assemble_worker(stage, "scalar-reference",
                                                  '!source "readyos-scalar-reference.asm"\n')
            decoded_workers.append((symbols["readyos_scalar_reference"], scalar_reference))
        parse_stock = pack_decoded_stock(stage, boot, symbols, decoded_workers)
        parse_prelude_seal = dict(zip(PARSE_PRELUDE_FIELDS, parse_stock[510:512]))
    elif "readyos_scalar_reference" in symbols:
        raise ValueError("ReadyOS scalar reference recovery requires decoded Record stock")
    if emit_packet[-2:] != bytes((emit_low, emit_high)):
        raise ValueError("Record Emit companion does not match its reader seal")
    (stage / "record-value-stock.bin").write_bytes(parse_stock)
    (stage / "record-value-emit-stock.bin").write_bytes(emit_prelude + ordinal_emit_stock + emit_packet)
    routes.update(emit_routes | snapshot_routes | loader_routes, record_value_emit_bytes=emit_extent,
                  record_value_stock_low=packet[-2], record_value_stock_high=packet[-1],
                  **emit_seal, **prelude_seal, **parse_prelude_seal)
    driver_fields = STOCK_FIELDS + (PARSE_PRELUDE_FIELDS if record_results else ())
    entry_source = "".join(f"{name} = ${routes[name]:02x}\n" for name in driver_fields)
    if decoded_stock:
        entry_source += "decoded_record_stock = 1\n"
    loader, entries = assemble_worker(stage, "driver", entry_source + '!source "readyos-value-loader.asm"\n',
                                      fields=("record_value_loader_middle",))
    split = entries["record_value_loader_middle"] - symbols["record_value_loader_ram"]
    (stage / "record-value-loader.bin").write_bytes(loader[:split])
    (stage / "record-value-loader-tail.bin").write_bytes(loader[split:])
    return routes, parse_stock + ordinal_emit_stock + emit_packet + loader


def unpack_workers(boot, packet):
    """Read the destination-tagged blocks of a checked companion."""
    if len(packet) % 256 or boot["rolling_sum"](packet) != (0, 0):
        raise ValueError("Invalid checked Record compiler packet")
    stream = packet[:-2]
    cursor = 0
    while cursor + 2 <= len(stream):
        target = int.from_bytes(stream[cursor:cursor+2], "little")
        if target < 256:
            break
        image, cursor = boot["unpack_stream_block"](stream, cursor + 2)
        yield target, image
    if any(stream[cursor:]):
        raise ValueError("Unexpected trailing bytes in Record compiler packet")


def pack_decoded_stock(stage, boot, symbols, workers):
    """Encode the final Parse loan and link its installer to exact CPU spans."""
    header_extent = 512
    staging = symbols["record_value_packet_ram"]
    stage_end = symbols["record_value_packet_end"]
    if staging + header_extent >= stage_end:
        raise ValueError("No staging space remains after the decoded Record installer")
    # Later members replace bytes from earlier ones. A post-entry snapshot
    # preserves this ordering without carrying dead read/decode continuations.
    installed = {}
    for target, image in workers:
        scalar_reference_loan = (target == symbols.get("readyos_scalar_reference")
                                 and 0x02a7 <= target < target + len(image) <= 0x02f7)
        if (not (scalar_reference_loan or 0x1000 <= target < target + len(image) <= 0x10000)
                or target < stage_end and staging < target + len(image)):
            raise ValueError("Decoded Record stock crosses its own staging loan")
        installed.update(enumerate(image, target))

    payload = bytearray()
    descriptors = bytearray()
    reu = symbols["stock_rpvalh_page"] * 256 + header_extent
    addresses = sorted(installed)
    if not addresses:
        raise ValueError("No decoded Record compiler workers")
    first = end = addresses[0]
    # The sentinel closes the last span even if it includes $FFFF.
    for address in (*addresses, 0x10001):
        at_shadow_edge = address in (0xd000, 0xe000)
        if first != end and (address != end or at_shadow_edge):
            size = end - first
            descriptors.extend(pack("<HHH", first, reu + len(payload), size))
            payload.extend(installed[cursor] for cursor in range(first, end))
            first = address
        end = address + 1

    capacity = symbols["stock_rpvalh_pages"] * 256 - header_extent
    if len(payload) > capacity or len(descriptors) > 252:
        raise ValueError(f"Decoded Record stock uses {len(payload)} payload bytes and "
                         f"{len(descriptors)} descriptor bytes")
    payload = bytes(payload).ljust(capacity, b"\0")
    total, rolling = boot["rolling_sum"](payload)
    fields = (f"record_decoded_sum = {total}\n"
              f"record_decoded_rolling = {rolling}\n")
    table = "\n".join("    !byte " + ",".join(str(byte) for byte in descriptors[index:index+6])
                      for index in range(0, len(descriptors), 6))
    installer, _ = assemble_worker(
        stage, "decoded-record-stock", fields + '!source "readyos-decoded-record-stock.asm"\n'
        + table + "\ndescriptor_bytes = *-descriptors\n")
    return boot["checked_header"](installer, header_extent, 0) + payload


def pack_workers(boot, workers, packet_ram, packet_end, *, align_end=False):
    blocks = tuple(target.to_bytes(2, "little") + boot["pack_block"](image)
                   for target, image in workers)
    capacity = packet_end - packet_ram
    prefix = capacity - 2 - sum(map(len, blocks)) if align_end else 0
    if not 0 <= prefix <= 255:
        raise ValueError("Private Record Emit offset exceeds the staged page")
    payload = bytes(prefix) + b"".join(blocks)
    offset = prefix
    for (target, image), block in zip(workers, blocks):
        overlap = target < packet_end and packet_ram < target + len(image)
        if overlap and not align_end:
            raise ValueError("Private Record destination overlaps the packed input")
        layout = {"input_address": packet_ram, "output_address": target} if overlap else {}
        if boot["unpack_stream_block"](payload, offset + 2, **layout) != (image, offset + len(block)):
            raise ValueError("Private Record worker does not round trip")
        offset += len(block)
    return boot["checked_header"](payload, capacity, 0), prefix
