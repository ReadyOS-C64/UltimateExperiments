"""Build the signed callable emitter from invariant native term rows."""

from pathlib import Path
from struct import pack

from ordinal_callable_signed_emit import (
    ENTRIES, FOOTER_ENTRY, GATE_SEED, LOCAL_ENTRY, ORDINAL_POOL, ORDINAL_VERSION, PUBLIC_CALL_ENTRIES,
    STORE_ENTRY, assemble, definitions,
)
from ordinal_guard_link import RELOCATION
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
CALLABLE_ROWS = 0xDBC1
SOURCE_LOAN = 0x8500
SOURCE_LOAN_BYTES = 0x200
READYOS_ROW_LIMIT = 0xDC08


def build_archived_callable_emit(folder, layout, acme="acme", *, visible=SOURCE_LOAN, private=False):
    """Return native code, entry addresses, and the checked Generate input."""
    names = (
        "put", "put_word", "emit_stmt", "statement_mid", "emit_type", "type_word",
        "require_control_version", "record_operand", "emit_statement_expression",
        "term_kind", "term_local", "term_low", "term_attributes", "term_arity_mask", "max_bodies",
        "body_index", "emit_expression", "emit_pascal_record_result",
    )
    if CALLABLE_ROWS + layout["max_bodies"] * 4 > READYOS_ROW_LIMIT:
        raise ValueError("Ordinal callable body rows overlap the descriptor workspace")
    bindings = {name: layout[name] for name in names}
    bindings.update(ordinal_signed_generate=1, ordinal_signed_derived_actuals=1,
                    object_ordinal_guard=ORDINAL_VERSION, rel_ordinal_guard=RELOCATION,
                    ordinal_callable_rows=CALLABLE_ROWS, ordinal_buffer=ORDINAL_POOL)
    exported = ENTRIES
    sources = ("ordinal-callable-emit.asm",)
    if private:
        private_names = ("statement_target", "var_kinds", "store_variable", "emit_increment",
                         "emit_control_abi", "magic", "array_image_length", "append_array_initial")
        bindings.update({name: layout[name] for name in private_names})
        bindings.update(ordinal_guard_shared_emit=1, ordinal_var_refs=layout.get("ordinal_var_refs", 0xDBA7))
        if "ordinal_typed_loops" in layout:
            bindings["ordinal_typed_loops"] = 1
        if "ordinal_step_stock" in layout:
            bindings["ordinal_step_stock"] = 1
            if layout["hosted"]:
                bindings["ordinal_step_hosted_emit"] = 1
                names = ("emit_group_operand", "emit_ordinal_step_group")
                bindings.update({name: layout[name] for name in names})
                sources += ("ordinal-step-emit-dispatch.asm",)
                exported += ("emit_ordinal_step_dispatch",)
        if "ordinal_append_scoped" in layout:
            bindings.update(ordinal_append_scoped=layout["ordinal_append_scoped"], abort_emit=layout["abort_emit"])
        if layout["hosted"]:
            if layout["schema_publisher_ram"] >> 8 <= layout["append_array_initial"] >> 8:
                raise ValueError("ReadyOS ordinal footer cannot distinguish the initializer routes")
            bindings.update(ordinal_footer_record_route=1, schema_initializer_tail=layout["schema_initializer_tail"])
        sources = ("ordinal-guard-emit.asm", *sources, "ordinal-guard-footer-emit.asm")
        exported = (STORE_ENTRY, *exported, FOOTER_ENTRY)
        if "ordinal_local_variables" in layout:
            bindings.update(ordinal_local_variables=1, statement_kind=layout["statement_kind"],
                            type_byte=layout["type_byte"])
            exported += (LOCAL_ENTRY,)
        if "ordinal_compiler_scoped" in layout:
            names = ("ordinal_compiler_scoped", "intern_import", "import_id", "import_saved_x",
                     "import_saved_y", "decoded_call_key", "abort_emit")
            bindings.update({name: layout[name] for name in names})
            begin = "load_indexed_emit" if layout["hosted"] else "indexed_emit_begin"
            bindings["ordinal_native_emit_begin"] = layout[begin]
            exported += PUBLIC_CALL_ENTRIES
            if "ordinal_var_stock" in layout:
                bindings["ordinal_var_stock"] = 1
    includes = "".join(f'!source "{HERE / name}"\n' for name in sources)
    code, labels = assemble(folder, "ordinal-archived-callable-emit",
                            definitions(bindings) + f"* = ${visible:04x}\n" + includes, acme)
    if len(code) > SOURCE_LOAN_BYTES:
        raise ValueError("Ordinal callable Generate crosses the temporary source loan")
    wire = pack("<H", GATE_SEED) + pack_block(code)
    stock = checked_header(wire, SOURCE_LOAN_BYTES, 0)
    if unpack_stream_block(stock, 2) != (code, len(wire)) or rolling_sum(stock) != (0, 0):
        raise ValueError("Ordinal callable Generate stock changes during checked packing")
    entries = {f"{name}_entry": labels[name] for name in exported}
    return code, entries, stock, len(wire) + 2
