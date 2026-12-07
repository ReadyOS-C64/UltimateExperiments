"""Link the checked private ordinal reference compiler packet."""

from pathlib import Path
from subprocess import run

from ordinal_callable_parse_sizing import ORDINAL_CALLABLE_WORK
from ordinal_parse_stock import DESCRIPTORS, WORK, edit
from ordinal_signed_link_stock import bindings
from pack_boot import checked_header


HERE = Path(__file__).resolve().parent


def configure_readyos_private_var(source):
    typed = source / "typedparse.asm"
    edit(typed, ".scalar_local:\n", ".scalar_local:\ncompile_validated_ordinal_local_reference = *\n")
    edit(source / "parsepointer.asm", "    jsr parse_array_value\n    jmp .finish\n",
         "    jsr parse_private_ordinal_reference_rhs\n    jmp .finish\n")
    with (source / "main.asm").open("a") as module:
        module.write("""
private_ordinal_var_return = readyos_scalar_reference+$21
private_ordinal_native_frame = readyos_frame_reference
parse_private_ordinal_reference_rhs = readyos_scalar_reference+$22
""")


def assemble_private_ordinal_var(products, layout, acme):
    """Share one immutable checkout for native Parse and Generate queries."""
    names = (
        "hosted", "active_overlay", "phase_emit", "last_error", "parse_sp",
        "active_body", "m_exports", "max_args", "max_bodies", "max_imports",
        "header_by_value", "declaration_names_count", "parameter_grouped", "parameter_index",
        "parameter_kinds", "parameter_slots", "typed_argument_var_word", "typed_argument_var_byte",
        "typed_argument_word", "typed_argument_byte_array", "typed_argument_limit", "typed_body_marker",
        "header_descriptor", "header_typed", "declared_array", "assembly_source", "header_low", "header_high", "body_types",
        "expression_depth", "compile_arg_low", "compile_arg_high", "compile_arg_words",
        "expression_type", "subscript_promotion", "type_byte", "type_word", "ordinal_public_nominal_actual",
        "lookup_parameter", "lookup_routine_local", "lookup_unit_variable", "routine_local_record_first",
        "ordinal_local_storage", "for_controls", "slot_bits", "array_reference_id", "actual_signature",
        "array_scalar_reference", "var_address_marker", "array_var_capture", "mark_pointer_parameter",
        "implicit_pointer_operand", "capture_pointer_argument", "save_array_operand", "value",
        "term_parameter", "term_variable", "term_local", "term_external", "term_pointer_write",
        "term_attributes", "term_arity_mask", "term_kind", "term_low", "term_high", "unpack_call_key",
        "decoded_call_key", "statement_count", "statement_first", "statement_kind", "statement_target",
        "stmt_call", "stmt_word", "emit_stmt", "parser_scratch_end", "indexed_parse_var_actual",
        "public_pointer_var_calls", "pointer_reference_term", "compile_qualified_reference",
        "compile_owned_reference", "reference_parameter_argument", "private_ordinal_native_frame",
        "borrowed_element_argument", "compile_validated_ordinal_local_reference", "private_ordinal_var_return",
        "source_reu_setup", "dma", "dma_reu", "dma_c64", "dma_len", "dma_zero_reu", "ordinal_stock_bank",
        "ordinal_import_row", "err_syntax", "err_reu",
    )
    native = {name: layout[name] for name in names}
    native.update(ordinal_buffer=DESCRIPTORS, ordinal_var_refs=WORK+1+layout["max_named_declarations"],
                  ordinal_callable_rows=ORDINAL_CALLABLE_WORK,
                  ordinal_callable_seen=ORDINAL_CALLABLE_WORK+4*layout["max_bodies"],
                  ordinal_header_refs=ORDINAL_CALLABLE_WORK+5*layout["max_bodies"],
                  ordinal_header_body=ORDINAL_CALLABLE_WORK+5*layout["max_bodies"]+4, ordinal_word_range=3)
    if "ordinal_public_nominal_result" in layout:
        native["ordinal_public_alias_rows"] = 1
    start, end = layout["ordinal_coordinator_ram"], layout["ordinal_coordinator_limit"]
    entry = layout["ordinal_compiler_entry"]
    if end-start != layout["stock_rpovar_capacity"]*256 or entry != start+0x24:
        raise ValueError("Private ordinal VAR requires its checked coordinator geometry")
    modules = (
        "ordinal-private-var-control.asm", "ordinal-private-var-workers.asm", "ordinal-private-var-header.asm",
        "ordinal-private-var-nominal.asm",
        "ordinal-private-var-unit.asm", "ordinal-private-var-resolve.asm", "ordinal-var-descriptors.asm",
        "ordinal-public-compiler-common.asm", "ordinal-public-compiler-lanes.asm", "ordinal-private-var-emit.asm",
        "ordinal-private-var-scalar.asm",
    )
    source = products / "ordinal-private-var-stock.asm"
    binary = source.with_suffix(".bin")
    source.write_text(bindings(native) + f"""* = ${start:04x}
!fill ${entry:04x}-*,0
    pha
    lda active_overlay
    cmp #phase_emit
    beq .emit
    pla
    jmp ordinal_private_var_control
.emit:
    pla
    jmp select_private_ordinal_emit
""" + "".join(f'!source "{HERE / name}"\n' for name in modules))
    run([acme, "--strict-segments", "-f", "plain", "-o", binary, source], cwd=products, check=True)
    raw = binary.read_bytes()
    (products / "probe.ordinal-var").write_bytes(checked_header(raw, end-start, 0))
    print(f"Private ordinal VAR uses {len(raw)} decoded bytes in the checked coordinator aperture.")
