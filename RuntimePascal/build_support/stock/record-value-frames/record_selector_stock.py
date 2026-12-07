"""Link and seal the opt-in native Record result-selector stock."""

from os import environ
from pathlib import Path
from re import findall
from shutil import copyfile
from subprocess import run

from pack_boot import checked_header, rolling_sum


HERE = Path(__file__).resolve().parent
PARSE_ORIGIN = 0x0200
PARSE_BYTES = 112
REPORT_PARSE_BYTES = 119
REPORT_CLEANUP = PARSE_ORIGIN + 106
EMIT_ORIGIN = 0x02A7
EMIT_BYTES = 78
REPORT_EMIT_BYTES = EMIT_BYTES + 5
EMIT_OFFSET = 0x80
REPORT_WORKER_OFFSET = 0x140
REPORT_VERIFY_OFFSET = REPORT_WORKER_OFFSET + 13


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"Expected one Record selector hook in {path.name}: {old!r}")
    path.write_text(source.replace(old, new))


def configure_record_value_selectors(stage, readyos, *, selectors=True):
    source = stage / "src"
    main = source / "main.asm"
    shell = source / "standalone.asm"
    ordinal_scope = '!source "src/ordinal-public-link-scope.asm"\n'
    report_checkout = ordinal_scope in shell.read_text()
    scalar_reference = readyos and "ordinal_public_names = 1\n" in main.read_text()
    if not selectors and not scalar_reference:
        raise ValueError("A reference-only selector checkout needs named ordinals on ReadyOS")
    if not readyos:
        budget = next(line for line in main.read_text().splitlines() if line.startswith("phase_token_budget = "))
        replace(main, budget + "\n", budget + "+4\n")
    with main.open("a") as stream:
        stream.write(f"""
term_temporary_record_selector = $f4
parse_record_selector_dispatch = ${PARSE_ORIGIN:04x}
record_selector_parse_bytes = {REPORT_PARSE_BYTES if report_checkout else PARSE_BYTES}
emit_record_selector_dispatch = ${EMIT_ORIGIN:04x}
record_selector_emit_bytes = {REPORT_EMIT_BYTES if report_checkout and not readyos else EMIT_BYTES}
!if parse_record_selector_dispatch+record_selector_parse_bytes > $0277 {{
    !error "Record selector Parse crosses the KERNAL keyboard buffer"
}}
!if emit_record_selector_dispatch+record_selector_emit_bytes+2 > $0300 {{
    !error "Record selector Emit crosses the BASIC vectors"
}}
!if lookup_index < $100 {{
    !error "Record selector needs the absolute-address parser prologue"
}}
!if stock_rprsel_page <> $3b {{
    !error "Record selector scratch must follow the checked packet"
}}
""")
        if scalar_reference:
            stream.write("readyos_scalar_reference = emit_record_selector_dispatch\n")
            if selectors:
                stream.write("""
record_selector_emit_park = $3d
record_selector_emit_address_setup = readyos_scalar_reference+$3d
!if record_selector_emit_park <> stock_rprsel_page+2 | $80+record_selector_emit_bytes+2 > $100 {
    !error "Parked selector Emit bytes cross their auxiliary page"
}
""")
            else:
                stream.write("record_selector_reference_only = 1\n")
        if report_checkout:
            stream.write(f"""
record_selector_report_checkout = 1
record_selector_report_worker = link_validator_ram+${REPORT_WORKER_OFFSET:x}
record_selector_verify_payload = link_validator_ram+${REPORT_VERIFY_OFFSET:x}
record_selector_low_cleanup = ${REPORT_CLEANUP:04x}
""")
            native_start = "build_with_indexed_gateway" if readyos else f"${EMIT_ORIGIN + EMIT_BYTES:04x}"
            stream.write(f"record_selector_native_start = {native_start}\n")
    if selectors:
        replace(source / "parser.asm", """parse_known_local_call:
    tay
    pha                         ; declared signature
    lda lookup_index
""", """parse_known_local_call:
    jmp parse_record_selector_dispatch
    !word 0
parse_after_record_selector:
""")
        replace(source / "emitter.asm", "load_natural_term:\n    lda term_kind,x\n",
                "load_natural_term:\n    jmp emit_record_selector_dispatch\nemit_after_record_selector:\n")
    native = "build_with_indexed_gateway" if readyos else "compile_candidate"
    resident = source / "resident.asm"
    if report_checkout:
        hook = f"    jsr {native}\n"
        if readyos:
            replace(source / "readyos_resident.asm", "host_shell_token_bytes = $365\n",
                    "host_shell_token_bytes = $367\n")
            replace(resident, hook, "    jsr record_selector_compile\n")
            replace(shell, ordinal_scope, """record_selector_compile:
    inc last_error
    ldy #9
    bne record_selector_report_gate
""" + ordinal_scope)
        else:
            replace(resident, "    lda #phase_parse\n" + hook, """record_selector_compile = *
    inc last_error             ; Only a validated prepare clears this pending error.
    ldy #9
    jsr record_selector_report_gate
""")
        loader = source / "ordinal-public-display-load.asm"
        replace(loader, ".load:\n", "record_selector_report_gate = *\n.load:\n")
        if readyos:
            with main.open("a") as stream:
                stream.write("record_selector_restore_result = restore_overlay_result\n")
        else:
            replace(source / "compilecandidate.asm", "    jsr return_compiler_tool\n    pla\n",
                    "    jsr return_compiler_tool\nrecord_selector_restore_result = *\n    pla\n")
    else:
        from ordinal_public_link_stock import configure_public_display_scope

        replace(resident, f"    jsr {native}\n", "    jsr record_selector_compile\n")
        configure_public_display_scope(stage)
        checkout = "record-selector-checkout.asm"
        copyfile(HERE / checkout, source / checkout)
        replace(shell, ordinal_scope, f'!source "src/{checkout}"\n')


def read_symbols(path):
    return {name: int(value, 16) for name, value in findall(
        r"(?m)^\s*(\w+)\s*=\s*\$([\da-f]+)", path.read_text())}


def assemble_dispatch(stage, phase, layout, limit):
    name = f"{phase}_record_selector_dispatch"
    symbol_source = layout[name]
    source = stage / f"record-selector-{phase}.asm"
    binary = source.with_suffix(".bin")
    source.write_text("".join(f"{symbol} = ${value:x}\n" for symbol, value in layout.items()
                              if symbol != name)
                      + f'* = ${symbol_source:04x}\n!source "record-selector-{phase}-dispatch.asm"\n')
    run([environ.get("ACME", "acme"), "-I", HERE, "-f", "plain", "--strict-segments", "-o", binary, source],
        cwd=stage, check=True)
    packet = binary.read_bytes()
    if not 0 < len(packet) <= limit:
        raise ValueError(f"Record selector {phase} needs {len(packet)} bytes, with {limit} reserved")
    return packet.ljust(limit, b"\0")


def build_record_selector_stock(stage, products, readyos):
    layout = read_symbols(stage / "app.sym")
    if readyos:
        layout = read_symbols(stage / "record-stock.sym") | layout
        result = read_symbols(stage / "record-value-result-parse.sym")
        call = read_symbols(stage / "record-value-emit-loader.sym")
        snapshot = read_symbols(stage / "record-value-snapshot.sym")
    else:
        result = call = read_symbols(stage / "record-result-parse.sym")
        snapshot = read_symbols(stage / "record-value-emit.sym")
    layout.update(append_parsed_record_result_snapshot=result["append_parsed_record_result_snapshot"],
                  record_result_call_row=call["record_result_call_row"],
                  emit_record_call_snapshot=snapshot["emit_record_call_snapshot"])
    parse = assemble_dispatch(stage, "parse", layout, layout["record_selector_parse_bytes"])
    emit = assemble_dispatch(stage, "emit", layout, layout["record_selector_emit_bytes"])
    packet = parse.ljust(EMIT_OFFSET, b"\0") + emit + bytes(rolling_sum(parse + emit))
    (products / "probe.record-selector").write_bytes(checked_header(packet, 256, 0))
    if "stock_rpolnk_page" not in layout:
        from ordinal_public_link_stock import assemble_public_display

        assemble_public_display(products, layout, stage / "ordinal-public-display.asm",
                                environ.get("ACME", "acme"))


def build_unused_record_selector_stock(products):
    """Keep paired archive layouts for the ReadyOS-only reference checkout."""
    (products / "probe.record-selector").write_bytes(checked_header(b"", 256, 0))
