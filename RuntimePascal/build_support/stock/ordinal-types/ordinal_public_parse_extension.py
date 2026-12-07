"""Build the scoped lexical reader for wider ordinal compiler operations."""

from pathlib import Path
from subprocess import run

from ordinal_signed_link_stock import bindings, symbols
from pack_boot import checked_header


HERE = Path(__file__).resolve().parent


def split_name_scanner(source):
    start = source.index("!zone scan_ordinal_name\n")
    end = source.index("!zone declare_ordinal_enum\n", start)
    return source[:start], source[start:end], source[end:]


def assemble_public_parse_extension(products, layout, definitions, start, end, acme):
    """The alternate worker shares the regular coordinator's checked loan."""
    scanner = split_name_scanner((HERE / "ordinal-declarations.asm").read_text())[1]
    required = ("peek", "bump", "is_letter", "name", "ident", "lookup_named_declaration",
                "declaration_types", "rewind_name", "lookup_index", "import_name", "qualified_tail",
                "qualified_tail_after_dot", "find_module", "found_slot", "abort", "parse_sp",
                "max_named_declarations", "max_vars")
    address = layout.get("ordinal_parse_work", 0xDB96)
    refs = address + 1
    root = refs + layout["max_named_declarations"] + layout["max_vars"] + 3
    definitions = definitions | {name: layout[name] for name in required} | {
        "ordinal_public_names": 1,
        "ordinal_public_parse_extension_enabled": 1,
        "ordinal_decl_refs": refs,
        "ordinal_decl_root": root,
        "ordinal_alias_byte": 0xC1,
        "ordinal_alias_word": 0xC2,
        "ordinal_constant_candidate": 1,
    }
    nominal = ""
    if "ordinal_var_stock" in layout:
        definitions["ordinal_var_stock"] = 1
    loop_scope = ""
    if "ordinal_loop_shared_scope" in layout:
        names = ("ordinal_loop_shared_scope", "ordinal_loop_parse_ram", "stock_rposyn_page",
                 "ordinal_syntax_swap_bytes", "ordinal_parse_dma_entry", "aux", "dma_c64",
                 "ordinal_stock_bank", "hosted")
        definitions.update({name: layout[name] for name in names})
        loop_scope = f'!source "{HERE / "ordinal-loop-public-scope.asm"}"\n'
    if "ordinal_public_nominal_result" in layout:
        names = ("cursor", "source_read", "syntax_at_name", "lookup_compile_export",
                 "append_generated_term", "term_literal", "value", "ordinal_public_nominal_result",
                 "qualified_name", "name_source", "extern_count", "lookup_external", "err_limit",
                 "header_descriptor", "declared_type", "signature_type_mask",
                 "typed_result_boolean", "declaration_arity", "typed_argument_word", "typed_argument_byte")
        definitions.update({name: layout[name] for name in names})
        definitions.update(ordinal_assignment_owner=root + 4, ordinal_length=0xDC08,
                           ordinal_name_bytes=8, ordinal_enum_names=5, ordinal_word_range=3,
                           ordinal_public_alias_rows=1,
                           ordinal_header_refs=definitions["ordinal_callable_rows"] + 5 * layout["max_bodies"])
        nominal = f'!source "{HERE / "ordinal-public-flow-parse.asm"}"\n'
        nominal += f'!source "{HERE / "ordinal-public-alias-parse.asm"}"\n'
        raw = (HERE / "ordinal-public-nominal-parse.asm").read_text()
        nominal += raw[raw.index("!zone append_qualified_ordinal_member\n"):]
    source = products / "public-ordinal-parse-extension.asm"
    binary = source.with_suffix(".bin")
    labels = source.with_suffix(".sym")
    include = "".join(f'!source "{HERE / name}"\n' for name in (
        "ordinal-link-checkout.asm", "ordinal-public-registry-reu.asm",
        "ordinal-public-phase-mount.asm", "ordinal-public-provider-span.asm",
        "ordinal-public-qualifier-control.asm",
        "ordinal-public-call-control.asm", "ordinal-public-compiler-lanes.asm",
        "ordinal-public-enter-parse.asm", "ordinal-public-compiler-common.asm",
    ))
    include += f'!source "{HERE.parent / "public-record-abi/cachespan.asm"}"\n'
    source.write_text(bindings(definitions) + f"""* = ${start:04x}
    !fill $24,0
ordinal_compiler_entry:
    jmp ordinal_public_extension_control
cache_span_work: !fill 11,0
{include}
!source "{HERE / 'ordinal-public-extension-control.asm'}"
{loop_scope}
!source "{HERE / 'ordinal-public-name-parse.asm'}"
{scanner}
{nominal}
!if * > ${end:04x} {{ !error "Ordinal Parse extension exceeds its coordinator loan" }}
""")
    run([acme, "--strict-segments", "-f", "plain", "-l", labels, "-o", binary, source],
        cwd=products, check=True)
    decoded = binary.read_bytes()
    entries = symbols(labels)
    if entries["ordinal_compiler_entry"] != start + 0x24:
        raise ValueError("Ordinal Parse extension does not share the compiler entry")
    (products / "probe.ordinal-parse-extension").write_bytes(checked_header(decoded, end - start, 0))
    print(f"Ordinal Parse extension uses {len(decoded)} decoded bytes in its checked coordinator loan.")
