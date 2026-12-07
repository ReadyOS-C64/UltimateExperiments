"""Stage ReadyOS callable Parse in the existing bounded Record stream."""

from os import environ
from pathlib import Path
from struct import pack

from ordinal_callable_compact_stage import PUBLIC_GATE_RAM, assemble_callable_scope, configure
from ordinal_parse_stock import COMPACT_PACKET_PAGES, edit
from ordinal_callable_readyos_refill import CALLABLE_LIMIT
from ordinal_callable_signed_emit import assemble, definitions
from ordinal_typed_loop_stage import build_loop_helpers
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


CALLABLE_PAGES = 12
BLOCKS_PER_PACKET = 3
CALLABLE_PACKETS = 4


def configure_parse(stage, *, public_headers=False):
    source = stage / "src"
    edit(source / "main.asm", f"ordinal_parse_stock_pages = {COMPACT_PACKET_PAGES}\n",
         f"ordinal_parse_stock_pages = {CALLABLE_PAGES}\n"
         f"ordinal_readyos_callable_parse_packets = {CALLABLE_PACKETS}\n"
         "ordinal_readyos_callable_parse = 1\n")
    reader = stage / "native-bounded-stock-read.asm"
    for suffix, prefix in (("packet_end", ">"), ("seal_low", ""), ("seal_high", "")):
        existing = ",".join(f"{prefix}ordinal_parse_{index}_{suffix}" for index in range(COMPACT_PACKET_PAGES))
        groups = ",".join(f"{prefix}ordinal_parse_{index}_{suffix}" for index in range(CALLABLE_PACKETS))
        edit(reader, existing + ",", groups + ",")
    configure(source, True, with_ord=True, public_headers=public_headers)


def public_gateway_block(stage, layout):
    # The stock-cache builder decodes all blocks on the host. Legacy
    # three-block runtime readers never mount an extension packet.
    if layout["hosted"] and not layout.get("stock_cache_enabled"):
        raise ValueError("Public ordinal Parse needs a stock cache and exclusive high veneer range")
    gateway = Path(__file__).resolve().with_name("ordinal-public-extension-gateway.asm")
    constants = {name: layout[name] for name in ("ordinal_compiler_scoped", "term", "last_error")}
    if layout["header_fixed_array_shapes"] + 16 != PUBLIC_GATE_RAM:
        raise ValueError("The public ordinal map gateway intersects fixed-array signatures")
    source = definitions(constants) + f"""* = ${PUBLIC_GATE_RAM:x}
!source "{gateway}"
!if * > $ff00 {{ !error "Public ordinal map gateway crosses high vectors" }}
"""
    raw, entries = assemble(stage.resolve(), "ordinal-public-map-gateway", source, environ.get("ACME", "acme"))
    if "ordinal_step_stock" in layout and entries["ordinal_map_term_operand"] != layout["ordinal_step_map_term_target"]:
        raise ValueError("Ordinal expression trampoline would patch the wrong Parse operand")
    wire = pack("<H", PUBLIC_GATE_RAM) + pack_block(raw)
    if unpack_stream_block(wire, 2) != (raw, len(wire)):
        raise ValueError("The public ordinal map gateway changes during checked packing")
    return wire


def encode_region(address, data, *, blocks_left=None):
    offset = 0
    while offset < len(data):
        # The last block of a grouped packet can use its remaining wire bytes.
        final_group_block = blocks_left == 1
        end = len(data) if final_group_block else min(offset + 320, len(data))
        target = pack("<H", address + offset)
        wire = target + pack_block(data[offset:end])
        while len(wire) > 250 and not final_group_block:
            end -= 1
            wire = target + pack_block(data[offset:end])
        if unpack_stream_block(wire, 2) != (data[offset:end], len(wire)):
            raise ValueError("ReadyOS callable Parse page did not round trip")
        yield wire
        offset = end
        if blocks_left is not None:
            blocks_left -= 1


def readyos_packet(stage, layout):
    if not layout["hosted"] or layout["ordinal_parse_stock_pages"] != CALLABLE_PAGES:
        raise ValueError("ReadyOS callable Parse has the wrong bounded stock layout")
    regions, labels = assemble_callable_scope(
        stage, layout, environ.get("ACME", "acme"),
        public_headers=bool(layout.get("ordinal_public_headers")),
    )
    build_loop_helpers(stage, layout, labels, environ.get("ACME", "acme"))
    dispatch, sites, private, caller = regions
    gateway = public_gateway_block(stage, layout) if layout.get("ordinal_public_parse_extension_enabled") else b""
    loop = (stage / "ordinal-loop-worker.bin").stat().st_size
    site_end = sites[0] + len(sites[1])
    if not layout["ordinal_loop_ram"] + loop <= sites[0] < site_end <= layout["ordinal_emit_suffix_ram"]:
        raise ValueError("ReadyOS callable sites cross the counted-loop worker or Emit suffix")
    if any(name in layout for name in
           ("ordinal_local_variables", "ordinal_public_nominal_actual", "ordinal_public_names")):
        def single_block(address, image):
            return pack("<H", address) + pack_block(image)

        before_private = [single_block(*dispatch), single_block(*sites)]
        first_budget = 768 - 2 - sum(map(len, before_private)) - len(gateway)
        private_address, private_code = private
        first_end = min(512, len(private_code))
        first = single_block(private_address, private_code[:first_end])
        while len(first) > first_budget:
            first_end -= 1
            first = single_block(private_address, private_code[:first_end])
        rest = list(encode_region(private_address + first_end, private_code[first_end:]))
        caller_address, caller_code = caller
        split = CALLABLE_LIMIT - caller_address
        tail = single_block(CALLABLE_LIMIT, caller_code[split:])
        baseline = before_private + [first, *rest, tail]
        callable_blocks = list(encode_region(caller_address, caller_code[:split],
                                            blocks_left=BLOCKS_PER_PACKET))
    else:
        baseline = [block for address, data in regions[:-1] for block in encode_region(address, data)]
        callable_blocks = list(encode_region(*caller, blocks_left=BLOCKS_PER_PACKET))
    if len(baseline) != (CALLABLE_PACKETS - 1) * BLOCKS_PER_PACKET or len(callable_blocks) != BLOCKS_PER_PACKET:
        raise ValueError("ReadyOS callable Parse no longer fills the bounded three-block packets")
    blocks = baseline + callable_blocks
    groups = [blocks[index:index + BLOCKS_PER_PACKET] for index in range(0, len(blocks), BLOCKS_PER_PACKET)]
    if gateway:
        groups[0].append(gateway)
    packets = [checked_header(b"".join(group), 768, 0) for group in groups]
    stage_end = layout["bounded_compiler_stage"] + max(map(len, packets))
    if stage_end > layout["record_value_packet_end"] or any(rolling_sum(packet) != (0, 0) for packet in packets):
        raise ValueError("ReadyOS callable Parse packet exceeds its checked staging loan")
    stock = b"".join(packets)
    (stage / "ordinal-parse-stock.bin").write_bytes(stock)
    (stage / "ordinal-parse-dispatch.bin").write_bytes(dispatch[1])
    (stage / "ordinal-parse-worker.bin").write_bytes(private[1])
    (stage / "ordinal-parse-worker.sym").write_text(
        "".join(f"{name} = ${address:x}\n" for name, address in labels.items()))
    fields = "".join(
        f"ordinal_parse_{index}_packet_end = ${layout['bounded_compiler_stage']+len(page):04x}\n"
        f"ordinal_parse_{index}_seal_low = {page[-2]}\n"
        f"ordinal_parse_{index}_seal_high = {page[-1]}\n"
        for index, page in enumerate(packets)
    )
    print(f"ReadyOS callable Parse uses {len(caller[1])} decoded callable bytes and "
          f"{len(packets)} three-page checked packets.", flush=True)
    return stock, fields
