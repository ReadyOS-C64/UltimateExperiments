"""Link the ReadyOS mixed-schema codec and its checked disk checkout."""

from pathlib import Path
from runpy import run_path
from shutil import copyfile
from struct import pack
from subprocess import run

from aggregate_fields import replace_once
from aggregate_qualifier_pack import pack_qualifier_wire
from pack_boot import check_in_place, checked_header
from phase_codec import pack_block


HERE = Path(__file__).resolve().parent
FIXED_ARRAYS = HERE.parent / "fixed-array-values"
DISK_NAME = "rpsagh"
READYOS_CACHE_RAM = 0xD100


def configure_publisher_schema(source, readyos):
    publisher = source / "schemapublisher.asm"
    text = publisher.read_text()
    version = "schema_annex_version" if readyos else "publisher_annex_version"
    start = text.index("!macro call_bounded_publisher")
    end = text.index('!source "src/signaturepublish.asm"', start)
    text = text[:start] + '!source "src/aggregate-publisher-gates.asm"\n\n' + text[end:]
    text = replace_once(text, "signature_emit_cursor = signature_emit_ordinal+1\n",
                        "signature_emit_cursor = signature_emit_ordinal+1\n"
                        "schema_mixed_encoded = signature_emit_ordinal\n")
    for old, new in (
        ("record_schema_encode_only = 1\n", """record_schema_encode_only = 1
record_schema_aggregate_fields = 1
record_schema_aggregate_bank = 1
record_schema_omit_aggregate_slot = 1
"""),
        (f"+   pla\n    stx {version}\n",
         f"+   jsr select_live_record_version\n    pla\n    stx {version}\n"),
        ("!zone snapshot_schema_rows\n", '!source "src/aggregate-publisher-version.asm"\n\n'
         "!zone snapshot_schema_rows\n"),
    ):
        text = replace_once(text, old, new)
    text = replace_once(text, "    sta record_schema_other+1\n", """    sta record_schema_other+1
.encode:
    lda #0
    sta schema_mixed_encoded
""")
    text = replace_once(text, f"    lda {version}\n    sta magic+2\n", f"""    lda {version}
    ldy schema_mixed_encoded
    beq .selected
    ldx #object_record_aggregate
    stx {version}
    ldy record_annex_signed
    ; A named-only annex started with the legacy one-byte header.
    ; Re-encode it once with the signed header if its graph was mixed.
    beq .encode
    txa
.selected:
    sta magic+2
""")
    publisher.write_text(text)
    encoder = source / "encode.asm"
    encoder.write_text(replace_once(encoder.read_text(), "    ora #record_schema_extended_fields\n",
                                    "    ora #record_schema_extended_fields\n"
                                    "!ifdef schema_mixed_encoded { sta schema_mixed_encoded }\n"))
    for name in ("aggregate-publisher-version.asm", "aggregate-publisher-gates.asm", "aggregate-parse-shapes.asm"):
        (source / name).write_bytes((HERE / name).read_bytes())

    # Fix the side table address across Parse, qualification and Emit.
    main = source / "main.asm"
    text = '!source "src/aggregate-parse-shapes.asm"\n' + main.read_text()
    if readyos:
        text = replace_once(text, "        bounded_publisher_main_pages = 7\n",
                            "        bounded_publisher_main_pages = 8\n")
        text = replace_once(text,
                            "bounded_publisher_main_stage+bounded_publisher_main_pages*$100 > bounded_publisher_decoder",
                            "bounded_publisher_main_stage+bounded_publisher_main_pages*$100 > schema_publisher_ram+schema_publisher_pages*$100")
    main.write_text(text)


def configure_link_schema(source, readyos):
    schema = source / "schemaimage.asm"
    text = replace_once(schema.read_text(), '!source "app-schema.sym"\n',
                        '!source "app-schema.sym"\n'
                        'record_schema_aggregate_fields = 1\n'
                        'record_schema_object_version = magic+2\n')
    if readyos:
        text = replace_once(text, "record_schema_work = $7dc0\n", "record_schema_work = $7e60\n")
        main = source / "main.asm"
        settings = main.read_text()
        for old, new in (
            ("schema_loan_pages = 11\n", """schema_loan_pages = 12
record_schema_disk_stage = schema_tool_ram+$200
record_schema_driver_ram = record_schema_disk_stage+schema_seed_pages*$100
!if record_schema_driver_ram <> term_archive_ram+$100 { !error "schema loader must follow its disk input" }
"""),
            ("schema_tool_ram+schema_loan_pages*$100 > term_archive_ram+$100",
             "schema_tool_ram+schema_loan_pages*$100 > source"),
        ):
            settings = replace_once(settings, old, new)
        main.write_text(settings)
    schema.write_text(text)


def configure_qualifier_schema(stage, readyos):
    source = stage / "src"
    qualifier = source / "qualifiedimage.asm"
    text = qualifier.read_text()
    for old, new in (
        ("record_schema_skip_compare = 1\n", """record_schema_skip_compare = 1
record_schema_aggregate_fields = 1
record_schema_object_version = magic+2
"""),
        ("* = qualified_tool_ram\n", """* = qualified_tool_ram-2
    !word aggregate_qualifier_tail-qualified_tool_ram
* = qualified_tool_ram
"""),
        ('!source "src/materialize.asm"\n', '!source "src/aggregate-qualifier-gate.asm"\n'),
    ):
        text = replace_once(text, old, new)
    materialize_guard = '!if record_materialize_work_end > qualified_saved_zp { !error "materializer overlaps compiler state" }\n'
    text = replace_once(text, materialize_guard, "")
    text += '''
aggregate_qualifier_tail:
!pseudopc aggregate_qualifier_materializer_ram {
    !source "src/materialize.asm"
    !if * > aggregate_qualifier_materializer_limit { !error "Record materializer crosses its I/O shadow loan" }
}
'''
    text += materialize_guard
    qualifier.write_text(text)
    (source / "aggregate-qualifier-gate.asm").write_bytes((HERE / "aggregate-qualifier-gate.asm").read_bytes())
    materializer = source / "materialize.asm"
    materializer.write_text(replace_once(materializer.read_text(), "\nmaterialize_record_schema:\n",
                                         "\nmaterialize_banked_record_schema:\n"))
    copyfile(HERE / "aggregate_qualifier_pack.py", stage / "tools" / "aggregate_qualifier_pack.py")
    packer = stage / "tools" / "pack_boot.py"
    if readyos:
        main = source / "main.asm"
        main.write_text(replace_once(main.read_text(), "    qualified_stock_pages = 8\n",
                                     "    qualified_stock_pages = 9\n"))
        gateway = source / "qualifiedgateway.asm"
        text = replace_once(gateway.read_text(), """!ifdef qualified_type_disk_only {
    jmp .disk
    !fill 10,0
} else {
""", """!ifndef qualified_type_disk_only {
""")
        text = replace_once(text, """!ifdef qualified_type_disk_only {
    jmp .decode
    !fill 2,0
} else {
""", """!ifndef qualified_type_disk_only {
""")
        gateway.write_text(replace_once(text, """.decode:
    jmp unpack_staged_block
""", """.decode:
    !source "src/aggregate-qualifier-unpack.asm"
    clc
    rts
"""))
        packer.write_text(replace_once(packer.read_text(), """    qualifier_wire = struct.pack("<H", qualifier_target) + pack_block(qualifier)
    if check_in_place(qualifier_wire, qualifier_stage, qualifier_target) != qualifier:
        raise ValueError("Packed qualified type compiler changes decoded bytes")
""", """    from aggregate_qualifier_pack import pack_qualifier_wire
    qualifier_wire = pack_qualifier_wire(qualifier, symbols, qualifier_stage, qualifier_target)
"""))
    else:
        main = source / "main.asm"
        main.write_text(replace_once(main.read_text(), "schema_qualifier_stock_pages = 9\n",
                                     "schema_qualifier_stock_pages = 10\n"))
        cold = source / "qualifiedcold.asm"
        cold.write_text(replace_once(cold.read_text(), "    jsr unpack_staged_block\n",
                                     '    !source "src/aggregate-qualifier-unpack.asm"\n'))
        text = replace_once(packer.read_text(),
                            '                            wire = struct.pack("<H", target) + pack_block(record_qualifier_seed)\n',
                            """                            from aggregate_qualifier_pack import pack_qualifier_wire
                            wire = pack_qualifier_wire(record_qualifier_seed, symbols, qualifier_stage, target)
""")
        packer.write_text(replace_once(text, """                            if check_in_place(wire, qualifier_stage, target) != record_qualifier_seed:
                                raise ValueError("Packed qualified type compiler changes decoded bytes")
""", ""))
    (source / "aggregate-qualifier-unpack.asm").write_bytes((HERE / "aggregate-qualifier-unpack.asm").read_bytes())


def build_backing(stage, products, codec, acme):
    tools = run_path(str(FIXED_ARRAYS / "run_stock.py"))
    layout = tools["read_symbols"](stage / "app.sym")
    dest = layout["schema_tool_ram"]
    start = layout["record_schema_disk_stage"]
    end = layout["record_schema_driver_ram"]
    raw = codec.read_bytes()
    if layout["app_high_end"] > READYOS_CACHE_RAM or READYOS_CACHE_RAM + end - start > 0xDA00:
        raise ValueError("The schema cache crosses its RAM shadow")
    wire = pack("<H", dest) + pack_block(raw)
    decode_cache = "native_ordinal_guard_run" in layout
    input_address = READYOS_CACHE_RAM if decode_cache else start
    if check_in_place(wire, input_address, dest) != raw:
        raise ValueError("ReadyOS aggregate schema changes during in-place decoding")
    packet = checked_header(wire, end - start, 0)
    bindings = {name: layout[name] for name in (
        "schema_tool_ram", "schema_loan_pages", "record_schema_driver_ram",
        "unpack_staged_block", "checksum_through_page", "dma_c64", "host_source_drive",
    )}
    bindings.update(run_stock_start=start, run_stock_end=end,
                    record_schema_cache_ram=READYOS_CACHE_RAM,
                    aggregate_schema_seal=int.from_bytes(packet[-2:], "little"))
    bindings.update(tools["stock_cache_bindings"](layout, DISK_NAME))
    if decode_cache:
        bindings["ordinal_schema_decode_cache"] = 1
    source = stage / "aggregate-schema-seed.asm"
    source.write_text(f"""{tools['asm_bindings'](bindings)}
run_stock_name = "{DISK_NAME.upper()},S"
* = schema_tool_ram
!source "{HERE / 'aggregate-schema-readyos.asm'}"
""")
    seed = source.with_suffix(".bin")
    run([acme, "--strict-segments", "-I", FIXED_ARRAYS, "-f", "plain", "-l", source.with_suffix(".sym"),
         "-o", seed, source], cwd=stage, check=True)
    codec_limit = end
    if decode_cache:
        # The decode JSR and its return must survive. The disk and
        # cache prefix has finished before decoded output reaches it.
        codec_limit = tools["read_symbols"](source.with_suffix(".sym"))["aggregate_schema_decode_call"]
    if dest + len(raw) > codec_limit:
        raise ValueError("The decoded codec overlaps its active disk loader")
    loader = seed.read_bytes()
    if check_in_place(pack("<H", dest) + pack_block(loader), layout["schema_stage_ram"], dest) != loader:
        raise ValueError("ReadyOS schema loader changes during in-place decoding")
    (products / "probe.aggregate-schema").write_bytes(packet)
    print(f"ReadyOS mixed schema uses {len(wire)} packed disk bytes and {seed.stat().st_size} decoded seed bytes.")
    return seed
