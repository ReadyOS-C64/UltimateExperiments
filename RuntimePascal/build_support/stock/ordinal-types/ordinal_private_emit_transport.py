"""Pack and install the optional private ordinal Pascal Generate capsule."""

from pathlib import Path
from shutil import copyfile
from struct import pack

from ordinal_callable_signed_emit import (
    GATE_SEED, assemble, build_signed_generate_loan, configure_signed_callable_emit, definitions, replace,
)
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
SOURCE_LOAN = 0x8500
STANDALONE_REU_PAGE = 0x0F
ASSET_PAGES = 2
READYOS_DRIVER_SEED = 0xD500
READYOS_DRIVER_BYTES = 0x80
READYOS_PARK_OFFSET = 0xF1
READYOS_SUFFIX_RAM = 0xD2A0
READYOS_SUFFIX_SIZE = 78
READYOS_GATEWAY_EMIT_SIZE = 58
READYOS_SUFFIX_HELPER_SIZE = 27
READYOS_SUFFIX_PARK = 0x80


def configure(stage, readyos, *, reu_page=None):
    """Enable the late checkout in a staged compiler."""
    pages = 1 if readyos else 2
    if reu_page is None:
        reu_page = STANDALONE_REU_PAGE
    if not readyos and not 0 <= reu_page <= 0x100 - pages:
        raise ValueError("Private Generate stock crosses the compiler REU bank")
    configure_signed_callable_emit(stage, {"emit_checked_ordinal_assignment_entry": SOURCE_LOAN})
    src = stage / "src"
    copyfile(HERE / "ordinal-private-emit-mount.asm", src / "ordinal-private-emit-mount.asm")
    main = src / "main.asm"
    if readyos:
        constants = "ordinal_emit_stock_ram = $d000\nordinal_emit_stock_pages = 1\n"
    else:
        constants = f"ordinal_emit_stock_reu_page = ${reu_page:02x}\n"
    replace(main, "!cpu 6510\n", constants + "!cpu 6510\n")
    replace(main, 'asm_macro_bridge:\n    !source "src/asmmacrobridge.asm"\n',
            'asm_macro_bridge:\n    !source "src/asmmacrobridge.asm"\n'
            '    !source "src/ordinal-private-emit-mount.asm"\n')
    emitter = src / "emitter.asm"
    if readyos:
        replace(emitter, "emit_canonical:\n    tsx\n    stx emit_sp\n",
                "emit_canonical:\n    jmp mount_private_ordinal_emit\n    nop\nordinal_generate_native_continue:\n")
        replace(main, "emit_packed_end = load_stage+$70\n", "emit_packed_end = load_stage+$80\n")
        configure_readyos_reader(stage / "native-bounded-stock-read.asm")
        with main.open("a") as source:
            source.write("""
!if ordinal_emit_stock_ram <> compact_ordinal_worker | ordinal_emit_stock_ram+$100 > ordinal_loop_ram {
    !error "ReadyOS private ordinal Generate packet must occupy the retired dispatcher"
}
""")
    else:
        replace(emitter, "emit_canonical:\n    jmp emit_with_saved_result\n",
                "emit_canonical:\n    jmp mount_private_ordinal_emit\n")


def configure_readyos_reader(reader):
    """Park the final checked Emit fragment in unused counted-loop RAM."""
    lines = reader.read_text().splitlines(keepends=True)
    fields = (
        ("ordinal_loop_packet_end", ">ordinal_emit_packet_end"),
        ("ordinal_loop_seal_low", "ordinal_emit_seal_low"),
        ("ordinal_loop_seal_high", "ordinal_emit_seal_high"),
    )
    for previous, field in fields:
        matches = [index for index, line in enumerate(lines) if previous in line and line.endswith(" }\n")]
        if len(matches) != 1:
            raise ValueError(f"ReadyOS checked ordinal packet table moved at {previous}")
        index = matches[0]
        lines[index] = lines[index][:-3] + f",{field} }}\n"
    reader.write_text("".join(lines))
    replace(reader, "    lda #>bounded_compiler_stage\n    jsr read_record_pages_at\n",
            "    lda #>bounded_compiler_stage\n    sta dma_c64+1\n    jsr read_record_pages_at\n")
    replace(reader, ".seal_index:\n    ldx #0\n", ".seal_index:\n    ldy #0\n")
    replace(reader, "    cmp .seal_low,x\n", "    cmp .seal_low,y\n")
    replace(reader, "    cmp .seal_high,x\n", "    cmp .seal_high,y\n")
    replace(reader, "    lda #>bounded_compiler_stage\n    sta dma_c64+1\n    lda .end_page,x\n    tax\n",
            "    ; Disk success leaves X at the exact last page of the transfer.\n")
    replace(reader, "    jmp unpack_bounded_compiler\n", f"""    ldx .seal_index+1
    cpx #.seal_low-.end_page-1
    bcc .decode
    jmp bounded_compiler_stage+${READYOS_PARK_OFFSET:02x}
.decode:
    jmp unpack_bounded_compiler
""")


def configure_readyos_suffix(stage):
    """Finalize the split after the native macro stock has fixed its gateway layout."""
    src = stage / "src"
    main = src / "main.asm"
    replace(main, "indexed_gateway_emit_bytes = 75\n", f"""indexed_gateway_emit_bytes = {READYOS_GATEWAY_EMIT_SIZE}
ordinal_emit_suffix_helper = indexed_gateway_loan_ram+indexed_gateway_emit_offset-{READYOS_SUFFIX_HELPER_SIZE}
ordinal_emit_suffix_ram = ${READYOS_SUFFIX_RAM:04x}
ordinal_emit_suffix_bytes = {READYOS_SUFFIX_SIZE}
ordinal_emit_suffix_stage = emit_packed_end-emit_tail_bytes-indexed_gateway_emit_bytes-ordinal_emit_suffix_bytes
""")
    with main.open("a") as source:
        source.write("""
!if ordinal_emit_suffix_ram+ordinal_emit_suffix_bytes <> for_step_lo {
    !error "Ordinal Emit suffix crosses the counted-loop scratch"
}
""")
    replace(src / "resident.asm",
            "    dey\n    bpl -\n    jmp read_dispatch_data\nmanaged_run_demands:",
            "    dey\n    bpl -\n    jmp ordinal_emit_suffix_helper\nmanaged_run_demands:")
    boot = stage / "tools" / "pack_boot.py"
    replace(boot, """            extra = len(indexed_emit_tail)
            if not 0 < length < len(tokens) - extra:
""", """            extra = len(indexed_emit_tail)
            suffix = symbols.get("ordinal_emit_suffix_bytes", 0)
            if not 0 < length < len(tokens) - extra - suffix:
""")
    replace(boot, "            tokens = tokens[:-length-extra]\n",
            """            if suffix:
                fragment = (Path(__file__).resolve().parents[1] / "ordinal-private-emit-suffix.bin").read_bytes()
                if len(fragment) != 256 or rolling_sum(fragment, 0) != (0, 0):
                    raise ValueError("ReadyOS ordinal Emit suffix is not a checked companion page")
                if fragment[:suffix] != tokens[-length-extra-suffix:-length-extra]:
                    raise ValueError("ReadyOS ordinal companion has a stale Emit suffix")
            tokens = tokens[:-length-extra-suffix]
""")


def readyos_gateway_padding(folder, layout, wire, acme="acme"):
    """Install the suffix copy in the checked indexed gateway's pad."""
    start = layout["ordinal_emit_suffix_helper"]
    offset = start - layout["indexed_gateway_loan_ram"]
    names = ("read_dispatch_data", "ordinal_emit_suffix_stage",
             "ordinal_emit_suffix_ram", "ordinal_emit_suffix_bytes")
    source = definitions({name: layout[name] for name in names})
    code, _ = assemble(folder, "ordinal-private-emit-readyos-suffix",
                       source + f'* = ${start:04x}\n!source "{HERE / "ordinal-private-emit-readyos-suffix.asm"}"\n',
                       acme)
    if len(wire) > offset or offset + len(code) != layout["indexed_gateway_emit_offset"]:
        raise ValueError("Ordinal Emit suffix helper crosses the checked indexed gateway")
    return wire.ljust(offset, b"\0") + code


def verify_initializer_prologue(image, layout):
    address = layout["seed_emitter"] + layout["append_array_initial"] - layout["window"]
    offset = 2 + address - int.from_bytes(image[:2], "little")
    expected = b"\xad" + pack("<H", layout["array_image_length"])
    if offset < 2 or image[offset:offset + len(expected)] != expected:
        raise ValueError("Installed Native Emit initializer prologue differs from the ordinal footer")


def build_native_emit_stock(folder, layout, acme="acme"):
    """Return checked native decoder input for the staged host."""
    hosted = bool(layout["hosted"])
    driver_address, driver, _, worker, entries, _, _ = build_signed_generate_loan(
        folder, layout, SOURCE_LOAN, acme, callables=False, private_store=True, footer=True,
        check_footer=not hosted, only_status=hosted,
    )
    if entries["emit_checked_ordinal_assignment_entry"] != SOURCE_LOAN:
        raise ValueError("Checked assignment entry moved away from the signed Emit JSR")
    if layout["object"] & 255 or layout["object_extension"] != layout["object"] + 256:
        raise ValueError("Private Generate stock requires the original two candidate code pages")
    if hosted:
        verify_initializer_prologue((folder / "app.raw.prg").read_bytes(), layout)
        if len(driver) > READYOS_DRIVER_BYTES or driver_address + READYOS_DRIVER_BYTES > layout["branch_mode"]:
            raise ValueError("ReadyOS private Generate driver crosses Pascal branch rows")
        payload = worker.ljust(READYOS_DRIVER_SEED - GATE_SEED, b"\0") + driver.ljust(READYOS_DRIVER_BYTES, b"\0")
        wire = pack("<H", GATE_SEED) + pack_block(payload)
        packed_bytes = len(wire)
        stock = checked_header(wire, 256, 0)
        matches = unpack_stream_block(stock, 2) == (payload, packed_bytes)
    else:
        wire = pack("<H", driver_address) + pack_block(driver) + pack("<H", GATE_SEED) + pack_block(worker)
        stock = checked_header(wire, 512, 0)
        first, end = unpack_stream_block(stock, 2)
        target = int.from_bytes(stock[end:end+2], "little")
        second, end = unpack_stream_block(stock, end + 2)
        matches = (first, target, second, end) == (driver, GATE_SEED, worker, len(wire))
    if not matches or rolling_sum(stock) != (0, 0):
        raise ValueError("Private Generate stock changes during checked packing")
    (folder / "ordinal-private-emit-stock.bin").write_bytes(stock)
    print(f"Private ordinal Generate stock uses {len(wire) + 2} checked bytes in {len(stock) // 256} page(s).",
          flush=True)
    return stock


def readyos_packet(folder, layout, acme="acme"):
    stock = readyos_suffix_packet(folder, layout, acme)
    if layout["bounded_compiler_stage"] + len(stock) > layout["record_value_packet_end"]:
        raise ValueError("ReadyOS private Generate exceeds the checked compiler staging loan")
    fields = (f"ordinal_emit_packet_end = ${layout['bounded_compiler_stage'] + len(stock):04x}\n"
              f"ordinal_emit_seal_low = {stock[-2]}\n"
              f"ordinal_emit_seal_high = {stock[-1]}\n")
    return stock, fields


def readyos_suffix_packet(folder, layout, acme):
    """Read the exact overflow fragment from the same encoded Emit stream."""
    raw = (folder / "app.raw.prg").read_bytes()
    origin = int.from_bytes(raw[:2], "little") - 2
    emitter = raw[layout["seed_emitter"] - origin:layout["end_emitter"] - origin]
    encoded = pack_block(emitter)
    following = layout["indexed_gateway_emit_bytes"] + layout["emit_tail_bytes"]
    length = layout["ordinal_emit_suffix_bytes"]
    fragment = encoded[-following - length:-following]
    if len(fragment) != length or length > READYOS_SUFFIX_PARK:
        raise ValueError("ReadyOS private Generate suffix crosses its checked parking code")
    stock = seal_readyos_suffix(folder, layout, fragment, acme)
    (folder / "ordinal-private-emit-suffix.bin").write_bytes(stock)
    return stock


def seal_readyos_suffix(folder, layout, fragment, acme):
    stage = layout["bounded_compiler_stage"]
    names = ("bounded_compiler_stage", "ordinal_emit_suffix_ram", "ordinal_emit_suffix_bytes")
    bindings = {name: layout[name] for name in names}
    if len(fragment) != bindings["ordinal_emit_suffix_bytes"]:
        raise ValueError("ReadyOS private Generate suffix changed length")
    park, _ = assemble(folder, "ordinal-private-emit-readyos-park", definitions(bindings)
                       + f'* = ${stage + READYOS_SUFFIX_PARK:04x}\n'
                       + f'!source "{HERE / "ordinal-private-emit-readyos-park.asm"}"\n', acme)
    body = fragment.ljust(READYOS_SUFFIX_PARK, b"\0") + park
    if len(body) > READYOS_PARK_OFFSET:
        raise ValueError("ReadyOS private Generate parking code crosses its entry")
    wire = body.ljust(READYOS_PARK_OFFSET, b"\0") + b"\x4c" + pack("<H", stage + READYOS_SUFFIX_PARK)
    stock = checked_header(wire, 256, 0)
    if rolling_sum(stock) != (0, 0):
        raise ValueError("ReadyOS private Generate suffix failed checked packing")
    return stock
