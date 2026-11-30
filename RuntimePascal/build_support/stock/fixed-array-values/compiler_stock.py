"""Assemble the checked Pascal array worker using the live phase addresses."""

from os import environ
from pathlib import Path
from re import findall
from runpy import run_path
from subprocess import run


HERE = Path(__file__).resolve().parent
ENTRIES = (
    ("fixed_array_actual_entry", "select_fixed_array_actual"),
    ("fixed_array_import_entry", "lower_managed_import_formals"),
    ("fixed_array_emit_actual_entry", "emit_fixed_array_actual"),
    ("fixed_array_parse_write_entry", "dispatch_fixed_array_result_write"),
    ("fixed_array_parse_assignment_entry", "parse_fixed_array_result_assignment"),
    ("fixed_array_emit_call_entry", "emit_fixed_array_result_call"),
    ("fixed_array_emit_write_entry", "emit_fixed_array_result_write"),
    ("fixed_array_origin_entry", "fixed_array_borrowed_origin"),
)
WORKERS = (
    "parse-actual", "import-actuals", "emit-snapshot", "run-layout",
    "parse-result", "parse-result-call", "parse-result-assignment",
    "emit-result", "subscript-origin",
)


def build_compiler_stock(stage, symbols, boot):
    # The completed bounded string worker exports the Parse and Emit
    # helpers, including the final addresses of its private row routines.
    source = stage / "fixed-array-compiler-worker.asm"
    program = source.with_suffix(".bin")
    layout = source.with_suffix(".sym")
    definitions = "\n".join(f"{name} = ${value:x}" for name, value in sorted(symbols.items()))
    vectors = "".join(f'!if * <> {entry} {{ !error "Fixed-array compiler entry moved" }}\n'
                      f'    jmp {worker}\n' for entry, worker in ENTRIES)
    workers = "".join(f'!source "{HERE / (name + ".asm")}"\n' for name in WORKERS)
    if "aggregate_layout_vectors_ram" in symbols:
        aggregate = run_path(str(HERE.parent / "public-record-abi" / "aggregate_compiler_stock.py"))
        workers += aggregate["compiler_source"]()
    limiter = '!if * > fixed_array_compiler_limit { !error "Fixed-array Pascal worker crosses the Assembly worker" }\n'
    workers += limiter
    if "aggregate_initializer_ram" in symbols:
        workers += aggregate["initializer_source"]()
    source.write_text(definitions + """
!macro punctuation .char {
    lda #.char
    jsr expect_char
}
* = fixed_array_compiler_ram
""" + vectors + workers)
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-l", layout, "-o", program, source],
        cwd=stage, check=True)
    worker = program.read_bytes()
    address = symbols["fixed_array_compiler_ram"]
    initializer = b""
    if "aggregate_initializer_ram" in symbols:
        split = symbols["fixed_array_compiler_limit"] - address
        initializer = worker[split:]
        worker = worker[:split]
        if symbols["aggregate_initializer_ram"] + len(initializer) > 0xfffa:
            raise ValueError("Mixed Record compiler state crosses the RAM vectors")
    if "aggregate_layout_vectors_ram" in symbols:
        second = symbols["aggregate_layout_vectors_ram"]
        split = second - address
        parts = ((address, worker[:split], symbols["fixed_array_compiler_main_pages"]),
                 (second, worker[split:], symbols["aggregate_layout_stock_pages"]))
    else:
        parts = ((address, worker, symbols["fixed_array_compiler_pages"]),)
    packets = []
    sealed = 0
    frame = aggregate["frame_compiler_block"](stage, symbols, boot) if "record_frame_compiler_ram" in symbols else b""
    record_strings = "record_string_expression_emit" in symbols
    string_emit = aggregate["string_expression_emit_block"](stage, symbols, boot) if record_strings else b""
    for target, code, pages in parts:
        wire = target.to_bytes(2, "little") + boot["pack_block"](code)
        if boot["unpack_stream_block"](wire, 2) != (code, len(wire)):
            raise ValueError("Fixed-array Pascal worker changes during packing")
        if initializer:
            if target == symbols["aggregate_layout_vectors_ram"]:
                block = symbols["aggregate_initializer_ram"].to_bytes(2, "little") + boot["pack_block"](initializer)
                if boot["unpack_stream_block"](block, 2) != (initializer, len(block)):
                    raise ValueError("Mixed initializer state changes during packing")
                wire += block + frame
                if not symbols["hosted"]:
                    wire += string_emit
            else:
                # The unused blocks have zero destinations.
                wire += b"\0\0"
                if frame and symbols["hosted"]:
                    wire += b"\0\0"
        packets.append(boot["checked_header"](wire, pages * 256, 0))
        sealed += len(wire) + 2
    print(f"Fixed-array Pascal worker uses {len(worker) + len(initializer)} decoded and {sealed} sealed bytes.")
    if "record_arena_compiler_ram" in symbols:
        arena = run_path(str(HERE.parent / "public-record-abi" / "aggregate_arena_stock.py"))
        workers = {name: int(value, 16) for name, value in
                   findall(r"\b(\w+)\s*=\s*\$(\w+)", layout.read_text())}
        bindings = {name: workers[name] for name in ("record_schema_aggregate_width",
                        "record_schema_field_word_array", "record_schema_field_byte_array",
                        "record_schema_field_string", "read_owned_fixed_array_kind",
                        "read_frame_fixed_array_kind")}
        packets.append(arena["build_packet"](stage, symbols | bindings, boot, string_emit))
    return b"".join(packets)
