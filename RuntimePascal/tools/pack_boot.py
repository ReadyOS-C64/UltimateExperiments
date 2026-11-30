"""Pack the ACME bootstrap images into the launch PRG."""

import argparse
from pathlib import Path
import re
import struct

from bootstrap_codec import LITERAL_LIMIT, pack_boot_block
from phase_codec import pack_block, unpack_stream_block


def check_in_place(data, start, destination):
    decoded, end = unpack_stream_block(data, 2, input_address=start, output_address=destination)
    if end != len(data):
        raise ValueError("Unexpected trailing bytes in compressed block")
    return decoded


def rolling_sum(data, salt=0):
    low = high = salt
    for byte in data:
        low = (low + byte) & 255
        high = (high + low) & 255
    return low, high


def checked_header(tokens, capacity, salt):
    if len(tokens) > capacity - 2:
        raise ValueError(f"Packed assembly header and checksum need {len(tokens) + 2} bytes, with {capacity} reserved")
    padded = tokens.ljust(capacity - 2, b"\0")
    low, high = rolling_sum(padded, salt)
    return padded + bytes(((-low - high) & 255, high))


def pack_main_seed(data, start, symbols, macro_control):
    disk_start = symbols["seed_disk"] - start
    disk_end = symbols["end_disk"] - start
    header_start = symbols["seed_asm_header"] - start
    header_end = symbols["end_asm_header"] - start
    guard_start = symbols["seed_asm_guard"] - start
    guard_end = symbols["end_asm_guard"] - start
    validate_start = symbols["seed_asm_validate"] - start
    validate_end = symbols["end_asm_validate"] - start
    asm_start = symbols["seed_asm_encoder"] - start
    asm_end = symbols["end_asm_encoder"] - start
    opcode_end = symbols["end_asm_opcodes"] - start
    layout_end = symbols["end_asm_layout"] - start
    abi_end = symbols["end_asm_abi"] - start
    owned_end = symbols["end_asm_owned"] - start
    pointer_end = symbols["end_asm_pointer"] - start
    record_end = symbols["end_asm_record"] - start
    macro_end = symbols["end_asm_macro"] - start
    macro_map_end = symbols["end_asm_macro_map"] - start
    if macro_map_end != symbols["seed_parse_scanner"] - start:
        raise ValueError("Unexpected data between macro map and scanner")
    parser_start = symbols["seed_parser"] - start
    emitter_start = symbols["seed_emitter"] - start
    scanner_start = symbols["seed_parse_scanner"] - start
    scanner_end = symbols["end_parse_scanner"] - start
    lookup_end = symbols["end_parse_lookup"] - start
    help_start = symbols["shell_help"] - start
    help_end = symbols["end_shell_help"] - start

    placements = {}

    def pack_phase(phase, blocks, *, fixed=False, pad=True):
        encoded = [(target, raw, struct.pack("<H", target) + pack_block(raw))
                   for target, raw in blocks]
        stream_size = sum(len(block) for _, _, block in encoded)
        if fixed:
            capacity = symbols[f"{phase}_token_bytes"]
            stage = symbols[f"{phase}_packed_ram"]
        else:
            capacity = stream_size
            stage = symbols[f"{phase}_packed_end"] - stream_size
            if stage < symbols["window"]:
                raise ValueError(f"Packed {phase} overlaps resident code")
        if stream_size > capacity:
            raise ValueError(f"Packed {phase} needs {stream_size} bytes, with {capacity} reserved")
        stream = bytearray()
        for target, raw, tokens in encoded:
            if target < stage + stream_size:
                block_start = stage + len(stream)
                block_end = block_start + len(tokens)
                if block_end < stage + stream_size and target + len(raw) > block_end:
                    raise ValueError(f"Packed {phase} output overlaps a later block")
                decoded = check_in_place(tokens, block_start, target)
            else:
                decoded, _ = unpack_stream_block(tokens, 2)
            if decoded != raw:
                raise ValueError(f"Packed {phase} does not decode to its original image")
            stream.extend(tokens)
        packed = bytes(stream)
        return (packed.ljust(capacity, b"\0") if pad else packed), stage

    window = symbols["window"]
    phases = bytearray()
    for name, begin, end in (("edit", 0, parser_start), ("parse", parser_start, emitter_start),
                             ("emit", emitter_start, disk_start)):
        tokens, stage = pack_phase(name, [(window, data[begin:end])])
        if name == "edit" and start + len(tokens) > symbols["compiler_key_ram"]:
            raise ValueError("Packed editor boot input overlaps installed compiler helpers")
        placements[symbols[f"phase_{name}"]] = stage, len(phases), len(tokens)
        phases.extend(tokens)
    budget = symbols["phase_token_budget"]
    if len(phases) > budget:
        raise ValueError(f"Packed window phases need {len(phases)} bytes, with {budget} reserved")

    disk, disk_stage = pack_phase("disk", [(window, data[disk_start:disk_end])])
    if len(disk) > symbols["disk_seed_capacity"]:
        raise ValueError("Packed Disk exceeds its REU backing")
    placements[symbols["phase_disk"]] = disk_stage, symbols["disk_seed_reu"], len(disk)

    scanner, _ = pack_phase("scanner", [
        (symbols["parse_lookup_ram"], data[scanner_end:lookup_end]),
        (symbols["parse_scanner_ram"], data[scanner_start:scanner_end]),
    ], fixed=True)
    help_text, _ = pack_phase("shell_help", [(symbols["load_stage"], data[help_start:help_end])], fixed=True)
    assembly, _ = pack_phase("asm_encoder", [(symbols["asm_encoder_ram"], data[asm_start:asm_end])], fixed=True)
    opcode, _ = pack_phase("asm_opcode", [(symbols["asm_opcode_ram"], data[asm_end:opcode_end])], fixed=True)
    layout, _ = pack_phase("asm_layout", [(symbols["asm_layout_ram"], data[opcode_end:layout_end])],
                           fixed=True)
    abi, _ = pack_phase("asm_abi", [(symbols["asm_abi_ram"], data[layout_end:abi_end])],
                        fixed=True)
    owned, _ = pack_phase("asm_owned", [(symbols["asm_owned_ram"], data[abi_end:owned_end])],
                          fixed=True)
    pointer = data[owned_end:pointer_end]
    record = data[pointer_end:record_end]
    macro, _ = pack_phase("asm_macro", [(symbols["asm_macro_ram"], data[record_end:macro_end])],
                           fixed=True)
    macro_map, _ = pack_phase("asm_macro_map", [(symbols["asm_macro_map_ram"], data[macro_end:macro_map_end])],
                               fixed=True)
    validation, _ = pack_phase("asm_validate", [
        (symbols["asm_validate_ram"], data[validate_start:validate_end]),
    ], fixed=True)
    guard = bytearray(data[guard_start:guard_end])
    tools = (opcode, assembly, layout, abi, macro, macro_map, validation,
             macro_control, owned, pointer, record)
    sums = [rolling_sum(tool, -len(tool) & 255) for tool in tools]
    if len(sums) != symbols["asm_seed_count"]:
        raise ValueError("Assembly tool verification table does not match its descriptors")
    for digit, name in enumerate(("asm_seed_sum_lo", "asm_seed_sum_hi")):
        offset = symbols[name] - symbols["asm_guard_ram"]
        guard[offset:offset + len(sums)] = bytes(value[digit] for value in sums)
    header, _ = pack_phase("asm_header", [
        (symbols["branch_mode"], data[header_start:header_end]),
        (symbols["asm_guard_ram"], bytes(guard)),
    ], fixed=True, pad=False)
    header = checked_header(header, symbols["asm_header_token_bytes"], symbols["asm_header_packed_ram"] & 255)
    tail = (data[disk_end:header_start] + data[header_end:guard_start]
            + data[guard_end:validate_start] + data[validate_end:asm_start] + opcode + scanner
            + data[lookup_end:help_start] + help_text + data[help_end:])
    if budget + len(tail) != symbols["main_seed_size"]:
        raise ValueError("Packed overlays do not match the REU seed layout")
    return (phases, tail, assembly + disk, layout, abi, owned, pointer, record, header, macro, macro_map, validation), placements


def pack_boot(raw, symbols):
    load = int.from_bytes(raw[:2], "little")
    origin = load - 2
    stream = symbols["boot_stream"]
    manifest = symbols["boot_manifest"]
    manifest_end = symbols["end_boot_manifest"]
    stage = symbols["boot_stage"]
    if symbols.get("pack_boot_literal_limit", LITERAL_LIMIT) != LITERAL_LIMIT:
        raise ValueError("Packed token limit does not match the cold bootstrap decoder")
    if not load < stream < manifest < manifest_end == origin + len(raw):
        raise ValueError("Invalid bootstrap image bounds")

    records = list(struct.iter_unpack("<HHH", raw[manifest - origin:]))
    if len(records) < 3 or records[0][0] != stream or records[1][0] != stage:
        raise ValueError("Expected the direct REU seed and staged tail before CPU helpers")

    packed = bytearray(raw[:stream - origin])

    def patch_word(field, index, value):
        low = symbols[f"{field}_lo"] + index - origin
        high = symbols[f"{field}_hi"] + index - origin
        if not (2 <= low < stream - origin and 2 <= high < stream - origin):
            raise ValueError(f"{field} table must be in the PRG prefix")
        packed[low] = value & 0xff
        packed[high] = value >> 8

    cursor = stream
    cpu_blocks = []
    for index, (target, start, size) in enumerate(records):
        if start != cursor or size == 0 or start + size > manifest:
            raise ValueError("Bootstrap manifest must cover the raw images in order")
        data = raw[start - origin:start - origin + size]
        cursor += size
        if index == 0:
            if "seed_editor" in symbols:
                control_start = symbols["seed_asm_macro_control"] - origin
                control_end = symbols["end_asm_macro_control"] - origin
                seeds, placements = pack_main_seed(data, start, symbols, raw[control_start:control_end])
                for phase, (destination, offset, length) in placements.items():
                    for field, value in (("staging", destination), ("offsets", offset), ("sizes", length)):
                        patch_word(f"overlay_{field}", phase, value)
                for seed_index, seed in enumerate(seeds):
                    patch_word("boot_seed_source", seed_index, origin + len(packed))
                    patch_word("boot_seed_length", seed_index, len(seed))
                    packed.extend(seed)
                patch_word("boot_seed_source", len(seeds), origin + len(packed))
            else:
                packed.extend(data)
            continue
        end = target + len(data)
        in_app_high = (symbols.get("app_high_ram", 0x10000)
                       <= target < end <= symbols.get("app_high_end", 0))
        if target < stream or (end > symbols["library_disk_limit"] and not in_app_high):
            raise ValueError("Bootstrap output overlaps the unpacker or leaves the app")
        # The second block is copied to REU before the CPU images install.
        if any(target < upper and lower < end for lower, upper, _ in cpu_blocks[1:]):
            raise ValueError("Bootstrap CPU destinations overlap")
        cpu_blocks.append((target, end, struct.pack("<H", target) + pack_boot_block(data)))
    if cursor != manifest:
        raise ValueError("Bootstrap manifest omitted raw data")
    packed_end = origin + len(packed) + sum(len(block) for _, _, block in cpu_blocks) + 2
    if packed_end > stage:
        raise ValueError(f"Packed bootstrap ends at ${packed_end:04x} and overlaps unpacking RAM at ${stage:04x}")
    # Bootstrap stashes the first block in REU before the other helpers
    # can reuse its destination. Install the rest in an order that
    # leaves all unread input intact, including a block's own tokens.
    first = cpu_blocks.pop(0)
    if first[0] < packed_end:
        raise ValueError("Bootstrap staging overlaps unread input")
    packed.extend(first[2])
    while cpu_blocks:
        unread = origin + len(packed)
        for index, (target, upper, block) in enumerate(cpu_blocks):
            if target >= packed_end or upper <= unread:
                packed.extend(block)
                del cpu_blocks[index]
                break
        else:
            raise ValueError("Bootstrap output overlaps unread input in every remaining block")
    packed.extend(b"\0\0")
    return packed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("symbols", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    symbols = {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", args.symbols.read_text())}
    args.output.write_bytes(pack_boot(args.raw.read_bytes(), symbols))


if __name__ == "__main__":
    main()
