"""Stage the checked named ordinal array bounds reader."""

from pathlib import Path
from subprocess import run

from ordinal_parse_stock import DESCRIPTORS, WORK, edit
from ordinal_public_parse_extension import split_name_scanner
from ordinal_signed_link_stock import bindings
from pack_boot import checked_header
from stock_cache import ARRAY_DOMAIN_PACKET


HERE = Path(__file__).resolve().parent


def configure_array_domains(stage, *, nominal=False):
    source = stage / "src"
    main = source / "main.asm"
    body = main.read_text()
    stock = source / "stock-cache-layout.asm"
    if not stock.is_file() or "ordinal_public_parse_extension_enabled = 1" not in stock.read_text():
        raise ValueError("Named ordinal array domains require checked Parse extension stock")
    _, page, pages = ARRAY_DOMAIN_PACKET
    main.write_text(bindings({
        "ordinal_array_domains": 1,
        "stock_rpoarr_page": page,
        "stock_rpoarr_capacity": pages,
    }) + body)
    edit(source / "arrayparse.asm", """read_fixed_array_type:
    +punctuation '['
    jsr word_bound
    jsr peek
    cmp #']'
    beq .count_bound
    lda value
    sta array_lower
    lda value+1
    sta array_lower+1
""", """read_fixed_array_type:
    +punctuation '['
    ldx #$86
    jsr ordinal_compiler_scoped
    bcc .first_bound
    jmp abort
.first_bound:
    bmi .subtract_lower
""")
    edit(source / "arrayparse.asm", """    +punctuation '.'
    ; The range delimiter must be two adjacent dots.
    jsr read_char
    cmp #'.'
    beq +
    jmp syntax
+   jsr bump
    jsr word_bound
    lda value
""", """    jsr word_bound
.subtract_lower:
    lda value
""")
    edit(source / "arrayparse.asm", """.count_bound:
    lda value
    sec
    sbc #1
    sta array_span
    lda value+1
    sbc #0
    ldx #0
    stx array_lower
    stx array_lower+1
""", "")
    if nominal:
        from ordinal_nominal_array_stage import configure_nominal_array_domains

        configure_nominal_array_domains(stage)


def assemble_array_domains(products, layout, acme, *, nominal_reader=None, native_parse=None):
    """Build a separate lexical checkout using the existing coordinator loan."""
    names = ("peek", "is_letter", "name", "ident", "lookup_named_declaration",
             "declaration_types", "rewind_name", "lookup_index", "parse_sp",
             "array_lower", "value", "word_bound", "expect_char", "read_char", "bump", "syntax",
             "syntax_at_name")
    definitions = {name: layout[name] for name in names}
    definitions.update(ordinal_buffer=DESCRIPTORS, ordinal_decl_refs=WORK + 1,
                       ordinal_alias_byte=0xC1, ordinal_alias_word=0xC2,
                       ordinal_constant_candidate=1)
    nominal = ""
    if layout.get("ordinal_array_nominal"):
        from ordinal_nominal_array_stage import nominal_array_bindings

        definitions.update(nominal_array_bindings(layout, nominal_reader))
        nominal = "".join(f'!source "{HERE / name}"\n' for name in (
            "ordinal-array-metadata.asm", "ordinal-array-index.asm", "ordinal-array-frame.asm",
        ))
        if layout.get("ordinal_var_stock"):
            # The array packet already owns the coordinator workspace.
            if native_parse is None:
                raise ValueError("Checked var array indices need the linked native Parse entries")
            table = layout | native_parse
            names = ("ordinal_var_stock", "lookup_parameter", "read_nominal_ordinal_local_name",
                     "select_ordinal_formal", "parameter_kinds", "typed_argument_var_word",
                     "term_parameter", "array_scalar_reference", "mark_pointer_parameter",
                     "implicit_pointer_operand", "actual_signature")
            definitions.update({name: table[name] for name in names})
            nominal += f'!source "{HERE / "ordinal-private-var-nominal-inline.asm"}"\n'
    start = layout["ordinal_coordinator_ram"]
    end = layout["ordinal_coordinator_limit"]
    entry = layout["ordinal_compiler_entry"]
    _, _, pages = ARRAY_DOMAIN_PACKET
    if end-start != pages*256 or not start <= entry < end:
        raise ValueError("Named array stock does not fit the checked coordinator loan")
    scanner = split_name_scanner((HERE / "ordinal-declarations.asm").read_text())[1]
    source = products / "ordinal-array-scope.asm"
    payload = source.with_suffix(".bin")
    source.write_text(bindings(definitions) + f"""
* = ${start:04x}
    !fill ${entry:04x}-*,0
!source "{HERE / 'ordinal-array-scope.asm'}"
{nominal}
{scanner}
!source "{HERE / 'ordinal-array-domain.asm'}"
""")
    run([acme, "--strict-segments", "-f", "plain", "-l", source.with_suffix(".sym"),
         "-o", payload, source], cwd=products, check=True)
    decoded = payload.read_bytes()
    (products / "probe.ordinal-array-domains").write_bytes(checked_header(decoded, end-start, 0))
    print(f"Ordinal array domains use {len(decoded)} decoded bytes in a separate checked loan.")
