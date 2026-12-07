"""Pack the public nominal Link coordinator against the signed native map."""

from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import run

from ordinal_signed_link_stock import HERE, bindings, symbols
from pack_boot import checked_header


COORDINATOR_RAM = 0xE000
COORDINATOR_LIMIT = 0xEA00
COORDINATOR_BACKUP = 0x4000
COORDINATOR_LOAN_PAGES = 12
REGISTRY_REU = 0x2A00
CAPSULE_PAGES = 10
COORDINATOR_ENTRIES = {
    name: COORDINATOR_RAM + index * 3
    for index, name in enumerate((
        "ordinal_validate_typed_entry", "ordinal_compare_export_entry",
        "ordinal_compare_import_entry", "ordinal_store_cached_entry",
        "ordinal_schema_prefix_entry", "ordinal_typed_layout_entry", "ordinal_typed_code_end_entry",
        "ordinal_publish_entry", "ordinal_library_entry",
    ))
}
EMIT_ENTRIES = {
    "ordinal_prepare_entry": COORDINATOR_RAM + 0x1B,
    "ordinal_append_entry": COORDINATOR_RAM + 0x1E,
}
QUALIFY_ENTRIES = {"ordinal_qualify_entry": COORDINATOR_RAM + 0x21}
COMPILER_ENTRIES = {"ordinal_compiler_entry": COORDINATOR_RAM + 0x24}
READYOS_MODAL_START = 0x1386
READYOS_MODAL_LIMIT = 0x13FE
READYOS_MODAL_RAM = 0x4900
READYOS_MODAL_BACKUP_PAGE = 0x38
READYOS_MODAL_ENTRIES = {
    "ordinal_compiler_scoped": READYOS_MODAL_START,
    "ordinal_finalize_scoped": READYOS_MODAL_START + 5,
    "ordinal_append_scoped": READYOS_MODAL_START + 21,
}


def configure_public_ordinal_link(stage, *, emitter=False, qualify=False, compiler=False,
                                  named=False, scope_via_shell=False, readyos_modal=False,
                                  private_vars=False):
    """Stage the equal-width hooks and copy the scope for platform placement."""
    source = stage / "src"
    hosted_report = '!source "src/shellstatusmessages.asm"' in (source / "standalone.asm").read_text()
    if scope_via_shell and hosted_report and (emitter or qualify or compiler) and not readyos_modal:
        raise ValueError("The ReadyOS shell report scope is idle only after Parse and Emit return")
    if readyos_modal and not (scope_via_shell and hosted_report):
        raise ValueError("The ReadyOS modal scope needs the staged ReadyOS report loan")
    if private_vars and not named:
        raise ValueError("Private ordinal VAR needs the named ordinal compiler")
    if named and not compiler:
        raise ValueError("Named ordinal qualification needs the public compiler scope")

    def edit(name, old, new):
        path = source / name
        body = path.read_text()
        if body.count(old) != 1:
            raise ValueError(f"Expected one ordinal Link hook in {path}: {old!r}")
        path.write_text(body.replace(old, new))

    edit("resident.asm", "    jsr publish\n", "    jsr ordinal_publish_scoped\n")
    edit("librarydisk.asm", "    jsr validate_library_node\n", "    jsr ordinal_library_scoped\n")
    edit("typedlink.asm", """validate_typed_at:
    ldx #<validate_typed_object
    ldy #>validate_typed_object
    bne .load
""", """validate_typed_at:
    jmp ordinal_validate_typed_entry
    !fill 3,0
""")
    edit("typedlink.asm", ".load:\n", ".load:\nload_typed_candidate_loan = *\n")
    for native, replacement in (
        ("    jsr schema_code_boundary\n", "    jsr ordinal_schema_prefix_entry\n"),
        ("    jsr typed_signature_layout\n", "    jsr ordinal_typed_layout_entry\n"),
        ("    jmp validate_code_end\n", "    jmp ordinal_typed_code_end_entry\n"),
    ):
        edit("typedabi.asm", native, replacement)

    for host in ("linker.asm", "linklookup.asm"):
        path = source / host
        if not path.exists() or "    jsr store_cached_object\n" not in path.read_text():
            continue
        edit(host, "    jsr store_cached_object\n", "    jsr ordinal_store_cached_entry\n")
        edit(host, "    jsr compare_bound_signature\n", "    jsr ordinal_compare_export_entry\n")
        edit(host, "    jsr find_export\n", "    jsr ordinal_compare_import_entry\n")
        edit(host, "    jsr compare_import_key\n    bcs .signature\n",
             "    jsr compare_import_key\nfind_export_compare_done:\n    bcs .signature\n")
        edit(host, "    beq .identify               ; the disk walk validated this exact object\n",
             "    beq .validate               ; refresh the parent appendix after the child walk\n")

    schema = source / "schemaimage.asm"
    body = schema.read_text()
    first = body.index(".locate:\n")
    last = body.index(".record:\n", first)
    schema.write_text(body[:first] + """.locate:
    lda schema_extent+1
    bpl .ordinary_record
    pha
    and #1
    sta schema_extent+1
    jsr install_ordinal_link_guard
    pla
    and #$40
    bne .record
    ldx #0
    stx signature_layout_root_count
    stx signature_layout_next_anonymous
    jmp validate_signature_groups
.ordinary_record:
    lda magic+2
    cmp #object_ordinal_types
    bcc .record
    sec
    rts
""" + body[last:])
    guard = source / "ordinal-guard-footer.asm"
    body = guard.read_text()
    guard.write_text(body[body.index("ordinal_guard_link_ram = "):])
    # Source Record qualification reads the older Record prefix from
    # the same checked cache as the nominal Link worker.
    peel = "ordinal-public-record-peel.asm"
    copyfile(HERE / peel, source / peel)
    edit("qualifiedimage.asm", """    tax
    tya
    sec
    sbc #2
""", """    tax
    tya
    ldy magic+2
    cpy #object_ordinal_types
    bcc .record_footer
    jsr peel_qualified_ordinal_record
    bcc .missing
.record_footer:
    sec
    sbc #2
""")
    edit("qualifiedimage.asm", """    sbc qualified_directory_size+1
    bcc .missing
    clc
""", """    sbc qualified_directory_size+1
    bcs +
    jmp .missing
+   clc
""")
    if readyos_modal:
        edit("qualifiedimage.asm",
             '!if * > record_schema_work { !error "qualified record code overlaps scratch" }\n',
             f'!source "src/{peel}"\n'
             '!if * > record_schema_work { !error "qualified record code overlaps scratch" }\n')
        # The old candidate page aliases the checked indexed gateway in
        # stock-only ReadyOS. Give the Pascal candidate and the owner
        # backup their own page. Native Assembly still selects its
        # independent macro page in the host bank at the same fixup.
        edit("main.asm", "qualified_candidate_reu = asm_initializer_reu\n",
             "qualified_candidate_reu = $3900\n")
        prepare = """    lda #>qualified_candidate_reu
    ldy #1
    jsr prepare_snapshot_pages
"""
        ordinal_prepare = prepare.replace("prepare_snapshot_pages", "prepare_ordinal_qualified_pages")
        edit("qualifiedimage.asm", prepare, ordinal_prepare)
    else:
        # Seed the warm helper above the owner/schema rows, outside the
        # materializer loader's reusable $7d00 staging page.
        target = "schema_qualifier_ram+schema_qualifier_pages*$100-$40"
        with (source / "qualifiedimage.asm").open("a") as module:
            module.write(f"""
peel_qualified_ordinal_record = {target}
!if signature_layout_roots_hi+signature_layout_max_roots > peel_qualified_ordinal_record {{
    !error "Ordinal Record decoder overlaps the warm signature rows"
}}
""")
        edit("qualifiedcold.asm", """    lda $01
    pha
    and #$f8
    sta $01
    jsr unpack_staged_block
    pla
    sta $01
""", """    jsr unpack_staged_block
    ldx #ordinal_record_peel_seed_end-ordinal_record_peel_seed-1
-   lda ordinal_record_peel_seed,x
    sta peel_qualified_ordinal_record,x
    dex
    bpl -
""")
        with (source / "qualifiedcold.asm").open("a") as module:
            module.write(f"""
record_schema_source = qualified_schema_zp
qualified_object = object
ordinal_record_peel_seed:
!pseudopc {target} {{
    !source "src/{peel}"
}}
ordinal_record_peel_seed_end:
!if * > $7e00 {{
    !error "Ordinal Record qualifier crosses the cold decoder's page"
}}
""")
    entries = COORDINATOR_ENTRIES | {
        "ordinal_coordinator_ram": COORDINATOR_RAM,
        "ordinal_coordinator_limit": COORDINATOR_LIMIT,
        "ordinal_coordinator_loan_pages": COORDINATOR_LOAN_PAGES,
        "ordinal_coordinator_backup": COORDINATOR_BACKUP,
    }
    if emitter:
        from ordinal_public_emit_stock import configure_ordinal_public_emit

        configure_ordinal_public_emit(source)
        entries |= EMIT_ENTRIES | {"ordinal_public_emit_control_enabled": 1}
    if qualify:
        entries |= QUALIFY_ENTRIES | {"ordinal_public_qualify_control_enabled": 1}
    if compiler:
        from ordinal_public_call_stage import configure_public_ordinal_arguments

        configure_public_ordinal_arguments(source, reclaim_reference_body=readyos_modal,
                                           qualified_names=named, private_vars=private_vars)
        entries |= COMPILER_ENTRIES | {"ordinal_public_compiler_control_enabled": 1}
    if named:
        entries["ordinal_public_named_types"] = 1
        tail = """qualified_tail:
    ldx #7
-   lda ident,x
    sta import_name,x
    dex
    bpl -
    +punctuation '.'
"""
        edit("parser.asm", tail, """qualified_tail:
    +punctuation '.'
qualified_tail_after_dot:
    ldx #7
-   lda ident,x
    sta import_name,x
    dex
    bpl -
""")
    if readyos_modal:
        entries["ordinal_readyos_modal_scope"] = 1
        # The Build loan occupies the upper part of the shell Link scope.
        # Finalize the candidate first and publish after returning the loan.
        edit("resident.asm", """compile_current:
    lda #phase_parse
    jsr compile_candidate
    bcs .failed
    ldx #publish_source
    bne link_with_saved_zp
.failed:
    rts
""", """compile_current:
    lda #phase_parse
    jmp compile_candidate
finish_ordinal_gateway_compile:
    jsr unpack_staged_block
    jmp ordinal_publish_after_gateway
    !byte 0
""")
        edit("readyos_library.asm", """finish_gateway_build:
    jsr unpack_staged_block
""", """finish_gateway_build:
    jmp finish_ordinal_gateway_compile
""")
        # The checkout is immutable. Modal calls patch a local dispatch
        # operand, and the original ready-to-run stream remains in REU.
        edit("bankless_gateway_loan.asm", """    ldx #$90
    jsr .transfer
    ; Restoring the packed shell uses part of the compiler's phase window.
""", """    !fill 5,$ea
    ; Restoring the packed shell uses part of the compiler's phase window.
""")
        edit("providers.asm", """prepare_indexed_gateway:
    lda indexed_gateway_page
    jsr source_reu_setup
    lda indexed_gateway_bank
""", """prepare_indexed_gateway:
!ifdef stock_rpordg_page {
    lda #stock_rpordg_page
    nop
    jsr source_reu_setup
    lda ordinal_stock_bank
} else {
    lda indexed_gateway_page
    jsr source_reu_setup
    lda indexed_gateway_bank
}
""")
        restore_gateway = """.gateway:
    jsr prepare_indexed_gateway
    lda #<indexed_bankless_gateway_stage
    sta dma_c64
    lda #>indexed_bankless_gateway_stage
    sta dma_c64+1
    lda #$90
    jsr dma
"""
        edit("resumeasmstock.asm", restore_gateway, """.gateway:
!ifdef stock_rpordg_page {
    ; The checked ordinal archive owns the gateway across launcher resume.
    !fill 18,$ea
} else {
""" + restore_gateway.split("\n", 1)[1] + "}\n")
        if emitter:
            entries["ordinal_finalize_scoped"] = READYOS_MODAL_ENTRIES["ordinal_finalize_scoped"]
            entries["ordinal_append_scoped"] = READYOS_MODAL_ENTRIES["ordinal_append_scoped"]
        if compiler:
            entries["ordinal_compiler_scoped"] = READYOS_MODAL_ENTRIES["ordinal_compiler_scoped"]
    layout = source / "main.asm"
    layout.write_text(bindings(entries) + "\n" + layout.read_text())
    scope = "ordinal-public-link-scope.asm"
    copyfile(HERE / scope, source / scope)
    if scope_via_shell:
        configure_public_display_scope(stage)
    nominal_arrays = environ.get("SIGNED_RUNTIME_ORDINAL_ENUM_ARRAYS") == "1"
    if nominal_arrays or environ.get("SIGNED_RUNTIME_ORDINAL_ARRAYS") == "1":
        from ordinal_array_stage import configure_array_domains

        configure_array_domains(stage, nominal=nominal_arrays)


def configure_public_display_scope(stage):
    """Reuse shell-only report space without moving the ReadyOS scanner loan."""
    source = stage / "src"
    shell = source / "standalone.asm"
    loader = "ordinal-public-display-load.asm"
    copyfile(HERE / loader, source / loader)
    body = shell.read_text()
    first = body.index("show_status:\n")
    split = body.index("; The registry stores names", first)
    second = body.index("say_module_name:\n", split)
    hosted_end = body.find("!source \"src/shellstatusmessages.asm\"", second)
    if hosted_end >= 0:
        end = body.index("!if hosted & public_pointer_use {\n", second)
        messages = source / "shellstatusmessages.asm"
        preserved = f'''!source "src/{loader}"
ordinal_display_old_span = 65
!fill ordinal_display_old_span-(*-ordinal_display_loader_start),0
{body[split:second]}'''
    else:
        end = body.index("!zone shell_output\n", second)
        messages = source / "shellmessages.asm"
        preserved = f'!source "src/{loader}"\n'
    display = body[first:split] + body[second:end]
    shell.write_text(body[:first] + preserved + 'ordinal_display_scope_start:\n'
                     '!source "src/ordinal-public-link-scope.asm"\n' + body[end:])
    text = messages.read_text()
    start = text.index("\nselected: ") + 1
    stop = text.index("\nparked: ", start) + 1
    report = text[:start] + text[stop:]
    if hosted_end >= 0:
        # The indexed gateway and range worker use the original
        # absolute result-message and shell end addresses.
        report = report.replace("\nresult: ", "\n!fill $10a-(*-ordinal_display_scope_start),0\nresult: ", 1)
    messages.write_text(report)
    output = stage / "ordinal-public-display.asm"
    output.write_text("""    jmp show_status
    jmp say_selected
    jmp show_library
""" + display + text[start:stop])


def assemble_public_display(products, layout, source, acme):
    bindings_needed = (
        "say", "source_filename", "source_changed", "current_slot", "msg_index",
        "module_names", "module_slots", "module_pages", "max_modules", "listed_slot",
        "slot_bits", "msg_unit", "msg_source", "msg_ed", "msg_dll", "msg_library",
    )
    values = {name: layout[name] for name in bindings_needed}
    if not layout["hosted"]:
        values["name_end"] = layout["name_end"]
    address = layout["link_validator_ram"]
    if address != layout["run_dll_end"] or address & 255:
        raise ValueError("Shell reporting loan overlaps live DLL placement")
    reports = source.read_text()
    if layout.get("record_selector_report_checkout"):
        selector_inputs = ("hosted", "stock_rprsel_page", "ordinal_stock_bank", "source_reu_setup", "dma",
                           "dma_c64", "dma_reu", "dma_len", "last_error", "parse_record_selector_dispatch",
                           "record_selector_parse_bytes", "emit_record_selector_dispatch", "record_selector_emit_bytes",
                           "record_selector_report_checkout", "record_selector_report_worker",
                           "record_selector_low_cleanup", "record_selector_native_start")
        values.update({name: layout[name] for name in selector_inputs})
        if "record_selector_emit_park" in layout:
            values["record_selector_emit_park"] = layout["record_selector_emit_park"]
        vectors = "    jmp show_status\n    jmp say_selected\n    jmp show_library\n"
        if not reports.startswith(vectors):
            raise ValueError("Record selector checkout expects the signed shell report vectors")
        reports = vectors + "    jmp record_selector_report_prepare\n    jmp record_selector_report_restore\n" + reports[len(vectors):]
        checkout = HERE.parent / "record-value-frames" / "record-selector-checkout.asm"
        reports += f"""
!fill record_selector_report_worker-*,0
!source "{checkout}"
!if record_selector_verify_payload <> ${layout["record_selector_verify_payload"]:04x} {{
    !error "Record selector payload check moved"
}}
"""
    assembly = products / "ordinal-public-display-packet.asm"
    raw = assembly.with_suffix(".bin")
    assembly.write_text(bindings(values) + f"* = ${address:04x}\n" + reports)
    run([acme, "--strict-segments", "-f", "plain", "-o", raw, assembly], cwd=products, check=True)
    packet = checked_header(raw.read_bytes(), 512, 0)
    (products / "probe.ordinal-report").write_bytes(packet)
    return packet


def readyos_modal_gateway_padding(folder, layout, wire, acme):
    """Replace the inactive packed Emit suffix in the decoded-phase build."""
    names = ("ordinal_stock_bank", "stock_rposcp_page", "finalize_candidate",
             "abort_emit", "err_reu", "source_reu_setup", "dma", "dma_reu",
             "dma_c64", "dma_len", "checksum_through_page")
    definitions = {name: layout[name] for name in names}
    definitions.update(ordinal_modal_backup_page=READYOS_MODAL_BACKUP_PAGE,
                       ordinal_modal_ram=READYOS_MODAL_RAM)
    source = folder / "ordinal-public-modal-gateway.asm"
    payload = source.with_suffix(".bin")
    table = source.with_suffix(".sym")
    source.write_text(bindings(definitions) + f"""* = ${READYOS_MODAL_START:04x}
!source "{HERE / 'ordinal-public-modal-gateway.asm'}"
!if * > ${READYOS_MODAL_LIMIT:04x} {{ !error "Modal loader crosses its checked gateway page" }}
""")
    run([acme, "--strict-segments", "-f", "plain", "-l", table, "-o", payload, source],
        cwd=folder, check=True)
    entries = symbols(table)
    for command, address in READYOS_MODAL_ENTRIES.items():
        name = "modal_" + command.split("_")[1]
        if entries[name] != address:
            raise ValueError(f"ReadyOS modal {name} moved")
    extent = READYOS_MODAL_START - layout["indexed_gateway_loan_ram"]
    if len(wire) > extent:
        raise ValueError("ReadyOS indexed gateway overlaps the modal ordinal loader")
    return wire.ljust(extent, b"\0") + payload.read_bytes()


def assemble_readyos_modal_scope(products, layout, acme):
    names = ("hosted", "ordinal_stock_bank", "stock_rpocor_page", "err_reu",
             "dma", "source_reu_setup", "checksum_through_page", "dma_len",
             "dma_c64", "dma_reu", "fail", "finalize_candidate", "abort_emit")
    definitions = {name: layout[name] for name in names}
    definitions.update(COORDINATOR_ENTRIES | EMIT_ENTRIES | COMPILER_ENTRIES | QUALIFY_ENTRIES)
    definitions.update(ordinal_coordinator_ram=COORDINATOR_RAM,
                       ordinal_coordinator_limit=COORDINATOR_LIMIT,
                       ordinal_coordinator_loan_pages=COORDINATOR_LOAN_PAGES,
                       ordinal_coordinator_backup=COORDINATOR_BACKUP)
    for name in ("ordinal_public_emit_control_enabled", "ordinal_public_compiler_control_enabled",
                 "ordinal_public_parse_extension_enabled", "stock_rpopar_page", "stock_rpoarr_page",
                 "stock_rpostp_page", "stock_rpovar_page"):
        if name in layout:
            definitions[name] = layout[name]
    source = products / "ordinal-public-modal-scope.asm"
    payload = source.with_suffix(".bin")
    source.write_text(bindings(definitions) + f"""* = ${READYOS_MODAL_RAM:04x}
!ifdef ordinal_public_compiler_control_enabled {{
    jmp ordinal_compiler_scoped
}} else {{
    !fill 3,0
}}
!ifdef ordinal_public_emit_control_enabled {{
    jmp ordinal_prepare_scoped
    jmp ordinal_append_scoped
}} else {{
    !fill 6,0
}}
!source "{HERE / 'ordinal-public-link-scope.asm'}"
""")
    run([acme, "--strict-segments", "-f", "plain", "-o", payload, source],
        cwd=products, check=True)
    packet = checked_header(payload.read_bytes(), 256, 0)
    (products / "probe.ordinal-scope").write_bytes(packet)
    return packet


def build_ordinal_coordinator(host_symbols, products, acme="acme", *, display_source=None):
    layout = symbols(host_symbols)
    worker = symbols(products / "ordinal-link/ordinal-link-worker.sym")
    packet = (products / "probe.ordinal-link").read_bytes()
    native_names = (
        "hosted", "ordinal_stock_bank", "stock_rpolnk_page", "ptr", "aux",
        "magic", "meta", "m_exports", "m_imports", "object_code_page",
        "object_typed_signature", "object_ordinal_types", "schema_code_boundary",
        "schema_tool_ram", "invoke_schema_tool", "validate_code_end", "typed_signature_layout",
        "validate_typed_object", "load_typed_candidate_loan", "array_payload_start",
        "phase_transfer_validator_backup", "transfer_phase_data", "dma_c64", "dma_reu",
        "dma_len", "dma", "checksum_through_page", "unpack_staged_block",
        "compare_bound_signature", "lookup_export_name", "find_export_compare_done",
        "compact_symbol_start", "store_cached_object",
        "pending_slot", "max_modules", "slot_bits", "module_slots", "cache_descriptor",
        "module_extensions", "extension_descriptor", "module_compact_size", "overflow_extension",
        "cache_extension_halves", "implicit_extension", "compact_limit",
        "publish", "validate_library_node",
    )
    definitions = {name: layout[name] for name in native_names}
    if layout["hosted"]:
        definitions["parser_helpers_bank"] = layout["parser_helpers_bank"]
    definitions.update({name: worker[name] for name in (
        "ordinal_wire_work", "ordinal_wire_work_end", "ordinal_wire_flags", "ordinal_wire_admitted",
        "ordinal_link_open_entry", "ordinal_link_admit_entry", "ordinal_link_find_entry",
        "ordinal_link_compare_entry",
    )})
    definitions.update(ordinal_source=layout["ptr"], ordinal_target=layout["aux"],
                       ordinal_stock_stage=layout["link_validator_ram"],
                       ordinal_stock_limit=layout["link_validator_end"],
                       ordinal_stock_target=layout["ordinal_loop_limit"],
                       public_link_stock_reu=layout["stock_rpolnk_page"] << 8,
                       public_link_stock_pages=len(packet) // 256,
                       public_link_stock_seal=int.from_bytes(packet[-2:], "little"),
                       ordinal_public_registry_reu=REGISTRY_REU,
                       public_compare_buffer=COORDINATOR_LIMIT,
                       banked_ordinal_wire_offset=worker["ordinal_wire_offset"],
                       banked_ordinal_wire_size=worker["ordinal_wire_size"],
                       open_public_ordinal_worker=worker["ordinal_link_open_entry"],
                       admit_public_ordinal_worker=worker["ordinal_link_admit_entry"])
    source = products / "public-ordinal-coordinator.asm"
    raw = source.with_suffix(".bin")
    labels = source.with_suffix(".sym")
    files = (
        "ordinal-public-link-coordinator.asm", "ordinal-public-link-boundary.asm",
        "ordinal-public-link-bridge.asm", "ordinal-link-checkout.asm",
        "ordinal-public-link-compare.asm", "ordinal-public-link-publish.asm",
        "ordinal-public-registry-reu.asm", "ordinal-public-phase-mount.asm",
        "ordinal-public-provider-span.asm",
    )
    entries_expected = COORDINATOR_ENTRIES
    has_parse_extension = bool(layout.get("ordinal_public_parse_extension_enabled"))
    emitter = products / "probe.ordinal-publish-entries"
    if emitter.exists():
        emit_inputs = ("object_public_array", "object_record_annex", "emit_control_abi", "append_array_initial",
                       "array_image_length", "schema_initializer_tail", "err_reu", "err_limit",
                       "source_reu_setup", "stock_rpopub_page")
        definitions.update({name: layout[name] for name in emit_inputs if name in layout})
        definitions.update(symbols(emitter))
        files += ("ordinal-public-emit-control.asm",)
        entries_expected = COORDINATOR_ENTRIES | EMIT_ENTRIES
    if "ordinal_import_row" in layout:
        qualify = symbols(products / "probe.ordinal-entries")
        named = bool(layout.get("ordinal_public_named_types"))
        variant = "named" if named else "qualify"
        stock_page = "stock_rpoqln_page" if named else "stock_rpoqlf_page"
        definitions.update({name: layout[name] for name in (
            "ordinal_import_row", "max_exports", "ordinal_parse_worker_ram",
            "ordinal_parse_worker_end", "source_reu_setup", "err_reu",
        )})
        definitions.update(
            ordinal_qualify_export_entry=qualify["ordinal_qualify_export_entry"],
            public_qualify_stock_reu=layout[stock_page] << 8,
            public_qualify_stock_pages=qualify[f"ordinal_{variant}_stock_pages"],
            public_qualify_stock_seal=qualify[f"ordinal_{variant}_stock_seal"],
            ordinal_qualifier_backup=0x3000,
        )
        files += ("ordinal-public-qualifier-control.asm",)
        entries_expected = entries_expected | QUALIFY_ENTRIES
    if layout.get("ordinal_public_compiler_control_enabled"):
        compiler_inputs = (
            "err_syntax", "expression_depth", "compile_arg_words", "max_args", "max_bodies",
            "max_imports", "ordinal_import_row", "ordinal_parse_lane_started",
            "ordinal_import_gate_by_depth", "expression_type", "subscript_promotion", "type_word",
            "term_attributes", "term_arity_mask", "term_kind", "term_local", "term_external",
            "term_high", "term_low", "unpack_call_key", "decoded_call_key",
            "typed_body_marker", "dma_zero_reu",
        )
        definitions.update({name: layout[name] for name in compiler_inputs})
        if "ordinal_public_nominal_actual" in layout:
            definitions.update(ordinal_public_nominal_actual=layout["ordinal_public_nominal_actual"],
                               type_byte=layout["type_byte"])
        definitions.update(ordinal_public_compiler_control_enabled=1, ordinal_public_imports_enabled=1,
                           ordinal_buffer=0xDA00,
                           ordinal_callable_rows=0xDBC1, ordinal_publish_lane_refs=0xD980)
        if layout.get("ordinal_public_named_types"):
            definitions["ordinal_public_named_types"] = 1
        if not has_parse_extension:
            files += ("ordinal-public-call-control.asm", "ordinal-public-compiler-lanes.asm",
                      "ordinal-public-enter-parse.asm", "ordinal-public-compiler-common.asm")
        entries_expected = entries_expected | COMPILER_ENTRIES
    includes = "".join(f'!source "{HERE / name}"\n' for name in files)
    if has_parse_extension:
        includes += """; The compiler scope selects the independent Parse/Generate packet.
ordinal_public_call_control:
    lda #err_reu
    sec
    rts
"""
    source.write_text(bindings(definitions) + f"""* = ${COORDINATOR_RAM:04x}
{includes}
!source "{HERE.parent / 'public-record-abi/cachespan.asm'}"
!if * > public_compare_buffer {{ !error "Ordinal Link code overlaps the canonical comparison buffer" }}
""")
    run([acme, "--strict-segments", "-f", "plain", "-l", labels, "-o", raw, source],
        cwd=products, check=True)
    decoded = raw.read_bytes()
    entries = symbols(labels)
    if entries["cache_span_work_end"] - entries["cache_span_work"] > (
            entries["ordinal_wire_work_end"] - entries["ordinal_wire_work"]):
        raise ValueError("Ordinal cache reader crosses the retired typed trailer state")
    first = entries["saved_public_wire"]
    length = worker["ordinal_wire_work_end"] - worker["ordinal_wire_work"]
    for field, width in (("admitted", 1), ("offset", 2), ("size", 2)):
        address = entries[f"public_pending_{field}"]
        relative = worker[f"ordinal_wire_{field}"] - worker["ordinal_wire_work"]
        if not 0 <= relative <= length - width or address != first + relative:
            raise ValueError(f"Ordinal typed trailer {field} does not match its loan")
    if any(entries[name] != address for name, address in entries_expected.items()):
        raise ValueError("Ordinal Link coordinator vectors moved")
    capsule = checked_header(decoded, COORDINATOR_LIMIT - COORDINATOR_RAM, 0)
    if len(capsule) != CAPSULE_PAGES * 256:
        raise ValueError("Ordinal Link coordinator has the wrong archive extent")
    if display_source is not None:
        assemble_public_display(products, layout, display_source, acme)
    if layout.get("ordinal_readyos_modal_scope"):
        assemble_readyos_modal_scope(products, layout, acme)
    if has_parse_extension:
        from ordinal_public_parse_extension import assemble_public_parse_extension

        assemble_public_parse_extension(products, layout, definitions,
                                        COORDINATOR_RAM, COORDINATOR_LIMIT, acme)
    if "ordinal_var_stock" in layout:
        from ordinal_private_var_stock import assemble_private_ordinal_var

        assemble_private_ordinal_var(products, layout, acme)
    (products / "probe.ordinal-coordinator").write_bytes(capsule)
    print(f"Ordinal Link coordinator uses {len(decoded)} decoded bytes and {len(capsule)} stock bytes.")
    return entries
