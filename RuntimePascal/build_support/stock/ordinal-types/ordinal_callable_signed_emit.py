"""Stage callable guards against an existing signed Generate overlay."""

from pathlib import Path
from struct import pack
from subprocess import run

from counted_step_probe import read_symbols
from ordinal_guard_link import RELOCATION
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
ORDINAL_VERSION = 123
GENERATOR_RAM = 0xD300
GENERATOR_LIMIT = 0xDA00
ORDINAL_POOL = 0xDA00
GATE_SEED = 0xD400
SOURCE_SHADOW = 0xD600
SOURCE_LOAN_BYTES = 0x200
CALLABLE_ROWS = 0xD000
ACTUAL_REFS = 0xD050
ACTUALS_END = 0xD100
ENTRIES = ("ordinal_argument_kind", "emit_ordinal_actual", "emit_ordinal_call_prefix", "emit_ordinal_result")
STORE_ENTRY = "emit_checked_ordinal_assignment"
LOCAL_ENTRY = "emit_ordinal_local_expression"
FOOTER_ENTRY = "append_ordinal_footer_and_initializers"
PUBLIC_CALL_ENTRIES = ("emit_ordinal_intern_import", "begin_ordinal_emit_pass")


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Signed callable Generate route moved in {path}: {old!r}")
    path.write_text(source.replace(old, new))


def configure_signed_callable_emit(stage, gates):
    """Apply the size-preserving routes only for a caller mounting the workers."""
    src = stage / "src"
    names = (*ENTRIES, STORE_ENTRY, LOCAL_ENTRY, *PUBLIC_CALL_ENTRIES, "emit_ordinal_step_dispatch")
    prefix = "".join(f"{name}_entry = ${gates[name + '_entry']:04x}\n"
                     for name in names if name + "_entry" in gates)
    replace(src / "main.asm", "!cpu 6510\n", "!cpu 6510\n" + prefix)
    if STORE_ENTRY + "_entry" in gates:
        replace(src / "emitflow.asm", "    jsr emit_increment\n    bcc .advance\n",
                "    jsr emit_checked_ordinal_assignment_entry\n    bcc .advance\n")
    if LOCAL_ENTRY + "_entry" in gates:
        replace(src / "emitflow.asm", "    and #$ff-stmt_boolean_atom\n",
                "    and #$ff-stmt_boolean_atom-stmt_word\n")
        local = src / "emitlocals.asm"
        text = local.read_text()
        target = "    sta emit_type\n    jsr emit_statement_expression\n"
        if target in text:
            replace(local, target,
                    "    sta emit_type\n    jsr emit_ordinal_local_expression_entry\n")
    if ENTRIES[0] + "_entry" not in gates:
        return
    if PUBLIC_CALL_ENTRIES[0] + "_entry" in gates:
        emitter = src / "emitter.asm"
        replace(emitter, "    jsr intern_import\n    jsr record_operand\n",
                "    jsr emit_ordinal_intern_import_entry\n    jsr record_operand\n")
        native = "load_indexed_emit" if "    jsr load_indexed_emit\n" in emitter.read_text() else "indexed_emit_begin"
        replace(emitter, f"    jsr {native}\n", "    jsr begin_ordinal_emit_pass_entry\n")
    replace(src / "emitter.asm", "    lda term_kind,x\n    bne .expression\n    txa\n",
            "    jsr ordinal_argument_kind_entry\n    bne .expression\n    txa\n")
    replace(src / "emitter.asm", ".expression:\n    txa\n    jsr emit_expression\n    lsr .literal_live\n",
            ".expression:\n    txa\n    jsr emit_ordinal_actual_entry\n    lsr .literal_live\n")
    replace(src / "emitter.asm", "emit_call_target:\n    lda #$20\n    jsr put\n",
            "emit_call_target:\n    jsr emit_ordinal_call_prefix_entry\n    nop\n    nop\n")
    replace(src / "emitflow.asm", ".result:\n    lda result_type\n    sta emit_type\n    jsr emit_pascal_record_result\n",
            ".result:\n    lda result_type\n    sta emit_type\n    jsr emit_ordinal_result_entry\n")


def assemble(folder, name, source, acme):
    path = folder / f"{name}.asm"
    binary = path.with_suffix(".bin")
    labels = path.with_suffix(".sym")
    path.write_text(source)
    run([acme, "-f", "plain", "--strict-segments", "-l", labels, "-o", binary, path],
        cwd=folder, check=True)
    return binary.read_bytes(), read_symbols(labels)


def definitions(symbols):
    return "".join(f"{name} = ${value:x}\n" for name, value in symbols.items())


def assemble_signed_callable_emit(folder, layout, visible, acme, *, callables=True, private_store=False, footer=False):
    """Build only the selected workers. Native Emit and its callbacks remain visible."""
    if not (callables or private_store):
        raise ValueError("No signed ordinal Generate workers selected")
    if layout["ordinal_loop_limit"] != GENERATOR_RAM:
        raise ValueError("Signed callable Generate would overlap the counted-step worker")
    if CALLABLE_ROWS + layout["max_bodies"] * 4 > ACTUAL_REFS:
        raise ValueError("Signed callable rows cross the argument map")
    if ACTUAL_REFS + layout["max_terms"] > ACTUALS_END:
        raise ValueError("Signed callable argument map crosses the counted-step worker")
    sources = []
    names = {"put", "put_word", "emit_stmt", "statement_mid", "emit_type", "type_word",
             "require_control_version", "record_operand", "emit_statement_expression"}
    exported = []
    if callables:
        names.update(("term_kind", "term_local", "term_low", "max_bodies", "body_index",
                      "emit_expression", "emit_pascal_record_result"))
        sources.append(f'!source "{HERE / "ordinal-callable-emit.asm"}"\n')
        exported.extend(ENTRIES)
    if private_store:
        names.update(("statement_target", "var_kinds", "store_variable", "emit_increment"))
        sources.append(f'!source "{HERE / "ordinal-guard-emit.asm"}"\n')
        exported.append(STORE_ENTRY)
    if footer:
        names.update(("emit_control_abi", "magic", "array_image_length", "append_array_initial"))
        if layout["hosted"]:
            names.add("schema_initializer_tail")
            if layout["schema_publisher_ram"] >> 8 <= layout["append_array_initial"] >> 8:
                raise ValueError("ReadyOS ordinal footer cannot distinguish the two initializer routes")
        sources.append(f'!source "{HERE / "ordinal-guard-footer-emit.asm"}"\n')
        exported.append(FOOTER_ENTRY)
    binding = {name: layout[name] for name in names}
    if footer and layout["hosted"]:
        binding["ordinal_footer_record_route"] = 1
    binding.update(ordinal_signed_generate=1, object_ordinal_guard=ORDINAL_VERSION, rel_ordinal_guard=RELOCATION,
                   ordinal_callable_rows=CALLABLE_ROWS, ordinal_actual_refs=ACTUAL_REFS,
                   ordinal_buffer=ORDINAL_POOL, ordinal_guard_banked_descriptors=1,
                   ordinal_var_refs=layout.get("ordinal_var_refs", 0xDBA7))
    code, labels = assemble(folder, "signed-ordinal-emit-worker", definitions(binding)
                            + f"* = ${visible:04x}\n" + "".join(sources)
                            + f'!if * > ${visible + SOURCE_LOAN_BYTES:04x}'
                            ' { !error "Ordinal Emit crosses its visible source loan" }\n', acme)
    if SOURCE_SHADOW + SOURCE_LOAN_BYTES > GENERATOR_LIMIT or GATE_SEED + SOURCE_LOAN_BYTES > SOURCE_SHADOW:
        raise ValueError("The Generate source loan exceeds the retired Parse worker")
    wire = pack("<H", GATE_SEED) + pack_block(code)
    packet_bytes = (len(wire) + 2 + 255) & ~255
    packet = checked_header(wire, packet_bytes, 0)
    assert unpack_stream_block(packet, 2) == (code, len(wire))
    assert rolling_sum(packet) == (0, 0)
    entries = {f"{name}_entry": labels[name] for name in exported}
    return code, entries, packet, len(wire) + 2


def assemble_source_loan(folder, layout, driver, visible, acme, *, pages=2, prepare=None, footer=None,
                         check_footer=True, only_status=False):
    if not 1 <= pages <= SOURCE_LOAN_BYTES // 256:
        raise ValueError("Ordinal Emit source loan must fit in its retired Parse pages")
    symbols = {"ordinal_emit_gate_ram": visible, "ordinal_emit_gate_seed": GATE_SEED,
               "ordinal_emit_source_shadow": SOURCE_SHADOW,
               "ordinal_emit_loan_pages": pages}
    if prepare is not None:
        symbols["ordinal_emit_prepare_seed"] = prepare
    if only_status:
        symbols["ordinal_emit_only_status"] = 1
    if footer is not None:
        names = ("append_array_initial", "array_image_length", "err_reu", "fail")
        symbols.update({name: layout[name] for name in names})
        if layout["array_image_length"] < 256:
            raise ValueError("Ordinal footer requires an absolute LDA prologue to restore")
        symbols["ordinal_emit_footer_entry"] = footer
        if check_footer:
            symbols["ordinal_emit_footer_check"] = 1
    saved_result = layout.get("emit_with_saved_result")
    if saved_result is not None:
        symbols["ordinal_emit_stock_entry"] = saved_result
        prologue = b"\x4c" + pack("<H", saved_result)
        replay = ""
    else:
        prologue = b"\xba\x8e" + pack("<H", layout["emit_sp"])
        replay = ("ordinal_emit_stock_entry:\n    tsx\n"
                  f"    stx ${layout['emit_sp']:04x}\n    jmp ${layout['emit_canonical'] + 4:04x}\n")
    source = definitions(symbols) + f"* = ${driver:04x}\n"
    source += f'!source "{HERE / "ordinal-callable-emit-loan.asm"}"\n' + replay
    return assemble(folder, "signed-ordinal-source-loan", source, acme)[0], prologue


def build_signed_generate_loan(folder, layout, visible, acme, *, callables=True, private_store=False,
                               prepare=None, footer=False, check_footer=True, only_status=False):
    """Return the late Pascal Generate checkout driver and checked worker packet."""
    worker, gates, packet, used = assemble_signed_callable_emit(
        folder, layout, visible, acme, callables=callables, private_store=private_store, footer=footer,
    )
    driver_address = layout["emit_pascal_end"]
    pages = (len(worker) + 255) // 256
    driver, prologue = assemble_source_loan(folder, layout, driver_address, visible, acme, pages=pages, prepare=prepare,
                                           footer=gates.get(FOOTER_ENTRY + "_entry"), check_footer=check_footer,
                                           only_status=only_status)
    limit = min(layout["branch_mode"], layout["schema_select_hook"]
                if layout["schema_select_hook"] >= driver_address else layout["branch_mode"])
    if driver_address + len(driver) > limit:
        raise ValueError("Ordinal Emit's Pascal-only loan driver crosses live Generate code or branch rows")
    return driver_address, driver, prologue, worker, gates, packet, used
