"""Stage the checked ordinal built-in and its disjoint compile checkout."""

from pathlib import Path

from ordinal_callable_signed_emit import assemble, definitions
from ordinal_parse_stock import edit
from pack_boot import checked_header
from stock_cache import ORDINAL_STEP_PACKET


HERE = Path(__file__).resolve().parent


def configure_steps(source, hosted):
    _, page, pages = ORDINAL_STEP_PACKET
    main = source / "main.asm"
    constants = {
        "ordinal_step_stock": 1,
        "stock_rpostp_page": page,
        "stock_rpostp_capacity": pages,
        "ordinal_step_pending_root": 0xDBFF,
        "ordinal_step_map_gateway": 0xFEE0,
        "ordinal_step_map_term_target": 0xFEF8,
        "ordinal_step_parse_bridge": 0xFFD5,
        "emit_ordinal_step_group": 0x4FC1 if hosted else 0x4FA8,
        "step_emit_bridge_base": 0x4FC1 if hosted else 0x4F9D,
        "ordinal_step_parse_group": 0xF5,
    }
    layout = main.read_text()
    if not hosted:
        constants["emit_ordinal_step_dispatch_entry"] = constants["step_emit_bridge_base"]
        if "ordinal_array_nominal = 1" in layout:
            # Keep the adjacent comparison tail within the packed phase seed.
            budget = next(line for line in layout.splitlines() if line.startswith("phase_token_budget = "))
            layout = layout.replace(budget + "\n", budget + "+1\n", 1)
    main.write_text(definitions(constants) + layout)
    parser = source / "parser.asm"
    edit(parser, """    jsr parse_expression
    +punctuation ')'
    dec expression_depth
    rts
""", """    jsr parse_expression
finish_ordinal_step_group:
    +punctuation ')'
    dec expression_depth
    rts
""")
    emitter = source / "emitter.asm"
    edit(emitter, "    jmp emit_group_operand\n", """!ifdef emit_ordinal_step_dispatch_entry {
    jmp emit_ordinal_step_dispatch_entry
} else {
    jmp emit_group_operand
}
""")


def build_step_packet(stage, layout, labels, acme):
    """Link the modal handler against the final signed native phase map."""
    linked = layout | labels
    names = (
        "ordinal_coordinator_ram", "ordinal_coordinator_limit", "ordinal_compiler_entry",
        "expression_type", "expression_depth", "enter_expression", "ordinal_assignment_owner", "ordinal_step_pending_root",
        "read_nominal_ordinal_name", "peek", "bump", "expect_char", "require_operand_type", "syntax_at_name",
        "lookup_routine", "lookup_external", "ident", "cursor", "source_read", "is_letter", "name",
        "lookup_parameter", "lookup_routine_local", "lookup_unit_variable", "lookup_constant",
        "ordinal_decl_refs", "select_ordinal_formal", "reference_parameter_type",
        "routine_local_record_first", "routine_local_types", "ordinal_var_refs", "var_kinds",
        "probe_pointer_call_suffix", "lookup_index", "ordinal_callable_rows", "compile_return_type",
        "ordinal_scalar_width", "ordinal_buffer", "ordinal_lower", "ordinal_local_storage",
        "var_string", "signature_type_mask", "type_byte", "type_word", "value", "term_literal",
        "current_term", "term_low", "term_high", "term_next", "term_products", "term_kind",
        "term_attributes", "term_count", "ordinal_step_parse_group", "parse_sp", "emit_sp", "err_reu", "err_limit",
        "put", "put_word", "record_operand", "require_control_version",
        "object_ordinal_guard", "rel_ordinal_guard", "emit_type",
        "ordinal_compiler_scoped", "emit_group_operand", "emit_term_index", "abort_emit", "max_imports",
        "step_emit_bridge_base", "term_group", "term", "parse_expression",
        "ordinal_step_map_term_target", "ordinal_step_parse_bridge",
    )
    fields = {name: linked[name] for name in names}
    fields.update(ordinal_step_shapes=1, ordinal_step_probe_only=1, ordinal_emit_step_core_only=1,
                  ordinal_ord_stock_lookup=1, ordinal_locals_parse_storage=1, ordinal_publish_lane_refs=0xD980)
    workers = ("ordinal-step-coordinator", "ordinal-step-scoped-parse", "ordinal-step-parse",
               "ordinal-ord-parse", "ordinal-step-emit")
    if layout.get("ordinal_var_stock"):
        nominal = ("read_nominal_ordinal_local_name", "parameter_kinds",
                   "typed_argument_var_word", "term_parameter", "array_scalar_reference",
                   "mark_pointer_parameter", "implicit_pointer_operand", "array_reference_id", "actual_signature")
        fields.update({name: linked[name] for name in nominal})
        fields["ordinal_ord_inline_var"] = 1
        workers += ("ordinal-private-var-nominal-inline",)
    emit = (HERE / "ordinal-callable-emit.asm").read_text()
    data_view = emit[emit.index("!zone emit_ordinal_data_view"):emit.rindex("}")]
    start = layout["ordinal_coordinator_ram"]
    end = layout["ordinal_coordinator_limit"]
    entry = layout["ordinal_compiler_entry"]
    source = "\n".join(f'!source "{HERE / (name + ".asm")}"' for name in workers)
    dispatch = (f'!source "{HERE / "ordinal-step-emit-dispatch.asm"}"'
                if not layout["hosted"] else "")
    code, entries = assemble(stage, "ordinal-step-stock", definitions(fields) + f"""
* = ${start:04x}
    !fill ${entry:04x}-*,0
{source}
{data_view}

step_emit_bridge_seed:
!pseudopc step_emit_bridge_base {{
    {dispatch}
    !source "{HERE / 'ordinal-step-native-emit.asm'}"
}}
step_emit_bridge_bytes = *-step_emit_bridge_seed

step_parse_bridge_seed:
!pseudopc ordinal_step_parse_bridge {{
    lda #<term
    sta ordinal_step_map_term_target
    lda #>term
    sta ordinal_step_map_term_target+1
    jmp parse_expression
    !if * > $ffe4 {{ !error "Ordinal expression trampoline crosses the Record bound entry" }}
}}
step_parse_bridge_bytes = *-step_parse_bridge_seed
""", acme)
    if entries["ordinal_step_coordinator"] != entry or layout["stock_rpostp_capacity"] * 256 != end - start:
        raise ValueError("Checked ordinal step does not share the compiler coordinator loan")
    limit = layout["branch_mode"] if layout["hosted"] else min(layout["branch_mode"], layout["schema_select_hook"])
    if (entries["emit_ordinal_step_group"] != layout["emit_ordinal_step_group"]
            or layout["step_emit_bridge_base"] + entries["step_emit_bridge_bytes"] > limit):
        raise ValueError("Checked ordinal step bridge crosses native Emit branch rows")
    (stage / "ordinal-step-stock.bin").write_bytes(checked_header(code, end - start, 0))
