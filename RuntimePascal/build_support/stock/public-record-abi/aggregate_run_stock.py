"""Link checked indexed Record Run stock against a signed host's addresses."""

from argparse import ArgumentParser
from pathlib import Path
from runpy import run_path
from struct import pack

from aggregate_fields import replace_once
from pack_boot import checked_header
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
ORDINAL = HERE.parent / "ordinal-types"
HOST_ROUTINES = """
    wide_array_mode wide_array_bound wide_array_bound_hi wide_array_slot wide_array_base last_error
    run_stack word_arg_sp frame_reference_tag array_reference array_string_mode access_frame_reference
    read_word_arg scalar_multiply add_wide_base classify_wide_bound read_classified_wide_index
    wide_array_range_error invalid_pointer ptr aux array_upper_ram resolve_string_address
    string_pair_bound_marker validate_frame_string_address string_pool_resolve
    string_concat_buffer string_character_buffer
""".split()
MOUNT_ROUTINES = """
    dma dma_c64 dma_reu dma_len err_reu err_source_io host_source_drive
    checksum_through_page unpack_two_staged_blocks array_value_bound_dispatch classify_wide_bound
""".split()
PACKET_NAMES = {"standalone": "rpaggs", "readyos": "rpaggh"}
SEED_NAMES = {"standalone": "rpagls", "readyos": "rpaglh"}
# Main RAM below color I/O. Neither host keeps compiler or DLL bytes here.
RECORD_RUN_RAM = 0xD800
RECORD_RUN_LIMIT = 0xDC00


def configure_admission(stage, readyos):
    source = stage / "src"
    main = source / "main.asm"
    text = "record_aggregate_run_loan = 1\n" + main.read_text()
    text = replace_once(text, "    object_typed_end = object_fixed_array_value+2\n",
                        "    object_record_aggregate = object_fixed_array_value+2\n"
                        "    object_typed_end = object_record_aggregate+2\n"
                        "    provider_record_aggregate_demand = provider_array_value|provider_array_indexed\n")
    main.write_text(text)

    if readyos:
        linker = source / "linklookup.asm"
        text = replace_once(linker.read_text(), """    lda #provider_string_value|provider_array_indexed
!ifdef native_fixed_array_admission {
    cpy #object_fixed_array_value
    bcc +
    ora #provider_array_value
}
""", """    tya
    sbc #object_string_value
    lsr
    tax
    lda managed_run_demands,x
""")
        linker.write_text(text)
        resident = source / "resident.asm"
        resident.write_text(replace_once(resident.read_text(), "    !fill $3dac-*,0\n", """managed_run_demands:
    !byte provider_string_value|provider_array_indexed
    !byte provider_string_value|provider_array_indexed|provider_array_value
    !byte provider_record_aggregate_demand
    !fill $3dac-*,0
"""))


def build_stock(app, array_worker, output, acme):
    tools = run_path(str(HERE.parent / "fixed-array-values" / "run_stock.py"))
    read_symbols = tools["read_symbols"]
    layout = read_symbols(app)
    baseline = read_symbols(array_worker)
    gateway = baseline["array_value_gateway_end"]
    banked = RECORD_RUN_RAM
    bindings = {name: layout[name] for name in HOST_ROUTINES}
    bindings.update(record_schema_max_width=32, record_index_packet_stage=baseline["array_value_stock_ram"])
    stock_stage = bindings["record_index_packet_stage"]
    capacity = 0x400
    if stock_stage + capacity > baseline["array_value_stock_end"]:
        raise ValueError("The Record packet exceeds the existing transient stock stage")
    fixed_overlaps = baseline["array_value_worker_ram"] < RECORD_RUN_LIMIT and banked < baseline["descriptor_worker_end"]
    if layout["app_high_end"] > banked or fixed_overlaps:
        raise ValueError("Another Run region overlaps RAM beneath color I/O")
    output.mkdir(parents=True, exist_ok=True)
    ordinal = "native_ordinal_guard_run" in layout
    guard_stock = ""
    if ordinal:
        bindings.update(runtime_value_error=layout["runtime_value_error"],
                        err_ordinal_range=layout["err_ordinal_range"], ordinal_guard_stack_adjust=4)
        guard_stock = f"""
!source "{ORDINAL / 'ordinal-guard-run.asm'}"
* = ${layout['end_buffer_access']:04x}
!source "{ORDINAL / 'ordinal-guard-gate.asm'}"
"""
    image, symbols = tools["assemble"](output, "record-index-worker", f"""{tools['asm_bindings'](bindings)}
!source "{HERE / 'aggregate-frame-field-tags.asm'}"
!source "{HERE / 'aggregate-row-field-tags.asm'}"
* = ${gateway:04x}
!source "{HERE / 'aggregate-run-gateway.asm'}"
* = ${banked:04x}
!source "{HERE / 'aggregate-run-vectors.asm'}"
!source "{HERE / 'aggregate-frame-field-run.asm'}"
!source "{HERE / 'aggregate-row-field-run.asm'}"
!source "{HERE / 'aggregate-field-copy-run.asm'}"
{guard_stock}""", acme)
    banked_end = "end_ordinal_guard_worker" if ordinal else "end_copy_aggregate_record_field"
    blocks = (
        ("dispatch_banked_record_bound", "end_banked_record_index", baseline["array_value_gateway_limit"]),
        ("record_bound_vector", banked_end, RECORD_RUN_LIMIT),
    )
    if ordinal:
        blocks += (("ordinal_runtime_gate", "end_ordinal_runtime_gate", layout["run_dll_ram"]),)
    packed = bytearray()
    offsets = []
    for start, end, limit in blocks:
        entry, boundary = symbols[start], symbols[end]
        if not entry < boundary <= limit:
            raise ValueError(f"Record Run block at ${entry:04x}–${boundary:04x} exceeds its loan")
        if entry < stock_stage + capacity and stock_stage < boundary:
            raise ValueError("The Record Run block overlaps the checked packet stage")
        code = tools["section"](image, symbols, start, end)
        offsets.append(len(packed))
        packed += pack("<H", entry) + pack_block(code)
        if unpack_stream_block(packed, offsets[-1] + 2) != (code, len(packed)):
            raise ValueError("Record Run stock changes during round-trip decoding")
    packet = checked_header(bytes(packed), capacity, 0)
    exports = {
        "dispatch_banked_record_bound": symbols["dispatch_banked_record_bound"],
        "record_bound_vector": symbols["record_bound_vector"],
        "record_index_packet_stage": stock_stage,
        "record_index_packet_end": stock_stage + capacity,
        "record_index_packet_seal": int.from_bytes(packet[-2:], "little"),
        "record_index_packet_high_offset": offsets[1],
    }
    if ordinal:
        exports.update(ordinal_runtime_gate=symbols["ordinal_runtime_gate"],
                       record_index_packet_ordinal_offset=offsets[2])
    mount_start = baseline["array_value_checkout_stage"]
    mount_bindings = exports | {name: layout[name] for name in MOUNT_ROUTINES}
    if ordinal:
        mount_bindings["unpack_staged"] = layout["unpack_staged"]
    for name in ("dispatch_array_value_bound", "array_value_ordinary_dispatch"):
        mount_bindings[name] = baseline[name]
    host = "readyos" if layout["hosted"] else "standalone"
    packet_name = PACKET_NAMES[host]
    mount_bindings.update(tools["stock_cache_bindings"](layout, packet_name))
    mount, mount_labels = tools["assemble"](output, "record-index-mount", f"""{tools['asm_bindings'](mount_bindings)}
run_stock_start = record_index_packet_stage
run_stock_end = record_index_packet_end
run_stock_name = "{packet_name.upper()},S"
* = ${mount_start:04x}
!source "{HERE / 'aggregate-run-mount.asm'}"
!source "{HERE / 'aggregate-run-checkout.asm'}"
!source "{HERE / 'aggregate-run-lease.asm'}"
!source "{HERE.parent / 'fixed-array-values' / 'read-run-stock.asm'}"
""", acme)
    mount_size = len(mount) - 2
    if not stock_stage + capacity <= mount_start < mount_start + mount_size <= layout["string_character_buffer"]:
        raise ValueError("Record Run loader crosses its transient scratch")
    for name in ("mount_record_index_worker", "release_record_index_dispatch"):
        exports[name] = mount_labels[name]
    (output / "record-index-entries.sym").write_text(tools["asm_bindings"](exports) + "\n")
    (output / "record-index-stock.bin").write_bytes(packet)
    print(f"Record Run stock uses {len(packed)} packed bytes before the seal. "
          f"Gateway ${gateway:04x}, banked worker ${banked:04x}, "
          f"loader ${mount_start:04x} ({mount_size} bytes).")


def build_seed(layout, array_checkout, record_output, acme):
    """Return the checked seed bootstrap for the indexed Run bundle."""
    tools = run_path(str(HERE.parent / "fixed-array-values" / "run_stock.py"))
    fixed = array_checkout.read_bytes()
    record = (record_output / "record-index-mount.prg").read_bytes()
    start = layout["indexed_string_stock_start"]
    end = layout["meta"]
    capacity = end - start
    stage = layout["fixed_array_bundle_checkout_ram"]
    first = int.from_bytes(fixed[:2], "little")
    second = int.from_bytes(record[:2], "little")
    if not end <= stage < first <= first + len(fixed) - 2 <= second:
        raise ValueError("Record Run seed loaders cross their input or each other")
    packed = bytearray()
    offsets = []
    for program in (fixed, record):
        offsets.append(len(packed))
        packed += program[:2] + pack_block(program[2:])
        if unpack_stream_block(packed, offsets[-1] + 2) != (program[2:], len(packed)):
            raise ValueError("Record Run loader changes during round-trip decoding")
    seed = checked_header(packed, capacity, 0)
    names = ("required_heap_providers", "required_slots", "module_heap_providers", "slot_bits", "max_modules",
             "provider_string_value", "provider_array_value", "string_concat_page", "run_high",
             "err_source_io", "err_reu", "fail",
             "dma_c64", "checksum_through_page", "unpack_two_staged_blocks", "host_source_drive")
    bindings = {name: layout[name] for name in names}
    fixed_worker = tools["read_symbols"](array_checkout.with_name("fixed-array-run-worker.sym"))
    bindings.update(run_stock_start=start, run_stock_end=end, checkout_array_value_worker=first,
                    finish_array_value_run=fixed_worker["finish_array_value_run"],
                    mount_record_index_worker=second, record_run_seed_second=offsets[1],
                    record_run_seed_seal=int.from_bytes(seed[-2:], "little"))
    host = "readyos" if layout["hosted"] else "standalone"
    bindings.update(tools["stock_cache_bindings"](layout, SEED_NAMES[host]))
    bootstrap, symbols = tools["assemble"](record_output, "record-run-seed-bootstrap", f"""{tools['asm_bindings'](bindings)}
run_stock_name = "{SEED_NAMES[host].upper()},S"
* = ${stage:04x}
!source "{HERE / 'aggregate-run-seed.asm'}"
!source "{HERE.parent / 'fixed-array-values' / 'read-run-stock.asm'}"
""", acme)
    if stage + len(bootstrap) - 2 > first or symbols["checkout_record_run_seed"] != stage:
        raise ValueError("Record Run seed bootstrap overlaps the decoded installer")
    (record_output / "record-run-loader-seed.bin").write_bytes(seed)
    print(f"Record Run loader seed uses {len(packed)} packed bytes. Bootstrap uses {len(bootstrap)-2} decoded bytes.")
    return bootstrap


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("fixed_array_worker", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--acme", default="acme")
    args = parser.parse_args()
    build_stock(args.app, args.fixed_array_worker, args.output.resolve(), args.acme)


if __name__ == "__main__":
    main()
