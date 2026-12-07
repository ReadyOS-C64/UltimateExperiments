"""Pack fixed-array Run stock against signed host addresses."""

from argparse import ArgumentParser
from pathlib import Path
from re import findall
from struct import pack
from subprocess import run

from pack_boot import checked_header
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent


def read_symbols(path):
    return {name: int(value, 16) for name, value in findall(r"\b(\w+)\s*=\s*\$(\w+)", path.read_text())}


def asm_bindings(symbols):
    return "\n".join(f"{name} = ${value:x}" for name, value in symbols.items())


def stock_cache_bindings(layout, packet_name):
    symbol = f"stock_{packet_name.lower()}"
    page_symbol = f"{symbol}_page"
    if page_symbol not in layout:
        return {}
    symbols = ("source_reu_setup", "stock_cache_bank", "dma", "dma_reu", "dma_c64", "dma_len")
    return {name: layout[name] for name in symbols} | {
        "run_stock_reu_page": layout[page_symbol],
        "run_stock_reu_pages": layout[f"{symbol}_pages"],
    }


def assemble(output, name, source, acme):
    assembly = output / f"{name}.asm"
    program = assembly.with_suffix(".prg")
    symbols = assembly.with_suffix(".sym")
    assembly.write_text(source)
    run([acme, "--strict-segments", "-I", HERE, "-f", "cbm", "-l", symbols, "-o", program, assembly],
        cwd=output, check=True)
    return program.read_bytes(), read_symbols(symbols)


def section(image, labels, first, last):
    origin = int.from_bytes(image[:2], "little")
    start, end = (labels[name] for name in (first, last))
    return image[2 + start - origin:2 + end - origin]


def make_packet(image, symbols):
    parts = (
        ("array_value_gateway_start", "array_value_gateway_end", 0x4B7B),
        ("array_value_worker_start", "descriptor_worker_end", 0xFC00),
    )
    blocks = []
    for first, last, limit in parts:
        start, end = symbols[first], symbols[last]
        if not start < end <= limit or (start < 0x5700 and end > 0x5300):
            raise ValueError(f"Fixed-array worker at {start:04x}–{end:04x} crosses its loan")
        decoded = section(image, symbols, first, last)
        encoded = pack("<H", start) + pack_block(decoded)
        if unpack_stream_block(encoded, 2) != (decoded, len(encoded)):
            raise ValueError("Fixed-array stock changes during round-trip decoding")
        blocks.append(encoded)
    encoded = b"".join(blocks)
    return checked_header(encoded, 1024, 0), len(blocks[0]), len(encoded)


def build_run_stock(output, layout, hosted, acme="acme"):
    output = output.resolve()
    names = """
        string_concat_buffer string_character_buffer buffer_gate_image run_support_size
        indexed_string_stock_reu asm_macro_text_reu asm_macro_text_bytes
        string_concat_page string_value_floor string_value_floor_high string_value_store_floor
        string_left_address string_left_upper_page string_right_address string_right_upper_page
        slot_bits module_slots array_data_ram array_upper_ram copy_string_bytes
        array_reference frame_array_bound max_packed_frame_bytes
        read_word_arg word_arg_sp run_stack run_high ptr aux wide_array_mode wide_array_base wide_array_bound
        runtime_value_error last_error err_array_range err_stack err_reu err_source_io
        dma_c64 dma_reu dma_len dma host_source_drive checksum_through_page source_reu_setup
        unpack_staged_block unpack_two_staged_blocks array_value_bound_dispatch classify_wide_bound
    """.split()
    if hosted:
        names.append("host_reu_bank")
    if "aggregate_layout_vectors_ram" in layout:
        names.append("fixed_array_compiler_limit")
    bundled = "native_fixed_array_admission" in layout
    if bundled:
        names.extend(("native_fixed_array_admission", "fixed_array_bundle_checkout_ram",
                      "indexed_string_stock_bytes", "fixed_array_run_return_patch", "fail",
                      "required_heap_providers", "provider_array_value"))
        if hosted:
            names.append("prepare_snapshot_pages")
        if "record_aggregate_run_loan" in layout:
            names.append("record_aggregate_run_loan")
    file_name = "RPARRH" if hosted else "RPARRS"
    bindings = asm_bindings({name: layout[name] for name in names} | stock_cache_bindings(layout, file_name))
    output.mkdir(parents=True, exist_ok=True)
    prg, workers = assemble(output, "fixed-array-run-worker", f"""{bindings}
hosted = {int(hosted)}
!source "{HERE / 'run-stock-layout.asm'}"
!source "{HERE / 'run-layout.asm'}"
* = array_value_gateway_ram
array_value_gateway_start:
!source "{HERE / 'run-veneers.asm'}"
!source "{HERE / 'run-dispatch.asm'}"
array_value_gateway_end:
* = array_value_worker_ram
array_value_worker_start:
!source "{HERE / 'run-vectors.asm'}"
!source "{HERE / 'value-pool.asm'}"
!source "{HERE / 'value-copy.asm'}"
!source "{HERE / 'run-descriptor.asm'}"
!source "{HERE / 'run-result.asm'}"
descriptor_worker_end:
""", acme)
    if bundled:
        for name in ("array_value_snapshot_entry", "array_value_reserve_result_entry",
                     "array_value_copy_result_entry", "array_value_index_entry"):
            if workers[name] != layout[name]:
                raise ValueError(f"Fixed-array compiler and Run entries disagree at {name}")
    packet, split, used = make_packet(prg, workers)
    seal = int.from_bytes(packet[-2:], "little")
    inputs = {"dispatch_array_value_bound": workers["dispatch_array_value_bound"],
              "array_value_bank_block_offset": split, "array_value_stock_seal": seal}
    if bundled:
        inputs["finish_array_value_run"] = workers["finish_array_value_run"]
    loader, loader_labels = assemble(output, "fixed-array-run-checkout", f"""{bindings}
{asm_bindings(inputs)}
hosted = {int(hosted)}
!source "{HERE / 'run-stock-layout.asm'}"
* = array_value_checkout_ram
!source "{HERE / 'run-checkout.asm'}"
!source "{HERE / 'run-stock-adapters.asm'}"
""", acme)
    (output / file_name).write_bytes(packet)
    checkout_origin = int.from_bytes(loader[:2], "little")
    checkout_raw = loader[2:]
    checkout_packed = pack("<H", checkout_origin) + pack_block(checkout_raw)
    if unpack_stream_block(checkout_packed, 2) != (checkout_raw, len(checkout_packed)):
        raise ValueError("Fixed-array checkout changes during round-trip decoding")
    if not bundled:
        checkout_page = checked_header(checkout_packed, 256, 0)
        (output / "fixed-array-run-checkout.bin").write_bytes(checkout_page)
    entries = {name: workers[name] for name in (
        "array_value_snapshot_entry", "array_value_reserve_result_entry",
        "array_value_copy_result_entry", "dispatch_array_value_bound",
        "array_value_ordinary_dispatch",
        "set_array_value_bound_dispatch",
    )}
    entries["checkout_array_value_worker"] = loader_labels["checkout_array_value_worker"]
    if not bundled:
        entries["array_value_checkout_seal"] = int.from_bytes(checkout_page[-2:], "little")
    (output / "fixed-array-run-entries.sym").write_text(asm_bindings(entries) + "\n")
    # The caller can choose its low, visible activation address. Keep the
    # arm source relocatable until the host's Run phase checkout packs it.
    if not bundled:
        (output / "fixed-array-run-arm.asm").write_text(
            bindings + f"\nhosted = {int(hosted)}\n"
            + asm_bindings({key: entries[key] for key in ("array_value_checkout_seal", "checkout_array_value_worker")})
            + f'\n!source "{HERE / "run-stock-layout.asm"}"\n'
            + f'!source "{HERE / "arm-run-checkout.asm"}"\n'
        )
    print(f"{file_name} uses {used} packed bytes. Its checkout uses {len(checkout_raw)} decoded bytes.")
    return workers, loader_labels


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("string_worker", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--readyos", action="store_true")
    parser.add_argument("--acme", default="acme")
    args = parser.parse_args()
    layout = read_symbols(args.app) | read_symbols(args.string_worker)
    build_run_stock(args.output, layout, args.readyos, args.acme)


if __name__ == "__main__":
    main()
