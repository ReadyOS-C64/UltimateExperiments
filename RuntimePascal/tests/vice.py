"""Exercise the actual 6510 compiler, linker and REU transfers in VICE."""
import os
from random import Random
import re
import struct
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRG = ROOT / "build/runtimepascal.prg"
STANDALONE_TEST_ENTRY = 0xC600
STANDALONE_TEST_BODY = 0x0C00
LONG_TEST_BODY = 0x0820  # After the BASIC launcher and fixture status/scratch bytes.
# Native fixtures borrow the idle snapshot area of bank one. The app's
# standalone compiler extent and the ReadyOS control records use bank zero.
FIXTURE_REU = 0x10000
TERM_CAPACITY = 176

# Native standalone tests run below BASIC ROM with I/O and KERNAL enabled.
standalone_harness = f"""
    * = ${STANDALONE_TEST_ENTRY:04x}
    cld
    lda $01
    and #$fe
    sta $01
    jmp test_body
fixture_assert_failed:
    sta $0810
    jmp done
!zone fixture_copy
fixture_copy:
    tsx
    lda $0101,x
    sta .read+1
    clc
    adc #7
    sta $0101,x
    lda $0102,x
    sta .read+2
    adc #0
    sta $0102,x
    lda #0
    sta dma_c64
    ldy #1
    jsr .param
    sta dma_c64+1
    jsr .param
    sta dma_reu
    jsr .param
    sta dma_reu+1
    jsr .param
    sta dma_reu+2
    jsr .param
    sta dma_len
    jsr .param
    sta dma_len+1
    jsr .param
    jmp dma
.param:
.read:
    lda $ffff,y
    iny
    rts
test_data_high:
    * = test_body_ram
test_body:
"""

fixture_dma_macro = """
    !macro fixture_dma .cpu, .reu, .size, .command {
        !if <.cpu { !error "fixture DMA destination must be page aligned" }
        jsr fixture_copy
        !byte >.cpu
        !word .reu & $ffff
        !byte .reu >> 16
        !word .size
        !byte .command
    }
"""


def unit(name, expression, export="Value"):
    return f"""unit {name};
interface function {export}: byte;
implementation function {export}: byte;
begin {export} := {expression} end;
end.
"""


def execute(tmp, body, reu, image=PRG, *, entry=0xc900, fixtures=b"",
            split_workflow=False, reu_kib=128, capture=None, cycle_limit=7_000_000,
            fixture_reu=FIXTURE_REU):
    asm, prg, symbols, monitor, result = (tmp / name for name in
                                         ("test.asm", "test.prg", "test.sym", "test.mon", "result"))
    def assemble():
        asm.write_text("\n".join(line.lstrip() for line in body.splitlines()))
        subprocess.run([os.environ.get("ACME", "acme"), "-f", "cbm", "-l", str(symbols),
                        "-o", str(prg), str(asm)], cwd=ROOT, check=True)
        return dict(re.findall(r"\b(\w+)\s*=\s*\$(\w+)", symbols.read_text()))

    addresses = assemble()
    low_end = int(addresses["done"], 16) + 3
    if split_workflow and low_end > 0x1000:
        # Continue above the trampoline before reaching the application.
        cut = 0x1000 - 3
        label = max((name for name, addr in addresses.items()
                     if name.startswith("test_check_") and int(addr, 16) <= cut),
                    key=lambda name: int(addresses[name], 16))
        body = body.replace(f"{label}:", f"jmp {label}\ntest_low_end:\n* = test_data_high\n{label}:", 1)
        addresses = assemble()
        low_end = int(addresses["test_low_end"], 16)
        assert int(addresses["done"], 16) + 3 <= int(addresses.get("app_high_ram", "d000"), 16)
    code_load = f'load "{prg}" 0\n'
    if split_workflow:
        # Load the two segments separately so the assembler's gap does
        # not overwrite Runtime Pascal between the test addresses.
        program = prg.read_bytes()
        base = int.from_bytes(program[:2], "little")
        assert base == int(addresses.get("test_body_ram", f"{STANDALONE_TEST_BODY:x}"), 16)
        low, high = tmp / "test-low.prg", tmp / "test-high.prg"
        low.write_bytes(program[:2 + low_end - base])
        high.write_bytes(STANDALONE_TEST_ENTRY.to_bytes(2, "little") +
                         program[2 + STANDALONE_TEST_ENTRY - base:])
        code_load = f'load "{low}" 0\nload "{high}" 0\n'
    done = addresses["done"]
    result.unlink(missing_ok=True)
    reu_image = []
    if fixtures:
        assert reu and fixture_reu + len(fixtures) <= reu_kib * 1024
        payload = tmp / "fixtures.reu"
        contents = bytearray(reu_kib * 1024)
        contents[fixture_reu:fixture_reu + len(fixtures)] = fixtures
        payload.write_bytes(contents)
        reu_image = ["-reuimage", str(payload), "+reuimagerw"]
    monitor.write_text(f'load "{image}" 0\n{code_load}'
                       f'break {done}\ng {entry:04x}\n'
                       f'bsave "{result}" 0 0810 0812\n'
                       + (f'bsave "{capture}" 0 4100 cfff\n' if capture else "") + "quit\n")
    process = subprocess.run(
        [os.environ.get("VICE", "x64sc"), "-default", "-console", "-warp",
         "+sound", "-initbreak", "ready", "-moncommands", str(monitor),
         "-limitcycles", str(cycle_limit), *(["-reu", "-reusize", str(reu_kib)] if reu else ["+reu"]),
         *reu_image],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25, text=True,
    )
    if process.returncode or not result.exists():
        raise AssertionError(process.stdout)
    return result.read_bytes()


def packed_boot_workflow(tmp, hosted=False):
    from bootstrap_codec import pack_boot_block
    from phase_codec import BitWriter, unpack_stream_block

    capture = tmp / "boot-memory"
    image = ROOT / ("build/runtimepascal-readyos.prg" if hosted else "build/runtimepascal.prg")
    raw = image.with_suffix(".raw.prg").read_bytes()
    symbols = {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", image.with_suffix(".sym").read_text())}
    origin = int.from_bytes(raw[:2], "little") - 2

    # Fill the cold launch area up to unpacking RAM. The final data
    # block writes to unused array RAM, with any spare bytes after EOF.
    padded = tmp / "boot-at-limit.prg"
    packed = image.read_bytes()

    def table_word(field, index):
        low = symbols[f"{field}_lo"] + index - origin
        high = symbols[f"{field}_hi"] + index - origin
        return packed[low] | packed[high] << 8

    disk_index = symbols["phase_disk"]
    disk_offset = table_word("overlay_offsets", disk_index)
    disk_length = table_word("overlay_sizes", disk_index)
    asm_start = table_word("boot_seed_source", 2) - origin
    disk_start = asm_start + symbols["asm_encoder_token_bytes"]
    asm_tokens = packed[asm_start:disk_start]
    disk_tokens = packed[disk_start:disk_start + disk_length]
    assert disk_offset == symbols["disk_seed_reu"]
    assert disk_offset == (symbols["asm_encoder_reu"] + len(asm_tokens)) & 0xffff
    assert table_word("boot_seed_length", 2) == len(asm_tokens) + len(disk_tokens)
    assert 0 < disk_length <= symbols["disk_seed_capacity"]
    layout_start = table_word("boot_seed_source", 3) - origin
    layout_length = table_word("boot_seed_length", 3)
    assert layout_start == disk_start + disk_length
    layout_tokens = packed[layout_start:layout_start + layout_length]
    assert 0 < layout_length <= symbols["asm_layout_token_bytes"]
    abi_start = table_word("boot_seed_source", 4) - origin
    abi_length = table_word("boot_seed_length", 4)
    assert abi_start == layout_start + layout_length
    abi_tokens = packed[abi_start:abi_start + abi_length]
    assert 0 < abi_length <= symbols["asm_abi_token_bytes"]
    owned_start = table_word("boot_seed_source", 5) - origin
    owned_length = table_word("boot_seed_length", 5)
    assert owned_start == abi_start + abi_length
    owned_tokens = packed[owned_start:owned_start + owned_length]
    assert 0 < owned_length <= symbols["asm_owned_token_bytes"]

    pointer_start = table_word("boot_seed_source", 6) - origin
    pointer_length = table_word("boot_seed_length", 6)
    assert pointer_start == owned_start + owned_length
    pointer_tokens = packed[pointer_start:pointer_start + pointer_length]
    assert pointer_length == symbols["asm_pointer_size"] <= 256
    record_start = table_word("boot_seed_source", 7) - origin
    record_length = table_word("boot_seed_length", 7)
    assert record_start == pointer_start + pointer_length
    assert record_length == symbols["asm_record_size"] <= 256
    record_seed = packed[record_start:record_start + record_length]
    header_start = table_word("boot_seed_source", 8) - origin
    header_length = table_word("boot_seed_length", 8)
    assert header_start == record_start + record_length
    assert header_length == symbols["asm_header_token_bytes"]
    header_seed = packed[header_start:header_start + header_length]
    macro_start = table_word("boot_seed_source", 9) - origin
    macro_length = table_word("boot_seed_length", 9)
    assert macro_start == header_start + header_length
    assert 0 < macro_length <= symbols["asm_macro_token_bytes"]
    macro_tokens = packed[macro_start:macro_start + macro_length]
    macro_map_start = table_word("boot_seed_source", 10) - origin
    macro_map_length = table_word("boot_seed_length", 10)
    assert macro_map_start == macro_start + macro_length
    assert 0 < macro_map_length <= symbols["asm_macro_map_token_bytes"]
    macro_map_tokens = packed[macro_map_start:macro_map_start + macro_map_length]
    validate_start = table_word("boot_seed_source", 11) - origin
    validate_length = table_word("boot_seed_length", 11)
    assert validate_start == macro_map_start + macro_map_length
    assert validate_length == symbols["asm_validate_token_bytes"]
    validate_tokens = packed[validate_start:validate_start + validate_length]
    control_start = table_word("boot_seed_source", 12) - origin
    control_length = table_word("boot_seed_length", 12)
    assert control_start == validate_start + validate_length
    assert control_length == symbols["asm_macro_control_size"] <= symbols["asm_macro_control_pages"] * 256
    control_reference = symbols["seed_asm_macro_control"] - origin
    control_seed = raw[control_reference:control_reference + control_length]
    tool_names = ("asm_abi_reu", "asm_owned_reu", "asm_pointer_reu", "asm_record_reu",
                  "asm_header_reu", "asm_macro_reu", "asm_macro_map_seed_reu",
                  "asm_validate_reu", "asm_macro_control_reu")
    tool_offsets = tuple(start - asm_start for start in
                         (abi_start, owned_start, pointer_start, record_start, header_start,
                          macro_start, macro_map_start, validate_start, control_start))
    tool_lengths = (abi_length, owned_length, pointer_length, record_length, header_length,
                    macro_length, macro_map_length, validate_length, control_length)

    limit = symbols["boot_stage"]
    # The macro seed still lives in the upper array arena until DMA.
    control_end = symbols["array_upper_ram"] + symbols["asm_macro_control_size"]
    padding_target = (control_end + 0x1f) & ~0x1f
    witness_address = 0xb4f0
    reset_address = 0xb7f4
    records = list(struct.iter_unpack("<HHH", raw[symbols["boot_manifest"] - origin:]))
    # The fixture extends the real stream. Keep its extra compressed block
    # below any cold output that the boot packer placed beyond the real EOF.
    eof = origin + len(packed) - 2
    padding_limit = min([limit] + [target for target, _, _ in records[1:] if target >= eof])
    remaining = padding_limit - origin - len(packed)
    capacity = min(remaining, 0xb000 - padding_target)
    data = Random(6510).randbytes(capacity)
    padding = b""
    padding_end = eof
    while capacity:
        candidate = data[:capacity]
        block = padding_target.to_bytes(2, "little") + pack_boot_block(candidate)
        extra = remaining - len(block)
        if extra >= 0:
            padding = candidate
            padding_end = eof + len(block)
            packed = (packed[:-2] + block).ljust(limit - origin, b"\0")
            break
        capacity += extra
    assert origin + len(packed) <= limit
    assert padding_end > 0xa800, "Fixture must read past the former cold launch limit"
    padded.write_bytes(packed)
    helper_base = symbols["compiler_key_ram"]
    helper_length = symbols["end_compiler_keys"] - symbols["seed_compiler_keys"]
    helper_witness = 0x9900
    assert helper_witness + helper_length <= symbols["array_gate_ram"]
    # One full page of literals, one full page copied at distance 256,
    # followed by a single-byte copy and a full-page repeat at that distance.
    witness = BitWriter()
    witness.length(256)
    witness.data.extend(bytes(range(256)))
    for length in (255, 256):
        witness.bit(1)
        witness.length(2)
        witness.data.append(254)
        witness.length(length, len(witness.data) - 1)
    witness.bit(0)
    witness.length(1)
    witness.data.append(1)
    witness.bit(0)
    witness.length(256)
    witness.bit(1)
    witness.length(256)
    reset_witness = BitWriter()
    reset_witness.length(1)
    reset_witness.data.append(0x51)
    reset_witness.bit(0)
    reset_witness.length(11)
    reset_witness.bit(1)
    reset_witness.length(256)
    compact_witness = (struct.pack("<H", witness_address) + witness.data
                       + struct.pack("<H", reset_address) + reset_witness.data)
    # Capturing the packed REU phase bytes at $4100 overwrites these
    # cold-installed helpers, so record their original bytes first.
    helper_overlap = max(0, max(*tool_lengths, layout_length, disk_length, len(asm_tokens))
                         - (symbols["parse_helpers_ram"] - symbols["source"]))
    assert helper_overlap <= 0x100
    capture_compiler_keys = []
    for offset in range(0, helper_length, 256):
        count = min(256, helper_length - offset)
        capture_compiler_keys.append(f"""
        ldy #0
    -   lda ${helper_base + offset:04x},y
        sta ${helper_witness + offset:04x},y
        iny
        cpy #{count & 255}
        bne -
        """)
    body = f"""
        !source "{image.with_suffix('.sym')}"
        * = $c600
        !if {int(hosted)} {{
            lda #1
            sta host_reu_bank
            lda #$b6
            sta host_reu_page
            lda #0
            sta $c83b
        }}
        lda $01
        sta port
        ldx #3
    -   txa
        sta ptr,x
        dex
        bpl -
        jsr seed_runtime
        lda $01
        eor port
        sta $0810
        ldx #3
    -   txa
        eor ptr,x
        ora $0810
        sta $0810
        dex
        bpl -
        lda $01
        and #$fe
        sta $01
        !if {helper_overlap} {{
            ldx #0
        -   lda parse_helpers_ram,x
            sta $0813,x
            inx
            cpx #{helper_overlap & 255}
            bne -
        }}
        ; Fetch the separate Disk and Assembler seeds. The references are in
        ; bank one before boot, outside both targets' backing extents.
        ldx #phase_disk
        jsr overlay_descriptor
        jsr compare_seed
        lda #<asm_encoder_reu
        sta dma_reu
        lda #>asm_encoder_reu
        clc
        adc host_reu_page
        sta dma_reu+1
        lda host_reu_bank
        sta dma_reu+2
        lda #<asm_encoder_token_bytes
        sta dma_len
        lda #>asm_encoder_token_bytes
        sta dma_len+1
        ldx #<({disk_length})
        ldy #>({disk_length})
        jsr fetch_seed
        lda #<asm_layout_reu
        sta dma_reu
        lda #>asm_layout_reu
        clc
        adc host_reu_page
        sta dma_reu+1
        lda #1
        sta dma_reu+2
        lda #<{layout_length}
        sta dma_len
        lda #>{layout_length}
        sta dma_len+1
        ldx #<({disk_length + len(asm_tokens)})
        ldy #>({disk_length + len(asm_tokens)})
        jsr fetch_seed
        jsr fetch_asm_tools
        jmp seeds_checked
    compare_seed:
        ldx #0
        ldy #0
    fetch_seed:
        lda #0
        sta dma_c64
        lda #>source
        sta dma_c64+1
        lda #$91
        jsr dma
        stx dma_reu
        sty dma_reu+1
        lda #1
        sta dma_reu+2
        lda #$93
        jsr dma
        lda $df00
        and #$20
        ora $0810
        sta $0810
        rts
    seeds_checked:
        !if {helper_overlap} {{
            ldx #0
        -   lda $0813,x
            sta parse_helpers_ram,x
            inx
            cpx #{helper_overlap & 255}
            bne -
        }}
        lda #<compact_witness
        sta ptr
        lda #>compact_witness
        sta ptr+1
        jsr unpack_block
        jsr unpack_block
        ldx #shell_help_descriptor
        jsr overlay_descriptor
        lda #<shell_help_packed_ram
        sta dma_c64
        lda #>shell_help_packed_ram
        sta dma_c64+1
        lda #$91
        jsr dma
        jsr unpack_staged_block
        ldx #shell_help_size-1
    help_copy:
        lda load_stage,x
        sta $7c00,x
        dex
        cpx #$ff
        bne help_copy
        {''.join(capture_compiler_keys)}
        !if {int(not hosted)} {{
            ; The parser helper capture overwrites the editor's boot staging.
            ldx #end_editor_installer-seed_editor_installer-1
        -   lda editor_seed_ram,x
            sta $b000,x
            dex
            cpx #$ff
            bne -
            lda #>edit_arena_reu
            jsr source_reu_setup
            inc dma_reu+2
            lda #$b1
            sta dma_c64+1
            lda #editor_arena_size
            sta dma_len
            lda #$91
            jsr dma

            lda #<(edit_cache_reu+editor_size)
            sta dma_reu
            lda #>(edit_cache_reu+editor_size)
            sta dma_reu+1
            lda #0
            sta dma_reu+2
            sta dma_c64
            sta dma_len+1
            lda #$7d
            sta dma_c64+1
            lda #end_edit_extension-seed_edit_extension
            sta dma_len
            lda #$91
            jsr dma
        }}
        lda #0
        sta $0811
        sta $0812
        lda host_reu_bank
        sta dma_reu+2
        ldx #0
    copy:
        lda #0
        sta dma_c64
        lda cpu_pages,x
        sta dma_c64+1
        lda offset_lo,x
        sta dma_reu
        lda offset_hi,x
        clc
        adc host_reu_page
        sta dma_reu+1
        lda lengths_lo,x
        sta dma_len
        lda lengths_hi,x
        sta dma_len+1
        lda #$91
        jsr dma
        inx
        cpx #{2 if hosted else 7}
        bne copy
    done: jmp done
    port: !byte 0
    cpu_pages: !byte $41,$66,$80,$70,$9b,$7a,$94
    offset_lo: !byte 0,<tail_seed_reu,<parser_helpers_reu,<parse_helpers_reu,<scanner_cache_reu,<lookup_cache_reu,<parse_flow_reu
    offset_hi: !byte 0,>tail_seed_reu,>parser_helpers_reu,>parse_helpers_reu,>scanner_cache_reu,>lookup_cache_reu,>parse_flow_reu
    lengths_lo: !byte <main_seed_size,<(end_tail_seed-seed_runner),<compiler_high_size,<parse_helpers_size,<parse_scanner_size,<parse_lookup_cache_size,<(high_run_end-app_high_ram)
    lengths_hi: !byte >main_seed_size,>(end_tail_seed-seed_runner),>compiler_high_size,>parse_helpers_size,>parse_scanner_size,>parse_lookup_cache_size,>(high_run_end-app_high_ram)
        !if * > $c834 {{ !error "bootstrap test overlaps ReadyOS control bytes" }}
        * = $c840
    fetch_asm_tools:
        ldx #0
    tool_next:
        lda tool_reu_lo,x
        sta dma_reu
        lda tool_reu_hi,x
        clc
        adc host_reu_page
        sta dma_reu+1
        lda #1
        sta dma_reu+2
        lda tool_length_lo,x
        sta dma_len
        lda tool_length_hi,x
        sta dma_len+1
        txa
        pha
        ldy tool_offset_hi,x
        lda tool_offset_lo,x
        tax
        jsr fetch_seed
        pla
        tax
        inx
        cpx #{len(tool_names)}
        bne tool_next
        rts
    tool_reu_lo: !byte {','.join('<'+item for item in tool_names)}
    tool_reu_hi: !byte {','.join('>'+item for item in tool_names)}
    tool_offset_lo: !byte {','.join('<'+str(item) for item in tool_offsets)}
    tool_offset_hi: !byte {','.join('>'+str(item) for item in tool_offsets)}
    tool_length_lo: !byte {','.join('<'+str(item) for item in tool_lengths)}
    tool_length_hi: !byte {','.join('>'+str(item) for item in tool_lengths)}
    compact_witness: !byte {','.join(map(str, compact_witness))}
        !if * > app_high_ram {{ !error "bootstrap test overlaps app high RAM" }}
    """
    seed_fixture = (disk_tokens + asm_tokens + layout_tokens + abi_tokens + owned_tokens
                    + pointer_tokens + record_seed + header_seed + macro_tokens + macro_map_tokens
                    + validate_tokens + control_seed)
    assert execute(tmp, body, reu=True, image=padded, entry=0xc600, capture=capture,
                   fixtures=seed_fixture) == bytes(3)
    memory = capture.read_bytes()
    padding_start = padding_target - 0x4100
    assert memory[padding_start:padding_start + len(padding)] == padding
    for address, expected in ((witness_address, bytes(range(256)) * 3 + b"\0\1"),
                              (reset_address, b"Q" * 12)):
        offset = address - 0x4100
        assert memory[offset:offset + len(expected)] == expected
    help_size = symbols["shell_help_size"]
    help_text = raw[symbols["shell_help"] - origin:symbols["end_shell_help"] - origin]
    assert memory[0x7c00-0x4100:0x7c00-0x4100+help_size] == help_text
    records[:2] = [(address, start, size) for address, (_, start, size) in zip((0x4100, 0x6600), records)]
    if not hosted:
        helper_ranges = {symbols["boot_high_stage"]: 0x8000, symbols["parse_helpers_ram"]: 0x7000}
        records.extend((helper_ranges[target], start, size) for target, start, size in records[:]
                       if target in helper_ranges)
        records.append((0x9b00, symbols["seed_parse_scanner"], symbols["parse_scanner_size"]))
        records.append((0x7a00, symbols["seed_parse_lookup"], symbols["parse_lookup_size"]))
        records.append((0x7b00, symbols["seed_record_init_helpers"], symbols["record_init_helpers_size"]))
        records.append((0x9400, symbols["seed_app_high"], symbols["high_run_end"] - symbols["app_high_ram"]))
    for target, start, size in records:
        if target == symbols["boot_upper_stage"] and start == symbols["seed_record_init_helpers"]:
            target = symbols["record_init_helpers_ram"]
        elif start == symbols["seed_array_gates"]:
            target = symbols["array_gate_ram"]
        elif start in {symbols[name] for name in (
            "seed_array_wide", "seed_array_image", "seed_array_reference", "seed_for_parser"
        )}:
            target += symbols["for_parser_ram"] - symbols["boot_mid_stage"]
        if start in {symbols[name] for name in (
            "seed_compiler_high", "seed_borrowed_pointer", "seed_array_code"
        )} and symbols["boot_high_stage"] <= target < symbols["parse_lookup_ram"]:
            target += symbols["compiler_high_ram"] - symbols["boot_high_stage"]
        if target == helper_base:
            target = helper_witness
        if not hosted:
            target = {
                symbols["seed_edit_extension"]: 0x7d00,
                symbols["seed_editor_installer"]: 0xb000,
                symbols["seed_editor_arena"]: 0xb100,
            }.get(start, target)
        offset = target - 0x4100
        if target == 0x4100:
            phase_end = 0
            main_seed = memory[:symbols["main_seed_size"]]
            decoded = bytearray()
            for phase in ("edit", "parse", "emit", "disk", "scanner"):
                scanner = phase == "scanner"
                index = symbols["parse_scanner_descriptor" if scanner else f"phase_{phase}"]
                start_offset = table_word("overlay_offsets", index)
                length = table_word("overlay_sizes", index)
                if scanner:
                    table_offset = symbols["asm_opcode_reu"]
                    assert start_offset == table_offset + symbols["asm_opcode_token_bytes"]
                    assert int.from_bytes(header_seed[:2], "little") == symbols["branch_mode"]
                    header, cursor = unpack_stream_block(header_seed, 2)
                    assert len(header) == symbols["asm_header_size"]
                    assert int.from_bytes(header_seed[cursor:cursor + 2], "little") == symbols["asm_guard_ram"]
                    guard, cursor = unpack_stream_block(header_seed, cursor + 2)
                    assert len(guard) == symbols["asm_guard_size"]
                    assert not any(header_seed[cursor:-2])
                    low = high = symbols["asm_header_packed_ram"] & 255
                    for byte in header_seed:
                        low = (low + byte) & 255
                        high = (high + low) & 255
                    assert (low, high) == (0, 0)
                    decoded.extend(header)
                    guard = bytearray(guard)
                    for digit, table_name in enumerate(("asm_seed_sum_lo", "asm_seed_sum_hi")):
                        offset = symbols[table_name] - symbols["asm_guard_ram"]
                        for index, tokens in enumerate((main_seed[table_offset:start_offset], asm_tokens,
                                                        layout_tokens, abi_tokens, macro_tokens, macro_map_tokens,
                                                        validate_tokens, control_seed, owned_tokens,
                                                        pointer_tokens, record_seed)):
                            low = high = -len(tokens) & 255
                            for byte in tokens:
                                low = (low + byte) & 255
                                high = (high + low) & 255
                            assert guard[offset + index] == (low, high)[digit]
                            guard[offset + index] = 0
                    decoded.extend(guard)
                    assert int.from_bytes(validate_tokens[:2], "little") == symbols["asm_validate_ram"]
                    validation, cursor = unpack_stream_block(validate_tokens, 2)
                    assert len(validation) == symbols["asm_validate_size"]
                    assert not any(validate_tokens[cursor:])
                    decoded.extend(validation)
                    assert int.from_bytes(asm_tokens[:2], "little") == symbols["asm_encoder_ram"]
                    assembly, cursor = unpack_stream_block(asm_tokens, 2)
                    assert len(assembly) == symbols["asm_encoder_size"]
                    assert not any(asm_tokens[cursor:])
                    decoded.extend(assembly)
                    opcode = main_seed[table_offset:start_offset]
                    assert int.from_bytes(opcode[:2], "little") == symbols["asm_opcode_ram"]
                    table, cursor = unpack_stream_block(opcode, 2)
                    assert len(table) == symbols["asm_opcode_size"]
                    assert not any(opcode[cursor:])
                    decoded.extend(table)
                    assert int.from_bytes(layout_tokens[:2], "little") == symbols["asm_layout_ram"]
                    layout, cursor = unpack_stream_block(layout_tokens, 2)
                    assert len(layout) == symbols["asm_layout_size"]
                    assert not any(layout_tokens[cursor:])
                    decoded.extend(layout)
                    assert int.from_bytes(abi_tokens[:2], "little") == symbols["asm_abi_ram"]
                    abi, cursor = unpack_stream_block(abi_tokens, 2)
                    assert len(abi) == symbols["asm_abi_size"]
                    assert not any(abi_tokens[cursor:])
                    decoded.extend(abi)
                    assert int.from_bytes(owned_tokens[:2], "little") == symbols["asm_owned_ram"]
                    owned, cursor = unpack_stream_block(owned_tokens, 2)
                    assert len(owned) == symbols["asm_owned_size"]
                    assert not any(owned_tokens[cursor:])
                    decoded.extend(owned)
                    decoded.extend(pointer_tokens)
                    decoded.extend(record_seed)
                    for tokens, tool in ((macro_tokens, "asm_macro"), (macro_map_tokens, "asm_macro_map")):
                        assert int.from_bytes(tokens[:2], "little") == symbols[tool + "_ram"]
                        data, cursor = unpack_stream_block(tokens, 2)
                        assert len(data) == symbols[tool + "_size"]
                        assert not any(tokens[cursor:])
                        decoded.extend(data)
                else:
                    stage = table_word("overlay_staging", index)
                    assert stage >= symbols["window"] and stage + length == symbols[f"{phase}_packed_end"]
                if phase == "disk":
                    tokens = disk_tokens
                else:
                    if not scanner:
                        assert start_offset == phase_end
                    phase_end = start_offset + length
                    tokens = main_seed[start_offset:phase_end]
                destinations = ("parse_lookup_ram", "parse_scanner_ram") if phase == "scanner" else ("window",)
                cursor = 0
                blocks = []
                for dest in destinations:
                    assert int.from_bytes(tokens[cursor:cursor + 2], "little") == symbols[dest]
                    block, cursor = unpack_stream_block(tokens, cursor + 2)
                    blocks.append(block)
                if scanner:
                    assert not any(tokens[cursor:])
                else:
                    assert cursor == length
                # The raw assembler image lists the main scanner first.
                decoded.extend(b"".join(reversed(blocks)))
            help_start = symbols["shell_help_offset"]
            help_end = help_start + symbols["shell_help_token_bytes"]
            assert int.from_bytes(main_seed[help_start:help_start + 2], "little") == symbols["load_stage"]
            actual = decoded + main_seed[phase_end:help_start] + help_text + main_seed[help_end:]
        else:
            actual = memory[offset:offset + size]
        assert actual == raw[start - origin:start - origin + size], f"Cold image at ${target:04x} differs"
    target = "ReadyOS fallback" if hosted else "standalone"
    print(f"VICE {target} packed bootstrap: every CPU and REU image matches the assembler output")


def hosted_workflow(tmp, source):
    entries = ",".join(map(str, source.encode("ascii") + b"\0"))
    body = f"""
        !source "build/runtimepascal-readyos.sym"
        * = $c600               ; synthetic shim leaves the trampoline available
        jmp host_test_body
    physical: !byte 1
    bank_type: !byte 1
    text: !byte {entries}
        * = $0c00
    host_test_body:
        cld
        ; ReadyOS uses different logical and physical numbers. Token $c5
        ; also exercises carry into the map's next page.
        lda #$c5
        sta $c834
        lda #0
        sta $c83b
        sta $0810
        sta $0812
        ; Test monitors terminal control transfer without replacing its RAM.
        lda #$4c
        sta $c80c
        lda #<returned
        sta $c80d
        lda #>returned
        sta $c80e
        lda #1
        sta $0811
        jsr host_reu_claim
        bcs +
        jmp done
    +   lda #<physical
        sta dma_c64
        lda #>physical
        sta dma_c64+1
        lda #0
        sta dma_reu+2
        sta dma_len+1
        lda #1
        sta dma_len
        lda #5
        sta dma_reu
        lda #$b8
        sta dma_reu+1
        lda #$90
        jsr dma
        lda #2
        sta $0811
        jsr host_reu_claim       ; mapping exists, but isn't an app bank yet
        bcs +
        jmp done
    +   lda #<bank_type
        sta dma_c64
        lda #>bank_type
        sta dma_c64+1
        lda #$41
        sta dma_reu
        lda #$b6
        sta dma_reu+1
        lda #$90
        jsr dma
        ; Queue F7 so a real cold entry can start and return to our stub.
        lda #$88
        sta $0277
        lda #1
        sta $c6
        lda #3
        sta $0811
        jmp entry
    returned:
        lda $0811
        cmp #5
        bne +
        jmp resumed_ok
    +
        cmp #3
        beq cold_ok
        cmp #8
        bne +
        jmp parked_ok
    +   jmp done
    cold_ok:
        lda #4
        sta $0811
        lda resume_cookie
        sta $0810
        cmp #$a7
        beq +
        jmp done
    +
        lda host_reu_bank
        sta $0810
        cmp #1
        beq +
        jmp done
    +
        lda parser_helpers_bank
        sta $0810
        cmp #$ff                 ; no schema header or resource record in this fixture
        beq +
        jmp done
    +
        lda #phase_run
        sta active_overlay
        lda #0
        sta reload_slot
        lda #1
        sta pending_extension
        ldx #banked_run_flags-1
    -   sta execution_page_flags,x
        dex
        cpx #fixed_execution_pages-1
        bne -
        jsr allocate_execution_page
        sta $0810
        cmp #>parse_helpers_end  ; skip both parser helper regions
        beq +
        jmp done
    +   jsr park_library
        lda #$ff
        sta active_overlay
        ldy #0
    -   lda text,y
        sta source,y
        iny
        cmp #0
        bne -
        jsr build_current
        sta $0810
        bcc +
        jmp done
    +   lda #7
        sta $0811
        jsr run_current
        bcc +
        lda last_error
        sta $0812
        jmp done
    +   sta $0810
        cmp #10
        beq +
        jmp done
    +
        ; F6 parks A through the same shell used by the actual app.
        lda #$8b
        sta $0277
        lda #$88
        sta $0278
        lda #2
        sta $c6
        lda #8
        sta $0811
        jmp shell_poll
    parked_ok:
        lda module_pages
        bne done
        ; Exercise the warm path without bringing a second app into VICE.
        ldy #0
        lda #0
    -   !for page, 0, app_high_pages-1 {{
            sta app_high_ram+page*$100,y
        }}
        iny
        bne -
        lda #$00
        sta window
        lda #$88
        sta $0277
        lda #1
        sta $c6
        lda #5
        sta $0811
        jmp entry
    resumed_ok:
        lda #6
        sta $0811
        ldy #0
    -   !for page, 0, app_high_pages-1 {{
            lda app_high_ram+page*$100,y
            cmp host_high_stage+page*$100,y
            bne done
        }}
        iny
        bne -
        jsr build_current
        bcs done
        jsr run_current
        bcs done
        cmp #10
        bne done
        lda #0
        sta $0811
        sta $0810
    done: jmp done
    """
    actual = execute(tmp, body, reu=True, entry=0xc600, split_workflow=True,
                     image=ROOT / "build/runtimepascal-readyos.prg")
    assert actual == bytes(3), f"ReadyOS fixture stopped at stage {actual[1]}, value {actual[0]}, error {actual[2]}"
    print("VICE ReadyOS ABI fixture: invalid mappings, resident fallback and warm return passed")


def readyos_workspace_workflow(tmp):
    # Use two occupied app banks and leave physical bank 3 available. The
    # resource scan must pass its first page and preserve occupied records.
    body = """
        !source "build/runtimepascal-readyos.sym"
        * = $c900
        cld
        lda #7
        sta readyos_token
        lda #0
        sta readyos_control
        sta $0812
        lda #1
        sta $0811
        ldx #0
    seed:
        lda fixture_lo,x
        sta dma_c64
        lda fixture_hi,x
        sta dma_c64+1
        lda address_lo,x
        sta dma_reu
        lda address_hi,x
        sta dma_reu+1
        lda fixture_lengths,x
        sta dma_len
        lda #0
        sta dma_reu+2
        sta dma_len+1
        lda #$90
        jsr dma
        inx
        cpx #4
        bne seed
        jsr allocate_parser_bank
        sta $0810
        cmp #3
        beq +
        jmp done
    +   inc $0811
        ; No other available bank. A second request must keep the record.
        jsr allocate_parser_bank
        sta $0810
        cmp #$ff
        beq +
        jmp done
    +   inc $0811
        lda #<owned_record
        sta dma_c64
        lda #>owned_record
        sta dma_c64+1
        lda #16
        sta dma_len
        lda #0
        sta dma_reu
        lda #$c3
        sta dma_reu+1
        lda #$91
        jsr dma
        ldx #15
    compare:
        lda owned_record,x
        sta $0810
        cmp expected,x
        bne done
        dex
        bpl compare
        inc $0811
        ; Release the bank type and occupy all 64 resource records.
        lda #<(types+3)
        sta dma_c64
        lda #>(types+3)
        sta dma_c64+1
        lda #<(readyos_types+3)
        sta dma_reu
        lda #>(readyos_types+3)
        sta dma_reu+1
        lda #1
        sta dma_len
        lda #$90
        jsr dma
        lda #<readyos_resources
        sta dma_reu
        lda #>readyos_resources
        sta dma_reu+1
        lda #0
        sta dma_len
        lda #>(readyos_resource_count*readyos_resource_size)
        sta dma_len+1
        jsr dma_zero_reu
        jsr allocate_parser_bank
        sta $0810
        cmp #$ff
        bne done
        ; Read the type explicitly since the scan has reused load_stage.
        lda #<owned_record
        sta dma_c64
        lda #>owned_record
        sta dma_c64+1
        lda #<(readyos_types+3)
        sta dma_reu
        lda #>(readyos_types+3)
        sta dma_reu+1
        lda #$91
        jsr dma
        lda owned_record
        sta $0810
        bne done
        lda #0
        sta $0810
        sta $0811
    done: jmp done
    fixture_lo: !byte <header,<owner,<types,<records
    fixture_hi: !byte >header,>owner,>types,>records
    address_lo: !byte <readyos_header,7,<readyos_types,<readyos_resources
    address_hi: !byte >readyos_header,>readyos_token_apps,>readyos_types,>readyos_resources
    fixture_lengths: !byte 4,1,$ff,193
    header: !byte $52,$43,$42,$35
    owner: !byte 9
    types: !byte 2,1,1,0
        !fill 251,10
    records: !fill 192,9
        !byte $ff
    owned_record: !fill 16
    expected: !byte 9,0,6,3,0,0,$ff,$ff,1,$ff,0,0,$72,$70,$63,$63
    """
    actual = execute(tmp, body, reu=True, reu_kib=256,
                     image=ROOT / "build/runtimepascal-readyos.prg")
    assert actual == bytes(3), f"ReadyOS workspace allocation fixture failed: {actual.hex()}"
    print("VICE ReadyOS workspace allocation: record boundary and bank/resource exhaustion passed")


def parser_helper_workflow(tmp):
    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("radix")
        run(42)
        check("reuse both parser helper regions while the DLL is running", """
            lda #0
            sta compiler_high_ram
            sta compiler_high_ram+compiler_high_size-1
            sta parse_helpers_ram
            sta parse_helpers_ram+parse_helpers_size-1
            jsr run_current
            bcc +
            jmp done
        +   +assert_a 42
            lda compiler_high_ram
            ora compiler_high_ram+compiler_high_size-1
            ora parse_helpers_ram
            ora parse_helpers_ram+parse_helpers_size-1
            +assert_a 0
        """)
        build("replacement")
        run(43)

    unit_workflow(tmp, "parser helper overlay",
                  {"radix": unit("Hex", "$2a"), "replacement": unit("Hex", "$2b")},
                  scenario)


def parser_lookup_page_workflow(tmp):
    fixtures = {f"p{i}": unit(f"P{i}", str(i)) for i in range(7)}
    fixtures["edge"] = (
        "unit P7; interface function Value: word; implementation var n: word; "
        "function Value: word; begin n := n + 1; Value := n end; end."
    )
    fixtures["broken"] = fixtures["edge"].replace("n + 1", "n +")

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for i in range(7):
            build(f"p{i}")
        build("edge")
        check("restore the final four low DLLs over the compiler workspace", """
            ldx #7
        -   jsr park_slot
            dex
            cpx #3
            bne -
            !for slot, 4, 7 {
                ldx #slot
                jsr link_with_saved_zp
                bcc +
                jmp done
            +   lda module_pages+slot
                +assert_a (>module_ram)+slot
            }
        """)
        run(1, word=True)
        build("broken", 2)
        check("a failed Parse parks just the overlapping DLLs", """
            lda module_count
            +assert_a 8
            lda module_pages+3
            +assert_a (>var_names)-1
            lda module_pages+4
            +assert_a 0
            lda module_pages+5
            +assert_a 0
            lda module_pages+6
            +assert_a 0
            lda module_pages+7
            +assert_a 0
            lda parse_lookup_ram
            +assert_a $20
        """)
        check("a direct cache restore invalidates Parse before using the page", """
            ldx #7
            jsr link_with_saved_zp
            bcc +
            jmp done
        +   lda active_overlay
            +assert_a $ff
            lda module_pages+7
            +assert_a >var_names
            lda #phase_parse
            jsr overlay_load
            lda parse_lookup_ram
            +assert_a $20
            lda module_pages+7
            +assert_a 0
        """)
        select(7)
        run(2, word=True)

    unit_workflow(tmp, "Parse borrowing the low DLL workspace", fixtures, scenario)


def ninth_source_page_workflow(tmp):
    counter = unit("Counter", "Ticks").replace(
        "implementation ", "implementation var Ticks: byte = 7; ").replace(
        "begin Value", "begin Ticks := Ticks + 1; Value")
    array = unit("Init", "Items[0]").replace(
        "implementation ", "implementation var Items: array[1] of byte = (42); ")
    zero = unit("Fault", "1").replace(
        "implementation ", "implementation const Bad = 7 div (2 - 2); ")
    wrong = unit("Fault", "WordFn()").replace(
        "implementation ", "implementation function WordFn: word; external Counter.Value; ")
    late = " " * 2048
    fixtures = {f"p{i}": unit(f"P{i}", str(i)) for i in range(3)} | {
        "counter": counter,
        "array": (late + array).ljust(2303),
        "broken_array": late + array.replace("Items[0]", "Items["),
        "missing": late + unit("Fault", "Absent.Value()"),
        "wrong": late + wrong,
        "zero": late + zero,
        "wide": (ROOT / "examples/wide.pas").read_text(),
    }

    def scenario(check, build, run, select):
        initialize = "jsr runtime_init\nbcc +\njmp done\n+"
        check("initialize", initialize)
        for name in ("p0", "p1", "p2", "counter"):
            build(name)
        run(8)
        for name, code, token in (("missing", 4, "Absent"), ("wrong", 2, "WordFn()"),
                                  ("zero", 16, "(2 - 2)")):
            build(name, code)
            offset = fixtures[name].index(token)
            check(f"{name} reports its term on source page nine", f"""
                lda source_diagnostic
                +assert_a 1
                lda source_error_offset
                +assert_a <{offset}
                lda source_error_offset+1
                +assert_a >{offset}
                lda module_pages+3
                +assert_a >array_initial_work
            """)
        build("array")
        check("the initialized unit borrowed only the page it needed", """
            lda module_pages+2
            +assert_a (>array_initial_work)-1
            lda module_pages+3
            +assert_a 0
            lda source+source_cpu_limit
            +assert_a 0
        """)
        run(42)
        select(3)
        run(9)

        check("initialize for a live two-page allocation", initialize)
        build("p0")
        build("p1")
        check("occupy the upper fixed aperture to force a low pair", """
            lda #$ff
            ldx #fixed_execution_pages-1
        -   sta execution_page_flags,x
            dex
            cpx #single_execution_pages-1
            bne -
        """)
        build("wide")
        check("both page flags point to the pair starting below initializer RAM", """
            lda module_pages+2
            +assert_a (>array_initial_work)-1
            lda execution_page_flags+(>array_initial_work)-(>module_ram)
            +assert_a (>array_initial_work)-1
        """)
        build("broken_array", 2)
        check("the failed compile parked the whole pair and kept the live directory", """
            lda module_pages+2
            +assert_a 0
            lda execution_page_flags+(>array_initial_work)-(>module_ram)-1
            ora execution_page_flags+(>array_initial_work)-(>module_ram)
            +assert_a 0
            lda module_count
            +assert_a 3
        """)
        run(790, word=True)

    unit_workflow(tmp, "ninth source page and borrowed initializer RAM", fixtures, scenario)

    def bankless(check, build, run, select):
        check("start ReadyOS with the compiler helpers in CPU RAM", """
            lda #1
            sta host_reu_bank
            lda #$b6
            sta host_reu_page
            lda #0
            sta readyos_control
            jsr runtime_init
            bcc +
            jmp done
        +   lda parser_helpers_bank
            +assert_a $ff
        """)
        build("array")
        run(42)
        check("bankless editor rejects growth beyond CPU source RAM", """
            lda #>source_cpu_limit
            cmp source_limit_page
            beq +
            jmp done
        +   sta edit_length+1
            lda #<source_cpu_limit
            sta edit_length
            lda #phase_edit
            jsr overlay_load
            jsr can_grow_source
            bcs +
            jmp done
        +
        """)
        build("missing", 4)
        offset = fixtures["missing"].index("Absent")
        check("bankless import diagnostic includes the ninth source page", f"""
            lda source_error_offset
            +assert_a <{offset}
            lda source_error_offset+1
            +assert_a >{offset}
            lda source+source_cpu_limit
            +assert_a 0
        """)
        run(42)

    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ninth source page on bankless ReadyOS", fixtures, bankless, image=hosted)


def source_extension_workflow(tmp):
    plain = unit("Large", "9 div (2 + 1)")
    # Split the implementation keyword across two cached pages.
    large = (" " * (2558 - plain.index("implementation")) + plain).ljust(5375)
    broken = (" " * 5120 + unit("Large", "Absent.Value()")).ljust(5375)
    # The live array read and external call take the final six terms and two keys.
    calls = "+".join(["Absent.V()"] * 135 + ["1"] * (TERM_CAPACITY - 141))
    wide_init = (
        "unit Bounds; interface function Value: byte; implementation "
        "var pad: array[254] of byte; var data: array[3] of byte = (9,25,41); "
        f"function Ghost: byte; begin Ghost := {calls} end; "
        "function Value: byte; begin Value := data[2] + Provider.Value() end; end."
    )
    division = (("unit Large; interface function Value: byte; implementation const Bad = 9 div "
                 ).ljust(5201) + "0;").ljust(5375)
    mixed = (" \t\r\n" * 1024)[:4095]
    # Open and close the star comment across page edges. The brace comment
    # starts on the last byte of one page and ends on the last byte of another.
    star_comment = "(*" + ("*a" * 127) + "*)"
    brace_comment = "{" + ("()" * 127) + "*" + "}"
    commented = ((mixed + star_comment).ljust(4607) + brace_comment + plain).ljust(5375)
    open_star = (plain.ljust(5119) + "(*").ljust(5375, "*")
    open_brace = (plain.ljust(5119) + "{").ljust(5375, "x")
    short_open = plain.ljust(2303) + "{"
    fixtures = {"wide": (ROOT / "examples/wide.pas").read_text(),
                "large": large, "broken": broken, "division": division,
                "commented": commented, "open_star": open_star, "open_brace": open_brace,
                "short_open": short_open,
                "wide_init": wide_init.rjust(5375), "provider": unit("Provider", "37")}

    def scenario(check, build, run, select):
        def prepare(name):
            length = len(fixtures[name])
            check(f"prepare CPU source storage for {name}", f"""
                lda #phase_edit
                jsr overlay_load
                jsr park_source_pairs
                lda #<{length}
                sta edit_length
                lda #>{length}
                sta edit_length+1
            """)

        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("wide")
        check("mark the beginning and end of the arena loan", """
            lda #$68
            sta array_upper_ram+$ff
            lda #$37
            sta parse_source_arena+$bff
        """)
        prepare("large")
        build("large")
        check("Parse returned the aggregate bytes before publication", """
            lda source_parked
            +assert_a 1
            lda array_upper_ram+$ff
            +assert_a $68
            lda parse_source_arena+$bff
            +assert_a $37
        """)
        run(3)
        check("arrange for Wide to use the first source extension pair", """
            ldx #0
            jsr park_slot
            lda #$ff
            !for fixture_pair, fixed_execution_pages, run_window_flags_end-1 {
                sta execution_page_flags+fixture_pair
            }
        """)
        select(0)
        run(790, word=True)
        check("Edit restores the complete source and returns that pair to the text", """
            lda module_pages
            +assert_a >source_extension
            lda #phase_edit
            jsr overlay_load
            lda source_parked
            ora module_pages
            +assert_a 0
            lda source+2558
            +assert_a 'i'
            lda source+2560
            +assert_a 'p'
            lda source+source_limit-1
            +assert_a 32
            lda source+source_limit
            +assert_a 0
        """)
        prepare("broken")
        build("broken", 4)
        offset = broken.index("Absent")
        check("Emit preserves the offset of an unresolved import on page twenty-one", f"""
            lda source_error_offset
            +assert_a <{offset}
            lda source_error_offset+1
            +assert_a >{offset}
        """)
        prepare("division")
        build("division", 16)
        check("constant evaluation reports the divisor on page twenty-one", f"""
            lda error_at
            +assert_a <{division.index("0;")}
            lda error_at+1
            +assert_a >{division.index("0;")}
        """)
        select(1)
        run(3)
        prepare("commented")
        build("commented")
        run(3)
        for label in ("open_star", "open_brace"):
            prepare(label)
            build(label, 2)
            check("an open comment reports EOF on the final logical page", """
                lda error_at
                +assert_a <source_limit
                lda error_at+1
                +assert_a >source_limit
                lda array_upper_ram+$ff
                +assert_a $68
                lda parse_source_arena+$bff
                +assert_a $37
            """)
        prepare("short_open")
        build("short_open", 2)
        check("one extended source page borrows two CPU pages", """
            lda dma_len+1
            +assert_a 2
            lda error_at
            +assert_a <(source_cpu_limit+1)
            lda error_at+1
            +assert_a >(source_cpu_limit+1)
            lda array_upper_ram+$ff
            +assert_a $68
        """)
        run(3)
        build("provider")
        prepare("wide_init")
        build("wide_init")
        check("the final call key leaves both array initializer pages intact", """
            lda term_count
            +assert_a max_terms
            lda call_write+1
            +assert_a <overflow_call_end
            lda call_write+2
            +assert_a >overflow_call_end
            lda array_init_length
            +assert_a 3
            lda array_init_offset
            +assert_a $fe
            lda m_imports
            +assert_a 2
            jsr park_library
        """)
        run(78)

    unit_workflow(tmp, "5,375-byte source cache, diagnostics, and Run handoff",
                  fixtures, scenario, cycle_limit=7_250_000)


def paged_terms_workflow(tmp):
    source = (ROOT / "examples/termpage.pas").read_text()
    ones = "+1" * (TERM_CAPACITY - 1)
    full = "unit FullIR; interface function Value: word; implementation "
    full += " ".join(f"function P{i}: word; begin P{i} := 1{ones} end;" for i in range(7))
    full += f" function Value: word; begin Value := P6(){ones} end; end."
    local_init = (
        "unit LateInit; interface function Value: word; implementation "
        f"function First: word; begin First := 1{'+1' * 129} end; "
        f"function Second: word; var n: word = 1{'+1' * 69}; begin Second := n end; "
        "function Value: word; begin Value := First() + Second() end; end."
    )
    fixtures = {
        "earlier": unit("TermPage", "42").replace(": byte", ": word"),
        "paged": source,
        "too_many": source.replace("Second :=", "Second := " + "1+" * 8),
        "missing": source.replace("+ Count\nend;", "+ Missing.Read()\nend;"),
        "correction": source.replace("+ Count\nend;", "+ Count + 1\nend;"),
        "caller": unit("TermUse", "TermPage.Value() + 1").replace(": byte", ": word"),
        "local_init": local_init,
        "extended": full.rjust(5375),
    }

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize and verify the archive bank choice", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """ + (f"lda parser_helpers_bank\n+assert_a {2 if backed else 255}" if hosted else ""))
        build("earlier")
        if not backed:
            check("bankless buffer RAM can overwrite the unused retry code", "lda #2\nsta paged_parse")
        build("paged", 0 if backed else 3)
        if not backed:
            run(42, word=True)
            return

        check("Parse reused local indices and Emit widened the second routine's branch", """
            lda body_start
            ora body_start+1
            ora body_start+2
            ora term_paging
            +assert_a 0
            lda body_end+1
            +assert_a 130
            lda body_end+2
            +assert_a 169
            lda branch_mode
            +assert_a $80
            !ifdef parser_helpers_bank {
                archive_bank = $20000
                final_archive = archive_bank+body_archive_reu+7*body_archive_stride
            } else {
                archive_bank = 0
                final_archive = $10000+body_archive_bank1_reu+body_archive_stride
            }
            +fixture_dma $0500, archive_bank+body_archive_reu+body_archive_stride, 130, $91
            lda $0500+129
            +assert_a 1
        """)
        run(267, word=True)
        build("caller")
        check("a small compile leaves the archived terms intact", """
            +fixture_dma $0500, archive_bank+body_archive_reu+body_archive_stride, 130, $91
            lda $0500+129
            +assert_a 1
            lda term_count
            +assert_a 2
        """)
        run(268, word=True)
        build("too_many", 3)
        build("missing", 4)
        offset = fixtures["missing"].index("Missing")
        check("the archived import retains its source location", f"""
            lda source_error_offset
            +assert_a <{offset}
            lda source_error_offset+1
            +assert_a >{offset}
            lda term_paging
            +assert_a 0
            jsr park_library
        """)
        run(268, word=True)
        build("correction")
        select(1)
        run(269, word=True)
        build("local_init")
        run(200, word=True)
        check("prepare the extended source for a paged build", """
            lda #phase_edit
            jsr overlay_load
            jsr park_source_pairs
            lda #<source_limit
            sta edit_length
            lda #>source_limit
            sta edit_length+1
        """)
        build("extended")
        check("eight full routine archives and extended source coexist in REU", """
            lda source_parked
            +assert_a 1
            lda body_count
            +assert_a max_bodies
            ldx #max_bodies-1
        -   lda body_end,x
            +assert_a max_terms
            dex
            bpl -
            +fixture_dma $0500, final_archive, max_terms, $91
            lda $0500+max_terms-1
            +assert_a 1
        """)
        run(351, word=True)

    unit_workflow(tmp, "per-routine REU terms", fixtures, scenario, cycle_limit=13_000_000)
    readyos = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS compiler-bank terms", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=readyos,
                  reu_kib=256, cycle_limit=14_000_000)
    unit_workflow(tmp, "ReadyOS CPU-only term limit", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=readyos)


def paged_statements_workflow(tmp):
    source = (ROOT / "examples/stmtpage.pas").read_text()
    public_state = source.replace("StmtPage", "PubPage").replace(
        "implementation\nvar N: word = 2;", "var N: word = 2;\nimplementation")
    fixtures = {
        "earlier": unit("StmtPage", "19").replace(": byte", ": word"),
        "paged": source,
        "overflow": source.replace("procedure Spare;\nbegin\n", "procedure Spare;\nbegin\n  Exit;\n"),
        "changed": source.replace("var N: word = 2", "var N: word = 40"),
        "caller": unit("StmtUse", "StmtPage.Value() + 1").replace(": byte", ": word"),
        "high_page": source.replace("if N > 30 then begin", "while N < 21 do begin"),
        "public_state": public_state,
        "state_caller": unit("StateUse", "PubPage.Value() + Counter").replace(": byte", ": word").replace(
            "implementation ", "implementation var Counter: word; external PubPage.N; "),
        "dense": ("unit Dense; interface function Value: word; implementation var N: word; "
                  "procedure Spare; begin N := 1" + "+1" * (TERM_CAPACITY - 1)
                  + "; " + "Exit; " * 158 + "Exit end; "
                  "function Value: word; begin Value := 42 end; end."),
    }

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize the compiler workspace", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        build("earlier")
        build("paged", 0 if backed else 3)
        if not backed:
            run(19, word=True)
            return

        check("statement overflow with zero earlier terms archives both branch directions", """
            lda body_end+1
            ora body_stmts+1
            ora body_stmts+2
            ora body_stmts+3
            ora term_paging
            +assert_a 0
            lda body_stmt_end+1
            +assert_a max_statements
            lda body_stmt_end+2
            +assert_a 21
            lda body_stmt_end+3
            +assert_a 20
            lda body_end+2
            +assert_a 39
            lda body_end+3
            +assert_a 40
            !ifdef parser_helpers_bank {
                statement_bank = $20000
            } else {
                statement_bank = 0
            }
            +fixture_dma $0500, statement_bank+body_archive_reu+2*body_archive_stride+9*39+5*21, 21, $91
            lda $0500
            +assert_a $80
            lda $0500+19
            +assert_a $80
            +fixture_dma $0500, statement_bank+body_archive_reu+3*body_archive_stride+9*40+5*20, 20, $91
            lda $0500
            +assert_a $80
        """)
        run(43, word=True)
        build("caller")
        run(44, word=True)
        build("overflow", 3)
        check("the rejected replacement leaves an executable caller", "jsr park_library")
        run(44, word=True)
        build("changed")
        select(1)
        run(102, word=True)
        run(138, word=True)
        build("high_page")
        check("the paged fixup writes a long jump operand on the second code page", """
            lda m_relocs
            asl
            tay
        -   dey
            lda reloc_work,y
            cmp #rel_jump|rel_second_page
            beq +
            dey
            bne -
            jmp done
        +
        """)
        run(61, word=True)
        build("public_state")
        run(43, word=True)
        build("state_caller")
        run(63, word=True)
        check("mark the last byte of a full routine and its padding", """
            dense_tail = statement_bank+body_archive_reu+body_archive_stride+9*max_terms+6*max_statements-1
            lda #$a5
            sta $0500
            sta $0501
            +fixture_dma $0500, dense_tail, 2, $90
        """)
        build("dense")
        check("one routine fills both record tables and its archive still fits", """
            lda body_end+1
            +assert_a max_terms
            lda body_stmt_end+1
            +assert_a max_statements
            +fixture_dma $0500, dense_tail, 2, $91
            lda $0500
            +assert_a 0
            lda $0501
            +assert_a $a5
        """)
        run(42, word=True)

    unit_workflow(tmp, "per-routine REU statements and local branch fixups", fixtures, scenario,
                  cycle_limit=15_000_000)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS compiler-bank statements", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted,
                  reu_kib=256, cycle_limit=15_000_000)
    unit_workflow(tmp, "ReadyOS CPU-only statement limit", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted)


def expanded_terms_workflow(tmp):
    calls = " + ".join(["Absent.V()"] * 136 + ["1"] * (TERM_CAPACITY - 137))
    exported = unit("ManyKeys", "Provider.Value()").replace(
        "implementation ", f"implementation\nfunction Spare: byte; begin Spare := {calls} end;\n")
    fixtures = {
        "provider": unit("Provider", "37"),
        "other": unit("Other", "19"),
        "third": unit("Third", "23"),
        "full": exported,
        "over": exported.replace("Spare := ", "Spare := 1 + 1 + "),
        "reachable": (
            "unit Budget; interface function Value: word; implementation var n: word; "
            "function Twice(x: word): word; begin Twice := x * 2 end; "
            "function Value: word; begin n := "
            + " + ".join(["1"] * 49 + ["0"] * (TERM_CAPACITY - 160)) + "; "
            + "n := n + 1; " * 52
            + "Value := Twice(n div 3) mod 16 + 256 end; end."
        ),
        "late": (
            "unit Late; interface function Value: word; implementation var n,i: word; "
            "function Prefill: word; begin Prefill := " + "+".join(["1"] * 130) + " end; "
            "function Work(x: word): word; forward; "
            "function Value: word; begin n := Prefill(); if n <> 130 then n := 0; "
            "for i := 1 to 3 do n := n + 1; "
            "case n of 132,133: n := Work(n); else n := 0 end; Value := n end; "
            "function Work(x: word): word; begin Work := x * 2 end; end."
        ),
        "late_byte": (
            "unit LateByte; interface function Value: byte; implementation "
            "var data: array[1] of byte; var target: byte; var p: ^byte; "
            "function Prefill: word; begin Prefill := " + "+".join(["1"] * 128) + " end; "
            "function Value: byte; begin data[0] := 42; p := @target; "
            "p^ := data[0] + 1; Value := target end; end."
        ),
    }

    def scenario(check, build, run, select):
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #$b6
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        build("provider")
        build("other")
        build("third")
        check("small builds leave the three low DLL pages linked", """
            lda module_pages
            +assert_a >module_ram
            lda module_pages+1
            +assert_a (>module_ram)+1
            lda module_pages+2
            +assert_a (>module_ram)+2
        """)
        build("full")
        check("the final call key spills and unused calls stay unlinked", """
            lda term_count
            +assert_a max_terms
            lda call_write+1
            +assert_a <overflow_call_end
            lda call_write+2
            +assert_a >overflow_call_end
            lda module_pages
            ora module_pages+1
            ora module_pages+2
            +assert_a 0
            lda m_imports
            +assert_a 1
        """)
        run(37)
        build("over", 3)
        run(37)
        select(1)
        run(19)
        select(2)
        run(23)
        build("reachable")
        check("reachable terms above 80 include typed call arguments and products", """
            lda term_count
            +assert_a max_terms
        """)
        run(258, word=True)
        build("late")
        check("counted loop, case, and forward body use late indices", """
            lda body_start
            +assert_a 130
            lda body_start+2
            cmp #$80
            bcs +
            jmp done
        +
        """)
        run(266, word=True)
        build("late_byte")
        check("byte array and pointer writes use late argument endpoints", """
            lda body_start
            +assert_a 128
        """)
        run(43)

    unit_workflow(tmp, "176 terms with overflow call keys", fixtures, scenario)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "176 terms on bankless ReadyOS", fixtures, scenario,
                  image=hosted, cycle_limit=14_000_000)

    wide = {name: source for name, source in wide_tail_units().items() if name in ("w0", "w1", "w2", "w3")}
    wide["broken"] = wide["w3"].replace("Tail := 19 + W2.Tail()", "Tail :=")

    def upper_pair(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for slot in range(4):
            build(f"w{slot}")
        check("restore parked DLLs into all three compiler pairs", """
            ldx #1
        -   lda module_pages,x
            bne ++
            txa
            pha
            jsr link_with_saved_zp
            bcc +
            jmp done
        +   pla
            tax
        ++  inx
            cpx #4
            bne -
            lda execution_page_flags+single_execution_pages+1
            +assert_a >statement_workspace
            lda execution_page_flags+single_execution_pages+2
            +assert_a >term_workspace_ram
            lda execution_page_flags+single_execution_pages+3
            +assert_a >(term_workspace_ram+$200)
            lda #$65
            sta near_vars+2*state_width
        """)
        run(844, word=True)
        build("broken", 2)
        check("only DLLs overlapping the compiler workspace were parked", """
            lda module_pages
            +assert_a >extended_ram
            lda module_pages+1
            ora module_pages+2
            ora module_pages+3
            +assert_a 0
            lda module_count
            +assert_a 4
        """)
        run(844, word=True)
        check("restored provider still owns its mutable near state", """
            lda near_vars+2*state_width
            +assert_a $65
        """)

    unit_workflow(tmp, "borrowed upper compiler workspace and DLL restore", wide, upper_pair)


def statement_handoff_workflow(tmp):
    fixtures = {"flow": (ROOT / "examples/flow.pas").read_text()}

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("flow")
        check("Emit reads and preserves Parse's live statement targets", """
            lda #phase_parse
            jsr overlay_call
            bcc +
            jmp done
        +   ldx statement_count
        -   lda statement_target-1,x
            sta array_initial_work-1,x
            dex
            bne -
            lda #phase_emit
            jsr overlay_load
            jsr emit_canonical
            bcc +
            jmp done
        +   ldx statement_count
        -   lda statement_target-1,x
            cmp array_initial_work-1,x
            beq +
            jmp done
        +   dex
            bne -
            ldx #publish_source
            jsr link_with_saved_zp
            bcc +
            jmp done
        +
        """)
        run(12, word=True)

    unit_workflow(tmp, "shared CPU statement targets", fixtures, scenario)


def emit_buffer_isolation_workflow(tmp):
    fixtures = {
        "holder": unit("Holder", "Buf.Read(129)").replace(": byte", ": word"),
        "flow": (ROOT / "examples/flow.pas").read_text(),
        "wide": (ROOT / "examples/pageinit.pas").read_text().replace("unit PageInit;", "unit Flow;"),
        "failed_emit": (
            "unit Excess; interface function Value: byte; implementation "
            "var first: array[1] of byte = (1); padding: array[510] of byte; "
            "last: array[1] of byte = (1); "
            "function Value: byte; begin Value := last[0] end; end."
        ),
    }

    fixtures.update({f"p{i}": unit(f"P{i}", str(i)) for i in range(6)})

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("holder")
        run(0, word=True)
        check("seed the buffer bytes formerly used as compiler workspace", """
            lda #$34
            sta buffer_ram+$81
            lda #$12
            sta buffer_ram+$81+1
            lda #$a5
            sta buffer_ram+$81+9
            sta buffer_ram+$100
            lda #1
            sta buffer_dirty
        """)
        run(0x1234, word=True)
        for i in range(6):
            build(f"p{i}")
        build("flow")
        check("a full library retains the live buffer across a successful build", """
            lda buffer_ram+$81
            +assert_a $34
            lda buffer_ram+$81+1
            +assert_a $12
            lda buffer_ram+$81+9
            +assert_a $a5
            lda buffer_ram+$100
            +assert_a $a5
        """)
        run(12, word=True)
        build("wide")
        run(0xcaff, word=True)
        build("failed_emit", 3)
        check("an Emit abort preserves the buffer", """
            lda active_overlay
            +assert_a phase_emit
            lda buffer_ram+$81
            +assert_a $34
            lda buffer_ram+$81+1
            +assert_a $12
        """)
        select(0)
        run(0x1234, word=True)
        build("holder")
        run(0, word=True)

    unit_workflow(tmp, "Emit preserving a live DLL bulk buffer", fixtures, scenario)
    unit_workflow(tmp, "bankless Emit preserving a live DLL bulk buffer", fixtures, scenario,
                  image=ROOT / "build/runtimepascal-readyos.prg", cycle_limit=12_000_000)


def export_workflow(tmp):
    def provider(first="250", second="65535", *, append=False, changed_type=False):
        byte_type = "word" if changed_type else "byte"
        interface = f"function Small: {byte_type}; function Wide: word;"
        # Bodies deliberately use a different order from the interface.
        bodies = (f"function Wide: word; begin Wide := {second} end; "
                  f"function Small: {byte_type}; begin Small := {first} end;")
        if append:
            interface += " function Extra: word;"
            bodies += " function Extra: word; begin Extra := 987 end;"
        return f"unit Lib; interface {interface} implementation {bodies} end."

    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    def external(name, alias, target, expr, dtype="word"):
        body = word_unit(name, expr)
        return body.replace("implementation ", f"implementation function {alias}: {dtype}; "
                                                f"external {target}; ")

    fixtures = {
        "provider": provider(),
        "consumer": external("Calc", "Read", "LIB.WIDE", "Read() + 513 + Lib.Wide()"),
        "byte_use": unit("UseByte", "Lib.Small() + 10"),
        "replacement": provider("1+2+3", "50000 + 1000", append=True),
        "new_use": word_unit("NewUse", "Lib.Extra()"),
        "unpublished": word_unit("NewUse", "Lib.Phantom()"),
        "bad_signature": provider(append=True, changed_type=True),
        "bad_extern": external("Calc", "Read", "LIB.SMALL", "Read()"),
        "bad_alias_use": external("Calc", "Read", "LIB.WIDE", "Read()", dtype="byte"),
        "unused": external("Calc", "Read", "Absent.Wide", "65535 + 2"),
        "literal_overflow": word_unit("Calc", "65536"),
        "reorder": provider(append=True).replace(
            "function Small: byte; function Wide: word;",
            "function Wide: word; function Small: byte;", 1),
        "remove": provider(),
        "duplicate": provider().replace("function Wide: word;", "function sMaLL: byte;", 1),
        "missing_body": provider().replace("function Wide: word; begin Wide := 65535 end; ", ""),
        "long": word_unit("Long", "257").rjust(2047),
        "late_error": word_unit("Long", "257").rjust(700) + "trailing",
        "boundary_exports": (
            "unit Boundary; interface function First: word; function Second: word; "
            "function Third: word; function Fourth: word; implementation "
            "function First: word; begin First := 1 end; "
            "function Second: word; begin Second := 2 end; "
            "function Third: word; begin Third := 3 end; "
            "function Fourth: word; begin Fourth := 1024 end; end."
        ),
        "boundary_client": word_unit("Edge", "Boundary.Fourth()"),
    }
    fixtures["boundary_changed"] = fixtures["boundary_exports"].replace("Fourth", "Last")

    def scenario(check, build, run, select):
        def expect_export(name, export, reason, source_text):
            build(name, 4)
            offset = fixtures[name].index(source_text)
            check(f"{name} reports {export}", f"""
                lda link_error_reason
                +assert_a {reason}
                lda source_diagnostic
                +assert_a 1
                lda error_at
                +assert_a <{offset}
                lda error_at+1
                +assert_a >{offset}
                ldx #{len(export)}
            -   lda link_error_name,x
                cmp expected_{name},x
                beq +
                jmp done
            +   dex
                bpl -
                jmp ++
            expected_{name}: !text "{export}",0
            ++
            """)

        check("REU init handles stale directory and linker workspace bytes after seeding", """
            jsr seed_runtime
            inc standalone_seeded
            ldx #max_exports*registry_stride-1
            lda #$02
        -   sta module_exports,x
            dex
            bpl -
            lda #$ff
            ldx #pending_closure-runnable_closures
        -   sta runnable_closures,x
            dex
            bpl -
            ldx #execution_page_flags+execution_pages-link_error_name-1
        -   sta link_error_name,x
            dex
            bpl -
            ldx #module_deps+max_modules-module_names-1
        -   sta module_names,x
            dex
            bpl -
            jsr runtime_init
            bcc +
            jmp done
        +   lda link_error_name
            +assert_a 0
            ldx #execution_pages-1
        -   lda execution_page_flags,x
            +assert_a 0
            dex
            bpl -
            ldx #max_modules-1
        -   lda module_extensions,x
            ora module_compact_size,x
            ora module_deps,x
            ora module_pages,x
            beq +
            jmp done
        +   dex
            bpl -
            lda #$ff
            ldx #validation_work_end-resolved_lo-1
        -   sta resolved_lo,x
            dex
            bpl -
        """)
        build("provider")
        run(250)
        check("first publication wrote the export record before lazy Run", """
            lda module_exports
            +assert_a 's'
            lda module_exports+8
            +assert_a type_byte
            lda active_overlay
            +assert_a phase_run
        """)
        check("cache restore requires the exact published export count", """
            jsr park_library
            lda #1
            sta module_export_counts
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
            lda module_pages
            +assert_a 0
            lda #2
            sta module_export_counts
        """)
        run(250)
        build("consumer")
        run(511, word=True)
        check("alias and qualified import share one record", """
            lda m_imports
            +assert_a 1
            lda module_export_counts
            +assert_a 2
        """)
        build("byte_use")
        run(4)
        check("poison the registry after the two published exports", """
            lda #$ff
            sta module_exports+2*registry_stride
            sta module_exports+3*registry_stride
        """)
        build("replacement")
        run(6)
        check("append keeps the prefix and publishes the third export", """
            lda module_export_counts
            +assert_a 3
            lda module_exports+2*registry_stride
            +assert_a 'e'
            lda module_exports+3*registry_stride
            +assert_a $ff
        """)
        check("unpublished registry tail can contain a valid-looking name", """
            ldx #7
        -   lda phantom,x
            sta module_exports+3*registry_stride,x
            dex
            bpl -
            lda #type_word
            sta module_exports+3*registry_stride+8
            jmp +
        phantom: !text "phantom",0
        +
        """)
        build("unpublished", 4)
        check("unused registry records stay outside lookup", """
            lda link_error_reason
            +assert_a import_export_missing
        """)
        select(1)
        run(36977, word=True)
        check("park library", "jsr park_library")
        run(36977, word=True)
        select(2)
        run(16)
        build("new_use")
        run(987, word=True)
        expect_export("bad_signature", "LIB.SMALL", "export_signature_changed", "function Small")
        expect_export("reorder", "LIB.SMALL", "export_name_changed", "function Wide")
        expect_export("remove", "LIB.EXTRA", "export_removed", "implementation")
        for name, status in (("bad_extern", 4), ("bad_alias_use", 2),
                             ("literal_overflow", 3), ("duplicate", 2), ("missing_body", 2)):
            build(name, status)
        run(987, word=True)
        build("unused")
        run(1, word=True)
        check("unused extern omitted", "lda m_imports\n+assert_a 0")
        build("long")
        run(257, word=True)
        build("late_error", 2)
        check("diagnostic offset above 255", "lda error_at+1\n+assert_a 2")
        select(3)
        check("free slot three for the four-export unit", """
            jsr unload_current
            bcc +
            jmp done
        +
        """)
        fixtures["boundary_prefix"] = fixtures["boundary_exports"].replace(
            " function Fourth: word;", "", 1
        ).replace(" function Fourth: word; begin Fourth := 1024 end;", "")
        build("boundary_prefix")
        check("place the export records across a page boundary", """
            ldx current_slot
            jsr export_addresses
            ldy #3*registry_stride-1
        -   jsr read_registry
            sta $72f0,y
            dey
            bpl -
            lda #<$72f0
            sta registry_lo,x
            lda #>$72f0
            sta registry_hi,x
        """)
        build("boundary_exports")
        build("boundary_client")
        run(1024, word=True)
        expect_export("boundary_changed", "BOUNDARY.FOURTH", "export_name_changed", "function Last")
        check("release the library before binding the fourth export again", "jsr park_library")
        run(1024, word=True)
    unit_workflow(tmp, "typed DLLs and externs", fixtures, scenario)


def unit_workflow(tmp, label, fixtures, scenario, *, image=PRG, reu_kib=128,
                  cycle_limit=7_000_000):
    stages, code, offsets, payload = [], [], {}, bytearray()
    # The hosted bootstrap owns bank one's app snapshot, including its
    # packed tools. Backed tests can put their fixture texts after the
    # compiler bank so a full source never overlaps a bootstrap seed.
    hosted = image.name == "runtimepascal-readyos.prg"
    fixture_reu = 0x30000 if hosted and reu_kib >= 256 else FIXTURE_REU

    def check(label, asm):
        stages.append(label)
        code.extend([f"test_check_{len(stages)}:", f"lda #{len(stages)}", "sta $0811", asm])

    def build(name, status=0, *, parse_only=False):
        value = fixtures[name].encode("ascii") + b"\0"
        if name not in offsets:
            offsets[name] = fixture_reu + len(payload)
            payload.extend(value)
        prepare_parse = """
            lda #0
            sta last_error
            sta source_diagnostic
            sta error_at
            sta error_at+1
            lda #phase_parse
        """ if parse_only else ""
        check(f"{name} {'parse' if parse_only else 'build'} => {status}", f"""
            +fixture_dma source, {offsets[name]}, {len(value)}, $91
            {prepare_parse}
            jsr {'compile_parse' if parse_only else 'build_current'}
            {'bcs' if status else 'bcc'} +
            lda last_error
            sta $0810
            lda error_at
            sta $0812
            jmp done
        +   lda last_error
            +assert_a {status}
        """)

    def run(value, word=False):
        check(f"result {value}", f"""
            jsr run_current
            bcc +
            lda last_error
            sta $0810
            jmp done
        +   +assert_a {value & 255}
            lda run_type
            +assert_a {2 if word else 1}
            {f'lda run_high{chr(10)}+assert_a {value >> 8}' if word else ''}
        """)

    def select(slot):
        check(f"select {slot}", f"lda #{slot}\nsta current_slot")

    scenario(check, build, run, select)
    body = f"""
        !source "{image.with_suffix('.sym')}"
        test_body_ram = ${LONG_TEST_BODY:04x}
        {fixture_dma_macro}
        !macro assert_a .expected {{
            cmp #.expected
            beq +
            jmp fixture_assert_failed
        +
        }}
        {standalone_harness}
        lda #$ff
        sta $0810
        lda #0
        sta $0811
        sta $0812
        {chr(10).join(code)}
        lda #0
        sta $0810
        sta $0811
    done: jmp done
    """
    if hosted and reu_kib == 128:
        snapshot = re.search(r"\basm_abi_snapshot_ram\s*=\s*\$(\w+)",
                             image.with_suffix(".sym").read_text())
        assert len(payload) <= int(snapshot[1], 16) - 0x1000, "Fixtures overlap the packed ABI tool"
    actual, stage, offset = execute(tmp, body, reu=True, entry=STANDALONE_TEST_ENTRY,
                                    image=image, fixtures=payload, split_workflow=True,
                                    reu_kib=reu_kib, cycle_limit=cycle_limit,
                                    fixture_reu=fixture_reu)
    if actual or stage:
        test_name = stages[stage-1] if 1 <= stage <= len(stages) else "unknown"
        raise AssertionError(f"stage {stage} ({test_name}), actual {actual:02x}, offset {offset}")
    print(f"VICE {label}: {len(stages)} native workflow checks passed")


def assembly_header_workflow(tmp):
    probe = "function Probe(target: ^word): boolean;"
    touch = "procedure Touch(delta: word; var bytes: array of byte);"
    mix = "function Mix(first, second: word): word;"
    helper = "function Helper(left, right: word): word;"
    leading = (
        "{choose the language from the source} AsSeMbLy unit Sample;\n"
        "interface\nfunction Mix(a, b: word): word;\n"
        "procedure Touch(step: word; var items: array of byte);\n"
        "function Probe(p: ^word): boolean;\n"
        "implementation\nconst Limit = 123;\n"
        "function Helper(a, b: word): word; forward;\n"
        + probe + "\n; .endroutine in a comment\n    .byte '.endroutine'\n;"
    )
    leading += " " * ((254 - len(leading)) & 255) + "\n"
    crossed = len(leading)
    complete = (leading + ".EnDrOuTiNe ; close the probe\n"
                + touch + "\n\t.endroutine\n"
                + helper + "\n.endroutine\n"
                + mix + "\n.endroutine\nend.")
    tail_error = complete.replace("; close the probe", "unwanted", 1)
    extended = complete[:crossed - 1] + " " * 2048 + complete[crossed - 1:]
    fixtures = {
        "previous": unit("Sample", "39"),
        "headers": complete,
        "extended": extended,
        "state_and_alias": (
            "assembly unit AsmState; interface var Count: word; "
            "procedure Format(var text: string); implementation "
            "type Row = array[0..1] of byte; var values: Row; "
            "function Getter: byte; external Sample.Value; "
            "procedure Format(var label: string);\n"
            "  .call Getter\n.endroutine\nend."
        ),
        "bad_marker": complete.replace("AsSeMbLy", "assemblx", 1),
        "bad_tail": tail_error,
        "missing": complete.replace(".endroutine\nend.", ".endroutine_extra\nend."),
        "bad_signature": complete.replace(probe, probe.replace("^word", "^byte"), 1),
        "duplicate": complete.replace(mix, helper, 1),
    }

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize assembly source build", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        build("previous")
        build("headers", parse_only=True)
        check("normalize typed declarations and a page-crossing body delimiter", f"""
            lda assembly_source
            +assert_a 1
            lda source_diagnostic
            +assert_a 0
            lda body_count
            +assert_a 4
            lda m_exports
            +assert_a 3
            lda exports+8
            +assert_a type_word|8
            lda exports+18
            +assert_a type_procedure|signature_array|12
            lda exports+28
            +assert_a type_boolean|signature_pointer|signature_pointer_word|4
            lda asm_parameters+24*0
            +assert_a 'f'
            lda asm_parameters+24*1+8
            +assert_a 'b'
            lda asm_parameters+24*1+16
            +assert_a 0
            lda asm_parameters+24*2
            +assert_a 't'
            lda asm_parameters+24*3+8
            +assert_a 'r'
            lda asm_body_begin_lo+2
            +assert_a <{complete.index(probe) + len(probe)}
            lda asm_body_begin_hi+2
            +assert_a >{complete.index(probe) + len(probe)}
            lda asm_body_end_lo+2
            +assert_a <{crossed}
            lda asm_body_end_hi+2
            +assert_a >{crossed}
            lda module_count
            +assert_a 1
        """)
        run(39)
        build("bad_marker", 2)
        check("an identifier resembling the language marker stays in Pascal", """
            lda assembly_source
            +assert_a 0
        """)
        build("bad_tail", 2)
        check("mark the first invalid byte after a routine delimiter", f"""
            lda error_at
            +assert_a <{tail_error.index('unwanted')}
            lda error_at+1
            +assert_a >{tail_error.index('unwanted')}
        """)
        build("missing", 2)
        build("bad_signature", 2)
        build("duplicate", 2)
        run(39)
        build("state_and_alias", parse_only=True)
        check("normalize state export pairs, string references, and typed aliases", """
            lda state_bodies
            +assert_a 1
            lda state_bodies+1
            +assert_a $81
            lda exports+28
            +assert_a type_procedure|signature_array|signature_string|8
            lda asm_parameters+24*2
            +assert_a 'l'
            lda extern_keys+16
            +assert_a type_byte
            lda var_count
            +assert_a 2
        """)
        build("previous")
        run(39)
        if backed:
            check("grant Edit ownership of an extended assembly source buffer", f"""
                lda #phase_edit
                jsr overlay_load
                lda #<{len(extended)}
                sta edit_length
                lda #>{len(extended)}
                sta edit_length+1
            """)
            build("extended", parse_only=True)
            check("retain logical offsets across the parked source extension", f"""
                lda source_parked
                +assert_a 1
                lda asm_body_end_lo+2
                +assert_a <{crossed + 2048}
                lda asm_body_end_hi+2
                +assert_a >{crossed + 2048}
            """)
            run(39)

    unit_workflow(tmp, "standalone assembly declaration pass", fixtures, scenario)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS assembly declaration pass with compiler backing", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256)
    unit_workflow(tmp, "ReadyOS assembly declaration pass without a compiler bank", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted)


def assembly_header_transfer_workflow(tmp):
    previous = (ROOT / "examples/asmstate.pas").read_text()
    previous = previous.replace("var Count: word = $0100;\n", "")
    previous = previous.replace("implementation\n", "implementation\nvar Count: word = $0100;\n")
    candidate = previous.replace("$0100", "$0200")
    suffix = "    .loadvar Remote"
    offset = candidate.rfind(suffix)
    extended = candidate[:offset] + ";" + " " * (2360 - offset - 2) + "\n" + candidate[offset:]
    fixtures = {
        "previous": previous,
        "candidate": candidate,
        "extended": extended,
        "pascal": unit("Other", "9"),
    }

    def exercise(check, build, run, select, hosted, backed):
        header = "(asm_header_reu+readyos_tail)&$ffff | $10000" if hosted else "$10000|asm_header_reu"
        backup = "$31000" if hosted and backed else "$11000"
        check("save the exact header transfer before injecting faults", f"""
            +fixture_dma cache_move_stage, {header}, asm_header_token_bytes, $91
            +fixture_dma cache_move_stage, {backup}, asm_header_token_bytes, $90
        """)
        build("previous")
        run(0x0101, word=True)
        check("damage one compressed token and retain the original destination word", f"""
            lda module_sum
            sta $0813
            lda module_sum_hi
            sta $0814
            +fixture_dma cache_move_stage, {backup}, asm_header_token_bytes, $91
            inc cache_move_stage+23
            +fixture_dma cache_move_stage, {header}, asm_header_token_bytes, $90
        """)
        build("candidate", 1)
        check("reject the damaged header and keep the original DLL and source", """
            lda source_diagnostic
            +assert_a 1
            lda source_error_offset
            +assert_a 8
            lda source_error_offset+1
            +assert_a 0
            lda source
            +assert_a 'a'
            lda module_count
            +assert_a 1
            lda module_sum
            cmp $0813
            beq +
            jmp fixture_assert_failed
        +   lda module_sum_hi
            cmp $0814
            beq +
            jmp fixture_assert_failed
        +
        """)
        run(0x0102, word=True)
        check("simulate a missing header image", f"""
            ldx #0
            txa
        -   sta cache_move_stage,x
            inx
            bne -
            ldx #<(asm_header_token_bytes-$100)-1
        -   sta cache_move_stage+$100,x
            dex
            bpl -
            +fixture_dma cache_move_stage, {header}, asm_header_token_bytes, $90
        """)
        if backed:
            check("grant Edit ownership of the extended candidate", f"""
                lda #phase_edit
                jsr overlay_load
                lda #<{len(extended)}
                sta edit_length
                lda #>{len(extended)}
                sta edit_length+1
            """)
        build("extended" if backed else "candidate", 1)
        check("release code while the compile tool remains unavailable", "jsr park_library")
        run(0x0103, word=True)
        if backed:
            check("recover the source tail and terminator after the failed Parse loan", f"""
                lda source_parked
                +assert_a 1
                lda #phase_edit
                jsr overlay_load
                lda source_parked
                +assert_a 0
                lda source+2364
                +assert_a '.'
                lda source+{len(extended)}
                +assert_a 0
                lda #0
                sta edit_length
                sta edit_length+1
            """)
        build("pascal")
        run(9)
        check("restore the seed at the same REU address", f"""
            +fixture_dma cache_move_stage, {backup}, asm_header_token_bytes, $91
            +fixture_dma cache_move_stage, {header}, asm_header_token_bytes, $90
        """)
        build("candidate")
        run(0x0201, word=True)

    assembly_abi_matrix(tmp, "assembly header transfer faults", fixtures, exercise)


def assembly_emit_transfer_workflow(tmp):
    previous = (ROOT / "examples/asmstate.pas").read_text()
    previous = previous.replace("var Count: word = $0100;\n", "")
    previous = previous.replace("implementation\n", "implementation\nvar Count: word = $0100;\n")
    previous = previous.replace("    .loadvar Count", "    .mcall GetCount", 1)
    previous = previous.replace("    .return\n.endroutine", """    .return
    .macro GetCount
        .loadvar Count
    .endmacro
.endroutine""", 1)
    fixtures = {
        "previous": previous,
        "candidate": previous.replace("$0100", "$0200"),
        **{name: (ROOT / f"examples/{name}.pas").read_text()
           for name in ("ptrsink", "ownpoint", "stackptr", "ownrows")},
    }

    def exercise(check, build, run, select, hosted, backed):
        build("ptrsink")
        build("previous")
        run(0x0101, word=True)
        for index, (seed, primary, candidate) in enumerate((
            ("opcode", True, "candidate"), ("encoder", True, "candidate"),
            ("layout", False, "candidate"), ("abi", False, "candidate"),
            ("macro", False, "candidate"), ("macro_map_seed", False, "candidate"),
            ("validate", False, "candidate"), ("macro_control", False, "candidate"),
            ("owned", False, "ownpoint"),
            ("pointer", False, "stackptr"), ("record", False, "ownrows"),
        )):
            name = f"asm_{seed}_reu"
            if hosted:
                reu = f"({name}+readyos_tail)&$ffff | $10000"
            else:
                reu = name if primary else f"$10000|{name}"
            target = f"({reu})+23"
            check(f"damage a packed {seed} tool token", f"""
                +fixture_dma cache_move_stage, {target}, 1, $91
                lda cache_move_stage
                sta $0813
                inc cache_move_stage
                +fixture_dma cache_move_stage, {target}, 1, $90
                lda #$5a
                sta asm_abi_ram
                sta asm_pointer_ram
                lda #$a5
                sta asm_record_ram
            """)
            build(candidate, 1)
            check("abort while preserving the published DLLs and returning borrowed RAM",
                  "jsr assert_assembly_loans_returned")
            run(0x0102 + index, word=True)
            check(f"restore the exact {seed} tool byte", f"""
                lda $0813
                sta cache_move_stage
                +fixture_dma cache_move_stage, {target}, 1, $90
            """)
        build("candidate")
        run(0x0201, word=True)

        check("keep the loan assertions clear of the ReadyOS shim controls", """
            jmp +
        assert_assembly_loans_returned:
            lda module_count
            +assert_a 2
            lda asm_buffer_loan
            +assert_a 0
            lda asm_pointer_ram
            +assert_a $5a
            lda asm_record_ram
            +assert_a $a5
        """ + ("lda asm_abi_ram\n+assert_a $5a" if hosted and not backed else "") + """
            rts
        +
        """)

    assembly_abi_matrix(tmp, "assembly Emit tool transfer faults", fixtures, exercise)


def assembly_instruction_workflow(tmp):
    def provider(step):
        return (
            "assembly unit Native;\n"
            "interface function Add(n: word): word; procedure Idle;\n"
            "implementation procedure Idle;\n"
            "  nop\n.endroutine\n"
            "function Add(value: word): word;\n"
            "  tsx\n  inx\n  inx\n  inx\n  ldy $100,x\n"
            "  inx\n  lda $0100,x\n  clc\n"
            f"  adc #{step}\n  bcc +1\n  iny\n"
            "  pha\n  tya\n  tax\n  pla\n.endroutine\nend.\n"
        )

    first = provider(1)
    long_prefix = first.index("  adc ")
    extended = first[:long_prefix] + ";" + " " * (2302-long_prefix) + "\n" + first[long_prefix:]
    fixtures = {
        "native": first,
        "caller": unit("Caller", "Native.Add(255)").replace(": byte", ": word"),
        "replacement": provider(2),
        "bad_immediate": provider(256),
        "bad_mode": first.replace("ldy $100,x", "ldy ($10),y"),
        "bad_branch_negative": first.replace("bcc +1", "bcc -129"),
        "bad_branch_positive": first.replace("bcc +1", "bcc +128"),
        "bad_word": first.replace("  nop", "  .word 65536"),
        "bad_mnemonic": first.replace("  nop", "  nopa"),
        "extended": extended,
    }

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize native assembler mode", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """ + (f"lda parser_helpers_bank\n+assert_a {2 if backed else 255}" if hosted else ""))
        build("native")
        check("publish out-of-order bodies in interface order", """
            lda magic+2
            +assert_a object_procedure
            lda exports+9
            +assert_a 0
            lda object
            +assert_a $ba
            lda exports+19
            +assert_a 22
            lda object+22
            +assert_a $ea
        """)
        build("caller")
        run(256, word=True)
        build("replacement")
        select(1)
        run(257, word=True)
        for invalid in ("bad_immediate", "bad_mode", "bad_branch_negative",
                        "bad_branch_positive", "bad_word", "bad_mnemonic"):
            build(invalid, 2)
            check("report assembly source diagnostic", """
                lda source_diagnostic
                +assert_a 1
            """)
        check("park both DLLs and recover the replacement from REU", "jsr park_library")
        run(257, word=True)
        if backed:
            check("grant Edit ownership of the extended source", f"""
                lda #phase_edit
                jsr overlay_load
                lda #<{len(extended)}
                sta edit_length
                lda #>{len(extended)}
                sta edit_length+1
            """)
            build("extended")
            check("Emit read the parked source extension", "lda source_parked\n+assert_a 1")
            select(1)
            run(256, word=True)

    unit_workflow(tmp, "standalone assembly instructions and live replacement", fixtures, scenario,
                  cycle_limit=10_000_000)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS assembly instructions with compiler backing", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                  cycle_limit=10_000_000)
    # Count cold bootstrap decompression as well as repeated bankless builds.
    unit_workflow(tmp, "ReadyOS assembly instructions without a compiler bank", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                  cycle_limit=16_000_000)


def assembly_call_reachability_workflow(tmp):
    source = "assembly unit Reach; interface function Value: byte;\nimplementation\nprocedure Ghost;\n"
    source += ("  .byte " + ",".join(["0"] * 32) + "\r") * 17
    source += ("\n.endroutine\nfunction Keep: byte;\n    lda #42\n    rts\n.endroutine\n"
               "function Value: byte;\nPath: .call Keep\n    .return\n.endroutine\nend.\n")
    macro = source.replace("Path: .call Keep", "    .mcall UseIt\n    .macro UseIt\n        Path: .call Keep\n    .endmacro")
    cycle = source.replace(source[source.index("  .byte"):source.index(".endroutine")], "  .call Ghost\n")
    kept = source.replace(
        source[source.index("  .byte"):source.index(".endroutine")],
        "    nop\n    rts\n",
    ).replace("    .return", "    .keep Ghost\n    .return")
    prepared = source.replace(".call Keep", ".callprep Keep")
    fixtures = {"source": source, "macro": macro, "cycle": cycle, "kept": kept,
                "prepared": prepared, "bad_keep": kept.replace(".keep Ghost", ".keep Ghost, X")}

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        for case in ("source", "macro", "prepared"):
            build(case)
            run(42)
            check("one generated body omitted", """
                lda body_marks+1
                +assert_a 0
                lda body_marks+2
                +assert_a 2
                lda body_calls
                +assert_a 4
                lda m_imports
                +assert_a 0
            """)
            check("release linked code", "jsr park_library")
            run(42)
        build("kept")
        run(42)
        check("explicit keep makes the private body a root", """
            lda body_marks+1
            +assert_a 2
        """)
        build("cycle", 7)
        build("bad_keep", 2)
        run(42)

    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "standalone assembly call pruning", fixtures, scenario, cycle_limit=20_000_000)
    unit_workflow(tmp, "ReadyOS backed assembly call pruning", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                  cycle_limit=20_000_000)
    unit_workflow(tmp, "ReadyOS bankless assembly call pruning", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                  cycle_limit=20_000_000)


def assembly_routine_address_workflow(tmp):
    source = """assembly unit Address; interface function Value: byte;
    implementation
    function Offline: byte; external Absent.Read;
    procedure Ghost;
        .word &Dead
        .call Offline
    .endroutine
    function Value: byte;
        jmp (Table)
    Table: .word &Helper
    .endroutine
    function Helper: byte;
        jmp (Table)
    Table: .word &Target
    .endroutine
    function Target: byte;
        lda #42
        rts
    .endroutine
    procedure Dead;
        .byte '&'
    .endroutine
    """
    source += "end.\n"
    macro = source.replace("Table: .word &Helper", """    .mcall MkTable
        .macro MkTable
    Table:  .word &Helper
        .endmacro""")
    exported = source.replace("interface function Value: byte;", "interface function Value: byte; function Helper: byte;")
    fixture = {
        "source": source,
        "macro": macro,
        "exported": exported,
        "missing": source.replace(".word &Helper", ".word &Absent"),
        "missing_macro": macro.replace(".word &Helper", ".word &Absent"),
        "live_missing": source.replace("    jmp (Table)", "    .keep Ghost\n    jmp (Table)", 1),
        "raw_direct": source.replace("    jmp (Table)", "    jsr &Helper", 1),
        "self": """assembly unit Own;
    interface function Value: byte;
    implementation
    function Value: byte;
        lda #42
        rts
        .word &Value
    .endroutine
    end.
    """,
    }

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        for name in ("source", "macro", "exported"):
            build(name)
            run(42)
            check("drop dead address holders and keep address-taken targets", """
                lda body_marks+4
                +assert_a 0
                lda m_relocs
                +assert_a 4
                lda m_imports
                +assert_a 0
            """)
            check("release", "jsr park_library")
            run(42)
        build("missing", 2)
        build("missing_macro", 2)
        definition = fixture["missing_macro"].index("Table:  .word &Absent")
        invocation = fixture["missing_macro"].index(".mcall MkTable")
        check("macro graph errors retain the definition and call site", f"""
            lda error_at
            +assert_a <{definition}
            lda error_at+1
            +assert_a >{definition}
            lda source_error_offset
            +assert_a <{invocation}
            lda source_error_offset+1
            +assert_a >{invocation}
        """)
        build("raw_direct", 2)
        build("live_missing", 4)
        run(42)
        build("self")
        run(42)

    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "standalone address targets", fixture, scenario, cycle_limit=16_000_000)
    unit_workflow(tmp, "ReadyOS backed address targets", fixture,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                  cycle_limit=16_000_000)
    unit_workflow(tmp, "ReadyOS bankless address targets", fixture,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                  cycle_limit=20_000_000)


def assembly_public_signature_workflow(tmp):
    reference_cases = (
        ("byte pointer", "item: ^byte", "byte", "Read := item^",
         ".loadref item\n    clc\n    adc #1", "var item: byte = 41;", "@item", "@item", 41, 42,
         "type_byte|signature_pointer|4"),
        ("word pointer", "a, b: word; item: ^word", "word", "Read := item^",
         ".loadref item\n    clc\n    adc #1\n    bcc Done\n    inx\nDone:",
         "var item: word = $23ff;", "$0100, $ffff, @item", "#$0100, #$ffff, @item", 0x23ff, 0x2400,
         "type_word|signature_pointer|signature_pointer_word|12"),
        ("byte open array", "i: word; var items: array of byte", "byte", "Read := items[i]",
         ".loadref items, i\n    clc\n    adc #1", "var items: array[0..1] of byte = (10, 41);",
         "1, items", "#1, items", 41, 42, "type_byte|signature_array|12"),
        ("word open array", "i: word; var items: array of word", "word", "Read := items[i]",
         ".loadref items, i\n    clc\n    adc #1\n    bcc Done\n    inx\nDone:",
         "var items: array[0..1] of word = (10, $abff);", "1, items", "#1, items", 0xabff, 0xac00,
         "type_word|signature_array|signature_array_word|12"),
        ("string reference", "i: word; var item: string", "byte", "Read := item[i]",
         ".loadref item, i\n    clc\n    adc #1", "var item: string[4] = 'AB';",
         "2, item", "#2, item", ord("B"), ord("C"), "type_byte|signature_array|signature_string|12"),
    )

    def check_pair(label, fixtures, before, after, *, word, signature, ordinal=0):
        def exercise(check, build, run, select, hosted, backed):
            build("pascal_provider")
            check("verify the published signature", f"""
                lda module_exports+{ordinal}*registry_stride+8
                +assert_a {signature}
            """)
            build("assembly_caller")
            run(before, word=word)
            build("assembly_provider")
            check("keep the exact public signature across replacement", f"""
                lda module_exports+{ordinal}*registry_stride+8
                +assert_a {signature}
            """)
            select(1)
            run(after, word=word)
            build("pascal_caller")
            check("release both implementation and caller", "jsr park_library")
            run(after, word=word)

        assembly_abi_matrix(tmp, f"public signature {label} in all three call directions",
                            fixtures, exercise)

    for label, arguments, width, pascal, assembly, storage, pass_pascal, pass_assembly, before, after, signature in reference_cases:
        heading = f"function Read({arguments}): {width};"
        fixtures = {
            "pascal_provider": f"unit Probe; interface {heading} implementation {heading} begin {pascal} end; end.",
            "assembly_provider": (f"assembly unit Probe; interface {heading} implementation {heading}\n"
                                  f"    {assembly}\n    .return\n.endroutine\nend."),
            "assembly_caller": (f"assembly unit First; interface function Value: {width}; implementation "
                                f"{storage} function Value: {width};\n    .call Probe.Read, {pass_assembly}\n"
                                f"    .return\n.endroutine\nend."),
            "pascal_caller": (f"unit Second; interface function Value: {width}; implementation {storage} "
                              f"function Value: {width}; begin Value := Probe.Read({pass_pascal}) end; end."),
        }
        check_pair(label, fixtures, before, after, word=width == "word", signature=signature)

    argument_values = ("$0000", "$0100", "$ffff")
    increment = "clc\n    adc #1\n    bcc Done\n    inx\nDone:"
    for arity in range(4):
        names = ("a", "b", "c")[:arity]
        parameters = f"({', '.join(names)}: word)" if arity else ""
        passed = ", ".join(argument_values[:arity-1] + ("$23ff",)) if arity else ""
        operands = "".join(f", #{value}" for value in passed.split(", ")) if arity else ""
        heading = f"function Read{parameters}: word;"
        operand = names[-1] if arity else "$23ff"
        load = f".loadarg {operand}" if arity else "lda #$ff\n    ldx #$23"
        fixtures = {
            "pascal_provider": (f"unit Probe; interface {heading} implementation {heading}"
                                f" begin Read := {operand} end; end."),
            "assembly_provider": (f"assembly unit Probe; interface {heading} implementation {heading}\n"
                                  f"    {load}\n    {increment}\n    .return\n.endroutine\nend."),
            "assembly_caller": ("assembly unit First; interface function Value: word; implementation "
                                "function Value: word;\n"
                                f"    .call Probe.Read{operands}\n    .return\n.endroutine\nend."),
            "pascal_caller": unit("Second", f"Probe.Read({passed})").replace(": byte", ": word"),
        }
        check_pair(f"word result with {arity} word arguments", fixtures, 0x23ff, 0x2400,
                   word=True, signature=f"type_word|{4*arity}")

    check_pair("byte result without arguments", {
        "pascal_provider": unit("Probe", "41").replace("Value", "Read"),
        "assembly_provider": ("assembly unit Probe; interface function Read: byte; implementation "
                              "function Read: byte;\n    lda #42\n.endroutine\nend."),
        "assembly_caller": ("assembly unit First; interface function Value: byte; implementation "
                            "function Value: byte;\n    .call Probe.Read\n    .return\n.endroutine\nend."),
        "pascal_caller": unit("Second", "Probe.Read()"),
    }, 41, 42, word=False, signature="type_byte")

    boolean = "function Read(v: word): boolean;"
    check_pair("Boolean result", {
        "pascal_provider": (f"unit Probe; interface {boolean} implementation {boolean}"
                            " begin Read := false end; end."),
        "assembly_provider": (f"assembly unit Probe; interface {boolean} implementation {boolean}\n"
                              "    lda #$80\n    .return\n.endroutine\nend."),
        "assembly_caller": ("assembly unit First; interface function Value: byte; implementation "
                            "function Value: byte;\n    .call Probe.Read, #$00ff\n    .return\n.endroutine\nend."),
        "pascal_caller": ("unit Second; interface function Value: byte; implementation var n: byte; "
                          "function Value: byte; begin if Probe.Read($00ff) then n := 1 else n := 0; "
                          "Value := n end; end."),
    }, 0, 1, word=False, signature="type_boolean|4")

    procedure = "procedure Write(v: word);"
    check_pair("procedure and exported state", {
        "pascal_provider": (f"unit Probe; interface var Count: word; {procedure} implementation {procedure}"
                            " begin Count := v end; end."),
        "assembly_provider": (f"assembly unit Probe; interface var Count: word; {procedure} "
                              f"implementation {procedure}\n    .loadarg v\n    {increment}\n"
                              "    .storevar Count\n    .return\n.endroutine\nend."),
        "assembly_caller": ("assembly unit First; interface function Value: word; implementation "
                            "function Value: word;\n    .call Probe.Write, #$12ff\n"
                            "    .loadvar Probe.Count\n    .return\n.endroutine\nend."),
        "pascal_caller": ("unit Second; interface function Value: word; implementation function Value: word; "
                          "begin Probe.Write($12ff); Value := Probe.Count end; end."),
    }, 0x12ff, 0x1300, word=True, signature="type_procedure|4", ordinal=2)

    check_pair("Boolean state accessors", {
        "pascal_provider": "unit Probe; interface var Ready: boolean = false; implementation end.",
        "assembly_provider": "assembly unit Probe; interface var Ready: boolean = true; implementation end.",
        "assembly_caller": """assembly unit First;
interface function Value: byte;
implementation function Value: byte;
    .local Prior: byte
    .loadvar Probe.Ready
    .store Prior
    lda #$80
    .storevar Probe.Ready
    .loadvar Probe.Ready
    cmp #1
    bne Failed
    .load Prior
    .return
Failed:
    lda #$ee
    .return
.endroutine
end.""",
        "pascal_caller": ("unit Second; interface function Value: byte; implementation var n: byte; "
                          "function Value: byte; begin Probe.Ready := true; "
                          "if Probe.Ready then n := 1 else n := 0; Value := n end; end."),
    }, 0, 1, word=False, signature="signature_boolean_setter", ordinal=1)


def assembly_discarded_grammar_workflow(tmp):
    sample = (ROOT / "examples/datatab.pas").read_text()
    original = "    .call Offline"
    large = "    bne Ahead\nAhead:\n" + ("    .word Ahead\n" * 68)
    bad_macro = sample.replace(original, (
        "    .mcall Wrong\n    .macro Wrong\n"
        "        lda ($10),x\n    .endmacro"
    ))
    fixtures = {
        "bad_macro": bad_macro,
        "valid": sample,
        "large_relocations": sample.replace(original, large + original),
        "bad_mnemonic": sample.replace(original, "    xyz #1"),
        "unknown_directive": sample.replace(original, "    .madeup #1"),
        "unknown_branch": sample.replace(original, "    .bzz Label"),
        "bad_mode": sample.replace(original, "    lda ($10),x"),
        "bad_byte": sample.replace(".word &Discard", ".byte 256"),
        "bad_word": sample.replace(".word &Discard", ".word $10000"),
        "empty_data": sample.replace(".word &Discard", ".byte"),
        "missing_local": sample.replace(original, "    jmp Missing"),
        "duplicate_local": sample.replace(original, "Again: nop\nAgain: nop"),
        "unknown_call": sample.replace(original, "    .call NoWhere"),
        "wrong_arity": sample.replace(original, "    .call Offline, #1"),
        "bad_depth": sample.replace(original, "    pla\n    .return"),
        "missing_branch": sample.replace(original, "    bne Lost"),
        "bad_strict_branch": sample.replace(original, (
            "    bne Far\n" + "    .byte 0,0,0,0,0,0,0,0\n" * 16
            + "    .byte 0\nFar: nop"
        )),
        "good_relaxable": sample.replace(original, (
            "    .bne Far\n" + "    .byte 0,0,0,0,0,0,0,0\n" * 16
            + "    .byte 0\nFar: nop"
        )),
    }

    def exercise(check, build, run, select, hosted, backed):
        build("valid")
        run(42)
        check("remember the published image", """
            lda module_sum
            sta $0813
            lda module_sum_hi
            sta $0814
        """)
        for name in ("bad_mnemonic", "unknown_directive", "unknown_branch",
                     "bad_mode", "bad_byte", "bad_word", "empty_data",
                     "missing_local", "duplicate_local", "unknown_call", "wrong_arity",
                     "bad_depth", "missing_branch", "bad_strict_branch"):
            build(name, 2)
            check("preserve the old image and source diagnostic", "jsr assert_discarded_diagnostic")
            run(42)
        build("bad_macro", 2)
        definition = bad_macro.index("lda ($10),x")
        invocation = bad_macro.index(".mcall Wrong")
        check("map an invalid expansion in a discarded body to its definition and invocation", f"""
            jsr assert_discarded_diagnostic
            lda source_error_offset
            +assert_a <{invocation}
            lda source_error_offset+1
            +assert_a >{invocation}
            lda error_at
            +assert_a <{definition}
            lda error_at+1
            +assert_a >{definition}
        """)
        run(42)
        for name in ("large_relocations", "good_relaxable"):
            build(name)
            check("only the table and handler for the exported routine reach the object", """
                lda m_imports
                +assert_a 0
                lda m_relocs
                +assert_a 2
            """)
            run(42)

        check("share the diagnostic assertions across malformed bodies", """
            jmp .assert_end
        assert_discarded_diagnostic:
            lda module_count
            +assert_a 1
            lda source_diagnostic
            +assert_a 1
            lda module_sum
            cmp $0813
            bne .assert_fail
            lda module_sum_hi
            cmp $0814
            bne .assert_fail
            rts
        .assert_fail:
            jmp fixture_assert_failed
        .assert_end:
        """)

    assembly_abi_matrix(tmp, "discarded assembly grammar", fixtures, exercise,
                        cycle_limit=35_000_000)


def assembly_named_data_workflow(tmp):
    sample = (ROOT / "examples/datatab.pas").read_text()
    source = sample.replace(
        ".word &Discard\n",
        ".word &Discard\n" + ("    .byte " + ",".join(["0"] * 32) + "\n") * 17,
        1,
    )
    macro = source.replace("data Vectors;\n    .word &Answer", "data Vectors;\n    .mcall Entry")
    macro = macro.replace(".word &Vectors\n.endroutine", """.word &Vectors
    .macro Entry
        .word &Answer
    .endmacro
.endroutine""", 1)
    fixtures = {
        "source": source,
        "macro": macro,
        "kept": sample.replace("    .byte $6c", "    .keep Unused\n    .byte $6c", 1),
        "bad_data": source.replace(".word &Discard", "nop", 1),
        "call_data": source.replace("    .byte $6c\n    .word &Vectors", "    .call Vectors", 1),
        "bad_end": source.replace(".enddata", ".endroutine", 1),
        "export_data": source.replace("interface function Value: byte;",
                                      "interface function Value: byte; data Vectors;", 1),
    }

    def exercise(check, build, run, select, hosted, backed):
        for kind in ("source", "macro"):
            build(kind)
            check("keep live data and code and omit the dead table and provider", """
                lda m_imports
                +assert_a 0
                lda m_relocs
                +assert_a 2
                lda body_marks+1
                +assert_a 0
                lda body_marks+2
                +assert_a 0
                lda body_marks+3
                +assert_a 2
                lda body_marks+4
                +assert_a 2
            """)
            run(42)
            check("release and restore the object with independent data", "jsr park_library")
            run(42)
        for kind in ("bad_data", "call_data", "bad_end", "export_data"):
            build(kind, 2)
            run(42)
        build("kept", 4)
        run(42)

    assembly_abi_matrix(tmp, "named assembly data", fixtures, exercise)


def assembly_opcode_workflow(tmp):
    # Use ACME as an independent oracle for every documented opcode. The C64
    # builds the source but never executes this deliberately arbitrary stream.
    alu_modes = ("#127", "$fe", "$fe,x", "$1234", "$1234,x", "$1234,y", "($fe,x)", "($fe),y")
    shift_modes = ("a", "$fe", "$fe,x", "$1234", "$1234,x")
    cases = []
    groups = (
        ("adc and cmp eor lda ora sbc", alu_modes),
        ("sta", alu_modes[1:]),
        ("asl lsr rol ror", shift_modes),
        ("dec inc", shift_modes[1:]),
        ("bpl bmi bvc bvs bcc bcs bne beq", ("-128", "+127")),
        ("bit", ("$fe", "$1234")),
        ("cpx cpy", ("#127", "$fe", "$1234")),
        ("jmp", ("$1234", "($1234)")),
        ("jsr", ("$0010",)),
        ("ldx", ("#127", "$fe", "$fe,y", "$1234", "$1234,y")),
        ("ldy", ("#127", "$fe", "$fe,x", "$1234", "$1234,x")),
        ("stx", ("$fe", "$fe,y", "$1234")),
        ("sty", ("$fe", "$fe,x", "$1234")),
        ("brk clc cld cli clv dex dey inx iny nop pha php pla plp "
         "rti rts sec sed sei tax tay tsx txa txs tya", ("",)),
    )
    for names, operands in groups:
        for name in names.split():
            for operand in operands:
                cases.append(f"{name} {operand}".strip())
    assert len(cases) == 159  # 151 opcodes, plus the other limit of each branch.
    cases.extend(("lda #%10101010", "ldx #'Z'", "ldy #$fF", "lda $fe,y", "bne +0",
                  ".byte $FF, %00000000, 'Z', 35", ".word $ffff, 256, %00000101"))
    asm = []
    for case in cases:
        if case.startswith("."):
            asm.append(case.replace(".byte", "!byte").replace(".word", "!word"))
        elif case[3:] == " a":
            asm.append(case[:3])
        elif case[0] == "b" and case[3:5] in (" +", " -"):
            asm.append(case[:4] + "*+2" + case[4:])
        else:
            asm.append(case)
    oracle = tmp / "opcodes-oracle.asm"
    oracle.write_text("* = $1000\n" + "\n".join(asm) + "\n  rts\n  !word 0\n")
    binary = oracle.with_suffix(".prg")
    subprocess.run([os.environ.get("ACME", "acme"), "-f", "cbm", "-o", str(binary),
                    str(oracle)], check=True)
    expected = binary.read_bytes()[2:]
    fixtures = {"instructions": (
        "assembly unit Matrix; interface function Value: byte; "
        "implementation function Value: byte;\n\t"
        + "\r\n\t".join(cases) + "\n.endroutine ; done\nend."
    )}
    assert len(fixtures["instructions"]) < 2303

    def scenario(check, build, run, select):
        check("initialize opcode matrix", "jsr runtime_init\nbcc +\njmp done\n+")
        build("instructions")
        check("ACME and C64 output match including the extension page", f"""
            lda magic+2
            +assert_a object_version+1
            lda m_size
            +assert_a <{len(expected)}
            ldy #0
        -   lda object,y
            cmp .golden,y
            bne .mismatch
            iny
            bne -
        -   lda object_extension,y
            cmp .golden+$100,y
            bne .mismatch
            iny
            cpy m_size
            bne -
            lda object_extension,y
            +assert_a 0
            jmp .success
        .mismatch:
            sty $0812
            jmp fixture_assert_failed
        .golden:
            !byte {','.join(map(str, expected))}
        .success:
        """)

    unit_workflow(tmp, "native NMOS opcodes against ACME", fixtures, scenario)


def assembly_symbol_workflow(tmp):
    def source(body, *, declarations="", suffix=""):
        return ("assembly unit Label; interface function Value: byte; "
                f"implementation {declarations} function Value: byte;\n"
                + body + "\n.endroutine\n" + suffix + "end.\n")

    def data(size):
        return "  .byte " + ",".join(["0"]*size) + "\n"

    direct = source("""  lda #0
      beq Retry
    next: clc
      adc #Count
      bcc Finish
    Retry: lda #0
      beq next
    Finish:""",declarations="const Count = 42;")
    positive = source("  lda #0\n  beq Valid\n"+data(127)+"valid: lda #42")
    negative = source("valid: nop\n"+data(125)+"  bne VaLiD")
    wrap = source(data(255)+"  bcc Crossing\n"+data(5)+"crossing: lda #42")
    scope = source("  lda #0\n  beq Done\n  brk\nDone: lda #Count",
                 declarations="const Count = 42;",
                 suffix="function Private: byte;\nDone: lda #43\n.endroutine\n")
    constants = source("  lda #byteval\n  .byte BYTEVAL\n  .word WordVal",
                     declarations="const ByteVal = 42; WordVal = $bade;")
    fixtures = {
        "two_directions": direct,
        "undefined": direct.replace("bcc Finish","bcc Unknown"),
        "undefined_constant": direct.replace("#Count","#Absent"),
        "positive": positive,
        "too_positive": positive.replace(data(127),data(128)),
        "negative": negative,
        "too_negative": negative.replace(data(125),data(126)),
        "wrap": wrap,
        "scope": scope,
        "duplicate": scope.replace("Done: lda #Count","Done: lda #Count\ndone: lda #4"),
        "strict_scope": scope.replace("beq Done","beq Private"),
        "constants": constants,
        "capacity": source("\n".join(f"lbl{i}:" for i in range(33))),
    }
    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize symbolic assembler mode", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """ + (f"lda parser_helpers_bank\n+assert_a {2 if backed else 255}" if hosted else ""))
        build("two_directions")
        run(42)
        build("undefined", 2)
        check("point at the unresolved branch name", f"""
            lda error_at
            +assert_a <{fixtures['undefined'].index('Unknown')}
        """)
        build("undefined_constant", 2)
        run(42)
        build("positive")
        run(42)
        build("too_positive", 2)
        run(42)
        build("negative")
        check("strict backward -128 byte","lda object+127\n+assert_a $80")
        build("too_negative", 2)
        build("wrap")
        check("relative operand crosses code page",
              "lda object+255\n+assert_a $90\nlda object_extension\n+assert_a 5")
        build("scope")
        run(42)
        build("duplicate", 2)
        build("strict_scope", 2)
        build("capacity", 3)
        run(42)
        build("constants")
        check("Pascal constants emit signed-neutral bytes and a little-endian word",
              "lda object+1\n+assert_a 42\nlda object+2\n+assert_a 42\n"
              "lda object+3\n+assert_a $de\nlda object+4\n+assert_a $ba")

    unit_workflow(tmp, "standalone symbolic assembly branches and constants", fixtures, scenario,
                  cycle_limit=12_000_000)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS symbolic assembly with compiler backing", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                  cycle_limit=12_000_000)
    unit_workflow(tmp, "ReadyOS symbolic assembly without a compiler bank", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                  cycle_limit=24_000_000)


def assembly_wide_relocation_source():
    # Work's opcode is at $fe. Its operand occupies $ff and $100.
    return (
        "assembly unit WideAsm; interface function Value: byte; "
        "implementation function Value: byte;\n"
        "Start: jmp Work\n.byte " + ",".join(["0"]*251) + "\n"
        "Work: lda Data\n"
        "ldx #>Start+$101\ncpx Pointer+1\nbne Bad\n"
        "lda Data\nrts\nBad: lda #0\nrts\n"
        "Pointer: .word Start+$101\nData: .byte 49\n.endroutine\nend.\n"
    )


def assembly_wide_near_source():
    # The LDA operand begins at $ff and ends in the second page.
    return (
        "assembly unit WideNear; interface function Value: word; "
        "implementation var State: word = $ab42; function Value: word;\n"
        "jmp Work\n.byte " + ",".join(["0"]*251) + "\n"
        "Work: lda @State\nldx @State+1\nrts\n.endroutine\nend.\n"
    )


def assembly_near_workflow(tmp):
    source = (ROOT / "examples/asmnear.pas").read_text()
    fixtures = {
        "prelude": unit("Other", "17"),
        "near": source,
        "wide": assembly_wide_near_source(),
        "missing": source.replace("bit @Flag", "bit @Missing"),
        "byte_high": source.replace("bit @Flag", "bit @Flag+1"),
        "immediate": source.replace("bit @Flag", "lda #@Flag"),
        "no_state": source.replace("var Count: word = $1234;\nvar Flag: byte = $80;\n", ""),
        "far": source.replace("Flag: byte", "Flag: reu byte"),
        "pointer": source.replace("Flag: byte = $80", "Flag: ^byte = nil"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("prelude")
        build("near")
        check("absolute BIT operand uses an owned byte offset", """
            lda magic+2
            +assert_a object_raw_near
            lda object+2
            +assert_a $2c
            lda object+3
            +assert_a 2
            lda object+4
            +assert_a 0
            lda module_pages+1
            sta $0813
        """)
        run(0x1134, word=True)
        check("poison the released execution placement", """
            lda $0813
            sta .poison+2
            jsr park_library
            lda #$a5
            ldy #0
        .poison:
            sta $ff00,y
            iny
            bne .poison
        """)
        select(0)
        run(17)
        select(1)
        run(0x1034, word=True)
        check("new execution placement still targets the same state slot", """
            lda module_pages+1
            cmp $0813
            bne +
            jmp fixture_assert_failed
        +
        """)
        for bad in ("missing", "byte_high", "immediate", "no_state", "far", "pointer"):
            build(bad, 2)
        select(1)
        run(0x0f34, word=True)
        build("wide")
        check("validate a near operand straddling both executable pages", """
            lda magic+2
            +assert_a object_raw_near+1
            lda object+$fe
            +assert_a $ad
            lda object+$ff
            +assert_a 0
            lda object_extension
            +assert_a 0
        """)
        run(0xab42, word=True)
        check("release the two-page DLL", "jsr park_library")
        run(0xab42, word=True)

    assembly_abi_matrix(tmp, "raw near state address relocation", fixtures, exercise)


def assembly_relocation_workflow(tmp):
    def assembly(body):
        return ("assembly unit Image; interface function Value: byte; "
                "implementation function Value: byte;\n" + body + "\n.endroutine\nend.")

    small = (ROOT / "examples/asmaddr.pas").read_text()
    wide = assembly_wide_relocation_source()
    fixtures = {
        "prelude": unit("Other", "17"),
        "small": small,
        "wide": wide,
        "bad_add": small.replace("Data+1", "Data+Vector", 1),
        "bad_subtract": small.replace("Data+1", "$55-Data", 1),
        "bad_before": small.replace("Data+1", "Data-99", 1),
        "bad_after": small.replace("Data+1", "Data+99", 1),
        "bad_narrow": small.replace("#<Data+1", "#Data+1", 1),
        "bad_indirect": small.replace("lda Data-1,x", "lda (Data,x)", 1),
        "missing": small.replace("jmp Work", "jmp Missing"),
        "high_at_end": assembly("Start: lda #42\nrts\n.byte >Start"),
        "offset_zero": assembly(".word Data\nData: .byte 42"),
        "negative_diff": assembly("Data: lda #42\nrts\nEnd: .word Data-End"),
        "wide_mode": assembly("lda #42\nrts\nStart: lda End-Start\nEnd: .byte 0"),
        "carry": assembly("Start: lda #42\nrts\n.word "+",".join(["Start"]*64)),
        "too_many": assembly("Start: lda #42\nrts\n.word "+",".join(["Start"]*65)),
    }

    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize relocation workflow", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """ + (f"lda parser_helpers_bank\n+assert_a {2 if backed else 255}" if hosted else ""))
        build("prelude")
        build("small")
        check("small canonical operand bytes and width-specific relocation records", """
            lda magic+2
            +assert_a object_image_relocation
            lda m_relocs
            +assert_a 6
            lda object+1
            +assert_a 6
            lda object+2
            +assert_a 0
            lda object+3
            +assert_a 30
            lda object+4
            +assert_a 0
            lda object+5
            +assert_a 26
            lda object+7
            +assert_a 30
            lda object+14
            +assert_a 0
            lda imports+7
            +assert_a 14
            lda imports+8
            +assert_a rel_image_high
            lda module_pages+1
            sta $0813
        """)
        run(42)
        check("poison the old execution page after parking both DLLs", """
            lda $0813
            sta .clear+2
            jsr park_library
            ldy #0
            lda #$a5
        .clear:
            sta $ff00,y
            iny
            bne .clear
        """)
        run(42)
        check("restore at a different base and reapply the one-byte high fixup", """
            lda module_pages+1
            cmp $0813
            bne +
            lda #$ff
            jmp fixture_assert_failed
        +   sta .linked+2
        .linked:
            lda $ff0e
            cmp module_pages+1
            beq +
            lda #$ff
            jmp fixture_assert_failed
        +
        """)
        for invalid in ("bad_add", "bad_subtract", "bad_before", "bad_after", "bad_narrow",
                        "bad_indirect", "missing"):
            build(invalid, 2)
        run(42)
        build("wide")
        check("a two-byte relocation writes through a code page boundary", """
            lda magic+2
            +assert_a object_image_relocation+1
            lda object+254
            +assert_a $ad
            lda object+255
            +assert_a 17
            lda object_extension
            +assert_a 1
            lda object_extension+2
            +assert_a 1
            lda imports+3
            +assert_a 255
            lda imports+4
            +assert_a rel_image_word
        """)
        run(49)
        check("wide DLL is also restorable from its REU image", "jsr park_library")
        run(49)
        build("high_at_end")
        run(42)
        build("offset_zero")
        check("a data-word fixup can start at zero", """
            lda imports+1
            +assert_a 0
            lda imports+2
            +assert_a rel_image_word
        """)
        build("negative_diff")
        check("a negative label difference is a constant signed word", """
            lda object+3
            +assert_a $fd
            lda object+4
            +assert_a $ff
            lda m_relocs
            +assert_a 0
        """)
        build("wide_mode")
        run(42)
        check("an address depending on a label difference has stable width", """
            lda object+3
            +assert_a $ad
            lda object+4
            +assert_a 3
        """)
        build("carry")
        check("retain all 64 canonical relocation records", "lda m_relocs\n+assert_a 64")
        build("too_many", 3)
        run(42)

    unit_workflow(tmp, "standalone assembly image relocations", fixtures, scenario,
                  cycle_limit=18_000_000)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS assembly image relocations with compiler backing", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                  cycle_limit=18_000_000)
    unit_workflow(tmp, "ReadyOS assembly image relocations without a compiler bank", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                  cycle_limit=32_000_000)


def assembly_branch_sources():
    def unit(body):
        return (
            "assembly unit Relaxed; interface function Value: byte;\n"
            "implementation function Value: byte;\n" + body + "\n.endroutine\nend.\n"
        )

    def pad(size):
        return ".byte " + ",".join(["0"]*size) + "\n"

    short = unit("lda #0\n.beq Done\n" + pad(127) + "Done: lda #42")
    wide = unit("lda #0\n.beq Done\n" + pad(128) + "Done: lda #42")
    cascade = unit("lda #0\n.bne Near\n.beq Far\n" + pad(125) + "Near: .byte 0,0,0\nFar: lda #42")
    backwards = unit("Start: lda #42\nrts\n" + pad(124) + ".bpl Start")
    backward_short = unit("Start: lda #42\nrts\n" + pad(123) + ".bpl Start")
    edges = unit("clv\njmp Work\n" + pad(251) + "Work: .bvc Far\n" + pad(128) + "Far: lda #42")
    conditions = ("bcc", "bcs", "beq", "bmi", "bne", "bpl", "bvc", "bvs")
    matrix = unit("lda #42\nrts\n" + "".join(f".{op} Far\n" for op in conditions) + pad(128) + "Far: nop")
    return {
        "prelude": "unit Prelude; interface function Value: byte; "
                   "implementation function Value: byte; begin Value := 17 end; end.",
        "overflow_flag": unit("clc\nlda #$7f\nadc #1\n.bvs Far\n" + pad(128)
                              + "Far: bvc Bad\nlda #42\nrts\nBad: lda #0"),
        "short": short,
        "short_126": short.replace(pad(127), pad(126)),
        "backward_127": backward_short.replace(pad(123), pad(122)),
        "too_many_fixups": unit(".bne Done\n.word "+",".join(["Done"]*64)+"\nDone: lda #42"),
        "wide": wide,
        "cascade": cascade,
        "backwards": backwards,
        "backward_short": backward_short,
        "edges": edges,
        "matrix": matrix,
        "too_large": unit(".bne Done\n"+pad(505)+"Done: nop"),
        "missing": cascade.replace(".beq Far", ".beq Missing"),
        "strict_stays_strict": cascade.replace(".bne Near", "bne Near"),
        "max_sites": unit((".bne Done\n"*40) + "Done: lda #42"),
        "too_many": unit((".bne Done\n"*41) + "Done: lda #42"),
    }


def assembly_relaxation_workflow(tmp):
    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize branch layout workflow", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """ + (f"lda parser_helpers_bank\n+assert_a {2 if backed else 255}" if hosted else ""))
        build("prelude")
        build("short_126")
        check("forward +126 stays short", "lda object+3\n+assert_a 126")
        build("short")
        check("forward +127 stays a two-byte branch", """
            lda object+2
            +assert_a $f0
            lda object+3
            +assert_a 127
            lda m_relocs
            +assert_a 0
        """)
        check("layout borrowed the low execution pages", "lda module_pages\n+assert_a 0")
        run(42)
        select(0)
        run(17)
        build("wide")
        check("forward +128 widens to inverse condition and JMP", """
            lda object+2
            +assert_a $d0
            lda object+3
            +assert_a 3
            lda object+4
            +assert_a $4c
            lda object+5
            +assert_a 135
            lda m_relocs
            +assert_a 1
        """)
        run(42)
        build("cascade")
        check("widening the second site forces the first to grow on a later pass", """
            lda object+2
            +assert_a $f0
            lda object+5
            +assert_a 137
            lda object+7
            +assert_a $d0
            lda object+10
            +assert_a 140
            lda m_relocs
            +assert_a 2
        """)
        run(42)
        build("strict_stays_strict", 2)
        build("missing", 2)
        build("too_large", 3)
        build("too_many_fixups", 3)
        build("too_many", 3)
        run(42)
        build("max_sites")
        run(42)
        build("backward_127")
        check("backward -127 stays short", "lda object+126\n+assert_a $81")
        build("backward_short")
        check("backward -128 stays short", "lda object+127\n+assert_a $80")
        build("backwards")
        check("backward -129 widens and encodes target zero", """
            lda object+127
            +assert_a $30
            lda object+128
            +assert_a 3
            lda object+129
            +assert_a $4c
            lda object+130
            +assert_a 0
        """)
        run(42)
        build("edges")
        check("widened branch crosses the page and relocates its JMP", """
            lda object+255
            +assert_a $70
            lda object_extension
            +assert_a 3
            lda object_extension+1
            +assert_a $4c
            lda object_extension+2
            +assert_a 132
            lda object_extension+3
            +assert_a 1
        """)
        run(42)
        check("release and reapply cross-page fixups", "jsr park_library")
        run(42)
        build("overflow_flag")
        run(42)
        build("matrix")
        check("all conditions use their exact inverse and the same skip width", "\n".join(
            f"lda object+{3+5*i}\n+assert_a {opcode}\nlda object+{4+5*i}\n+assert_a 3"
            for i, opcode in enumerate((0xb0, 0x90, 0xd0, 0x10, 0xf0, 0x30, 0x70, 0x50))))
        run(42)

    fixtures = assembly_branch_sources()
    unit_workflow(tmp, "standalone relaxable assembly branches", fixtures, scenario,
                       cycle_limit=24_000_000)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, "ReadyOS relaxable assembly branches with compiler backing", fixtures,
                       lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                       cycle_limit=24_000_000)
    unit_workflow(tmp, "ReadyOS relaxable assembly branches without a compiler bank", fixtures,
                       lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                       cycle_limit=38_000_000)


def assembly_abi_matrix(tmp, label, fixtures, exercise, *, cycle_limit=24_000_000):
    def scenario(check, build, run, select, *, hosted=False, backed=True):
        if hosted and backed:
            readyos_compiler_bank_fixture(check)
        check("initialize assembly ABI workflow", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """ + (f"lda parser_helpers_bank\n+assert_a {2 if backed else 255}" if hosted else ""))
        exercise(check, build, run, select, hosted, backed)

    unit_workflow(tmp, f"standalone {label}", fixtures, scenario, cycle_limit=cycle_limit)
    hosted = PRG.with_name("runtimepascal-readyos.prg")
    unit_workflow(tmp, f"ReadyOS backed {label}", fixtures,
                  lambda *args: scenario(*args, hosted=True), image=hosted, reu_kib=256,
                  cycle_limit=cycle_limit)
    unit_workflow(tmp, f"ReadyOS bankless {label}", fixtures,
                  lambda *args: scenario(*args, hosted=True, backed=False), image=hosted,
                  cycle_limit=cycle_limit+14_000_000)


def assembly_macro_workflow(tmp):
    sample = (ROOT / "examples/asmmac.pas").read_text()
    branch_source = """assembly unit MacLabel; interface function Value: byte;
implementation function Value: byte;
    lda #22
""" + "    .mcall AddOne\n" * 20 + """    rts
    .macro AddOne
        .bne @@AddIt
        lda #128
        @@AddIt: clc
        adc #1
    .endmacro
.endroutine
end.
"""
    initialized = r"""assembly unit MacInit; interface function Value: word;
implementation var Items: array[2] of word = ($1200, $1234);
function Value: word;
    .mcall Read, #1
    .return
    .macro Read 1
        .loadref @Items[\1]
    .endmacro
.endroutine
end.
"""
    grouped = r"""assembly unit MacGroup; interface function Value: byte;
implementation function Value: byte;
    lda #42
    rts
    .mcall Load, ($fe,x)
.endroutine
procedure Defs;
    rts
    .macro Load 1
        lda \1
    .endmacro
.endroutine
end.
"""
    error_source = sample.replace(r".call Math.Add, Total, \1", r"bog \1")
    late_error = branch_source.replace("    rts", "    .mcall Oops\n    rts").replace(
        ".endroutine", "    .macro Oops\n        bog\n    .endmacro\n.endroutine")
    fixtures = {
        "math": (ROOT / "examples/abimath.pas").read_text(),
        "sample": sample,
        "bad_count": sample.replace("#20, #21", "#20"),
        "extra_arg": sample.replace("#20, #21", "#20, #21, #22"),
        "empty_arg": sample.replace("#20, #21", ", #21"),
        "bad_slot": sample.replace(r"Add, \2", r"Add, \3"),
        "bad_name": sample.replace(".mcall AddPair", ".mcall Missing"),
        "duplicate": sample.replace(".macro Add 1", ".macro AddPair 1"),
        "cycle": sample.replace(r".call Math.Add, Total, \1", r".mcall AddPair, \1, \1"),
        "unclosed": sample.replace(".endmacro", "; comment", 1),
        "mapped": error_source,
        "late_mapped": late_error,
        "labels": branch_source,
        "reserved": branch_source.replace("lda #22", "lda #22\n__00: nop"),
        "inner_underscore": branch_source.replace("lda #22", "lda #22\na__b: nop"),
        "quoted": sample.replace("#20, #21", "#','-24, #21"),
        "initialized": initialized,
        "grouped": grouped,
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("math")
        build("sample")
        run(42, word=True)
        for bad in ("bad_count", "extra_arg", "empty_arg", "bad_slot", "bad_name",
                    "duplicate", "cycle", "unclosed", "reserved"):
            build(bad, 2)
        for bad, text, invocation in (("mapped", error_source, ".mcall AddPair"),
                                      ("late_mapped", late_error, ".mcall Oops")):
            build(bad, 2)
            definition = text.index("bog")
            call = text.index(invocation)
            check("diagnostic retains both original definition and outer call", f"""
                lda error_at
                +assert_a <{definition}
                lda error_at+1
                +assert_a >{definition}
                lda source_error_offset
                +assert_a <{call}
                lda source_error_offset+1
                +assert_a >{call}
                lda source_diagnostic
                +assert_a 1
            """)
        select(1)
        run(42, word=True)
        build("quoted")
        run(42, word=True)
        build("labels")
        run(42)
        check("release expanded and ordinary code", "jsr park_library")
        run(42)
        build("inner_underscore")
        run(42)
        build("initialized")
        run(0x1234, word=True)
        build("grouped")
        check("grouped argument retains its comma and resolves across bodies", """
            lda object+3
            +assert_a $a1
            lda object+4
            +assert_a $fe
        """)
        run(42)

    assembly_abi_matrix(tmp, "macro arguments, hygiene and source diagnostics", fixtures, exercise)


def assembly_macro_control_workflow(tmp):
    source = (ROOT / "examples/asmctl.pas").read_text()
    fixtures = {
        "controls": source,
        "unclosed": source.replace("        .endif\n    .endmacro", "    .endmacro"),
        "unmatched": source.replace("    .macro AddSome 1", "    .macro AddSome 1\n        .else"),
        "false_assert": source.replace(".assert Enabled", ".assert 0"),
        "unknown": source.replace(".if Disabled", ".if Unresolved"),
        "repeat_size": source.replace(".repeat Count", ".repeat 256"),
        "control_budget": source.replace(".assert Enabled",
             ".repeat 255\n.repeat 255\n.assert 1\n.endrep\n.endrep"),
        "outside": source.replace(".mcall AddSome, #7", ".if Enabled\n.mcall AddSome, #7\n.endif"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        check("mark all three control pages before compilation", """
            ldy #0
        -   !for page, 0, asm_macro_control_pages-1 {
                tya
                eor #$a3+page
                sta asm_macro_control_ram+$100*page,y
            }
            iny
            bne -
        """)
        verify = """
            ldy #0
        -   !for page, 0, asm_macro_control_pages-1 {
                tya
                eor #$a3+page
                cmp asm_macro_control_ram+$100*page,y
                beq +
                jmp fixture_assert_failed
            +
            }
            iny
            bne -
        """
        build("controls")
        check("successful prepass restores its loan", verify)
        run(42)
        for bad in ("unclosed", "unmatched", "false_assert", "unknown"):
            build(bad, 2)
            check("bad control syntax restores its loan", verify)
        build("repeat_size", 3)
        build("control_budget", 3)
        check("control work limit restores its loan", verify)
        select(0)
        run(42)
        build("outside")
        run(42)

    assembly_abi_matrix(tmp, "macro conditional and repeat control", fixtures, exercise)


def assembly_frames_workflow(tmp):
    module = (ROOT / "examples/asmframe.pas").read_text()
    fixtures = {
        "frames": module,
        "caller": unit("Caller", "Frames.Mix($1234, $fedc, $ffff)").replace(": byte", ": word"),
        "last": unit("LastUse", "Frames.Last(0, 255, 256)").replace(": byte", ": word"),
        "flag": ("unit FlagUse; interface function Value: byte; implementation var n: byte; function Value: byte; "
                 "begin Frames.Idle(); if Frames.Flag() then n := 42 else n := 0; Value := n end; end."),
        "bad_branch": module.replace("    pha\n    .loadarg b", "    beq Done\n    pha\nDone: .loadarg b"),
        "bad_pop": module.replace("    pha\n    .loadarg b", "    pla\n    .loadarg b"),
        "bad_frame": module.replace("    .local Saved: word", "    lda #1\n    .local Saved: word"),
        "bad_return": module.replace("    .load Saved\n    .return", "    .load Saved\n    rts"),
        "unknown_depth": module.replace("    .depth 0\n", ""),
    }

    def check_restored_buffers(check):
        check("bankless ABI tool restores all borrowed pages", """
            lda asm_buffer_loan
            +assert_a 0
            ldy #0
        -   !for page, 0, (asm_abi_end-asm_abi_ram)/$100-1 {
                tya
                eor #$a3+page
                cmp asm_abi_ram+$100*page,y
                beq +
                jmp fixture_assert_failed
            +
            }
            iny
            beq +
            jmp -
        +
        """)

    def exercise(check, build, run, select, hosted, backed):
        if hosted and not backed:
            check("mark all bankless buffer pages", """
                ldy #0
            -   !for page, 0, (asm_abi_end-asm_abi_ram)/$100-1 {
                    tya
                    eor #$a3+page
                    sta asm_abi_ram+$100*page,y
                }
                iny
                bne -
            """)
        build("frames")
        if hosted and not backed:
            check_restored_buffers(check)
        check("canonical framed module uses the shared stack-guard relocation", """
            lda m_relocs
            +assert_a 3
            lda object
            +assert_a $20
            lda imports+2
            +assert_a rel_stack_guard
        """)
        build("caller")
        run(0xfedc, word=True)
        build("last")
        run(256, word=True)
        build("flag")
        run(42)

        check("third word crosses the hardware-stack wrap", """
            php
            sei
            tsx
            stx $0818
            ldx #4
            txs
            lda #$aa
            pha
            pha
            pha
            pha
            lda #$79
            pha
            lda #$c8
            pha
            jsr gates+3
            tay
            stx $0819
            tsx
            stx $081a
            ldx $0818
            txs
            plp
            tya
            +assert_a $79
            lda $0819
            +assert_a $c8
            lda $081a
            +assert_a $fe
        """)
        check("low stack rejects the frame and preserves the caller's stack", """
            php
            sei
            tsx
            stx $0818
            ldx #$4d
            txs
            lda #0
            !for byte, 0, 5 {
                pha
            }
            jsr gates
            tsx
            stx $081a
            ldx $0818
            txs
            plp
            lda $081a
            +assert_a $47
            lda last_error
            +assert_a err_stack
            lda #0
            sta last_error
        """)
        build("bad_branch", 2)
        build("bad_pop", 2)
        build("bad_frame", 2)
        build("bad_return", 2)
        build("unknown_depth", 2)
        if hosted and not backed:
            check_restored_buffers(check)
        select(1)
        run(0xfedc, word=True)

    assembly_abi_matrix(tmp, "assembly frames and parameters", fixtures, exercise)


def assembly_calls_workflow(tmp):
    math = (ROOT / "examples/abimath.pas").read_text()
    bridge = (ROOT / "examples/asmcall.pas").read_text()
    nested = """assembly unit Nested;
interface
function Value: word;
implementation
function Value:word;
    ; Decimal arithmetic is permitted between ABI boundaries.
    sed
    lda #$19
    clc
    adc #1
    cmp #$20
    cld
    bne Failed
    .call Bridge.Echo, #$edca, #$1133
    .return
Failed:
    lda #0
    tax
    .return
.endroutine
end.
"""
    fixtures = {
        "rival": math.replace("unit Math;", "unit Rival;"),
        "ambiguous": bridge.replace("uses Math;", "uses Math, Rival;"),
        "replacement": math.replace("a + b", "a + b + 2"),
        "math": math,
        "bridge": bridge,
        "nested": nested,
        "caller": unit("Caller", "Nested.Value() + 1").replace(": byte", ": word"),
        "prepped": bridge.replace(
            "    .call Math.Idle\n    .loadarg a\n    .prepare\n    lda #1\n    .prepbyte\n    .callprep Forward\n",
            "",
        ),
        "missing": bridge.replace(".call Sum, a, b", ".call Missing, a, b"),
        "bad_arity": bridge.replace(".call Sum, a, b", ".call Sum, a"),
        "extra_arg": bridge.replace(".call Sum, a, b", ".call Sum, a, b, #1"),
        "wrong_alias": bridge.replace("function Sum(a, b: word): word", "function Sum(a, b: word): byte"),
        "bad_prepared": bridge.replace("    .loadarg b\n    .prepare\n", ""),
        "bad_pending": bridge.replace("    .callprep Add", "    jsr $ffd2\n    .callprep Add"),
        "cycle": bridge.replace(".call Sum, a, b", ".call Echo, a, b"),
    }

    def exercise(check, build, run, select, hosted, backed):
        build("math")
        build("bridge")
        run(0xffec, word=True)
        build("nested")
        run(0xedcb, word=True)
        build("caller")
        run(0xedcc, word=True)
        build("prepped")
        select(2)
        run(0xfefd, word=True)
        build("missing", 2)
        build("bad_arity", 2)
        build("extra_arg", 2)
        build("wrong_alias", 4)
        build("bad_prepared", 2)
        build("bad_pending", 2)
        build("cycle", 7)
        build("rival")
        build("ambiguous", 20)
        build("replacement")
        select(3)
        run(0xff00, word=True)
        check("park active code", "jsr park_library")
        select(2)
        run(0xfeff, word=True)

    assembly_abi_matrix(tmp, "mixed-language assembly calls", fixtures, exercise)


def assembly_cross_language_replacement_workflow(tmp):
    pascal = """unit Swap;
interface
function Pad: byte;
function Value: word;
implementation
var Counter: reu word = $0100;
function Pad: byte; begin Pad := 11 end;
function Value: word;
begin
    Counter := Counter + 1;
    Value := Counter
end;
end.
"""
    native = """assembly unit Swap;
interface
function Pad: byte;
function Value: word;
function Extra: byte;
implementation
var Counter: reu word = $0200;
function Pad: byte;
    lda #11
    rts
    .byte 1, 2, 3, 4, 5, 6, 7, 8
.endroutine
function Value: word;
    .loadvar Counter
    clc
    adc #1
    bcc Save
    inx
Save:
    .storevar Counter
    .loadvar Counter
    .return
.endroutine
function Extra: byte;
    lda #42
    rts
.endroutine
end.
"""
    assembly_caller = """assembly unit AsmPeer;
interface function Value: word;
implementation function Value: word;
    .call Swap.Value
    clc
    adc #2
    bcc Done
    inx
Done:
    .return
.endroutine
end.
"""
    pascal_again = pascal.replace("$0100", "$0300").replace(
        "implementation", "function Extra: byte;\nimplementation", 1
    ).replace("end.\n", "function Extra: byte; begin Extra := 42 end;\nend.\n", 1)
    fixtures = {
        "pascal": pascal,
        "native": native,
        "pascal_again": pascal_again,
        "pascal_peer": unit("PasPeer", "Swap.Value() + 1").replace(": byte", ": word"),
        "assembly_peer": assembly_caller,
        "invalid": native.replace(".loadvar Counter", ".loadvar Missing", 1),
        "wrong_type": native.replace("function Value: word", "function Value: byte"),
        "reorder": native.replace("function Pad: byte;\nfunction Value: word;",
                                  "function Value: word;\nfunction Pad: byte;", 1),
        "remove": native.replace("function Extra: byte;\n", "", 1).replace(
            "function Extra: byte;\n    lda #42\n    rts\n.endroutine\n", "", 1),
    }
    fixtures.update({f"filler_{number}": unit(f"Extra{number}", str(number))
                     for number in range(5)})

    def exercise(check, build, run, select, hosted, backed):
        build("pascal")
        check("remember the original provider entry offset", "lda exports+19\nsta $081c")
        build("pascal_peer")
        build("assembly_peer")
        for number in range(5):
            build(f"filler_{number}")
        check("all slots are occupied and consumers have independent fingerprints", """
            lda module_count
            +assert_a max_modules
            lda module_sum+1
            sta $0818
            lda module_sum_hi+1
            sta $0819
            lda module_sum+2
            sta $081a
            lda module_sum_hi+2
            sta $081b
        """)
        select(1)
        run(0x0102, word=True)
        select(2)
        run(0x0104, word=True)
        check("park state and poison the provider's previous execution bytes", """
            lda module_pages
            bne +
            jmp fixture_assert_failed
        +   sta .poison+2
            sta $081d
            jsr park_library
            lda #$02
            ldy #7
        .poison:
            sta $ff00,y
            dey
            bpl .poison
        """)
        select(3)
        run(0)
        select(2)
        run(0x0105, word=True)
        check("the provider restored at a changed execution address", """
            lda module_pages
            cmp $081d
            bne +
            jmp fixture_assert_failed
        +
        """)
        build("native")
        check("compatible replacement appends an export and moves a live entry", """
            lda m_exports
            +assert_a 3
            lda exports+19
            cmp $081c
            bne +
            jmp fixture_assert_failed
        +
        """)
        select(1)
        run(0x0202, word=True)
        build("invalid", 2)
        select(2)
        run(0x0204, word=True)
        build("wrong_type", 4)
        select(1)
        run(0x0204, word=True)
        build("reorder", 4)
        select(2)
        run(0x0206, word=True)
        build("remove", 4)
        select(1)
        run(0x0206, word=True)
        build("pascal_again")
        select(2)
        run(0x0303, word=True)
        select(1)
        run(0x0303, word=True)
        check("both original consumers remain published after both language replacements", """
            lda module_count
            +assert_a max_modules
            lda module_sum+1
            cmp $0818
            bne .bad
            lda module_sum_hi+1
            cmp $0819
            bne .bad
            lda module_sum+2
            cmp $081a
            bne .bad
            lda module_sum_hi+2
            cmp $081b
            beq +
        .bad:
            jmp fixture_assert_failed
        +
        """)

    assembly_abi_matrix(tmp, "cross-language replacement with a full library", fixtures, exercise)


def assembly_owned_state_workflow(tmp):
    assembly = (ROOT / "examples/asmstate.pas").read_text()
    caller = """unit ReadBack;
interface
function Value: word;
implementation
function Value: word;
begin
  Value := AsmState.Count + AsmState.Value()
end;
end.
"""
    readback = """unit SetCount;
interface
function Value: word;
implementation
function Value: word;
begin
  AsmState.Count := $1120;
  Value := AsmState.Value() + AsmState.Count
end;
end.
"""
    fixtures = {
        "state": assembly,
        "caller": caller,
        "setter": readback,
        "remote": unit("ReadFar", "AsmState.RemoteV()").replace(": byte", ": word"),
        "other": assembly.replace("AsmState", "Other"),
        "other_value": unit("OtherRun", "Other.Value()").replace(": byte", ": word"),
        "other_remote": unit("ReadOth", "Other.RemoteV()").replace(": byte", ": word"),
        "bad": assembly.replace(".loadvar Remote", ".loadvar Missing", 1),
        "bad_ref": assembly.replace("Remote: reu word = $fe05", "Remote: ^word = nil"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("state")
        build("caller")
        run(0x0201, word=True)
        run(0x0203, word=True)
        build("setter")
        run(0x2242, word=True)
        check("park state DLL", "jsr park_library")
        select(1)
        run(0x2243, word=True)
        build("bad", 2)
        build("bad_ref", 25)
        select(1)
        run(0x2245, word=True)
        build("remote")
        run(0xfe0a, word=True)
        build("other")
        build("other_value")
        run(0x101, word=True)
        build("other_remote")
        run(0xfe06, word=True)
        select(3)
        run(0xfe0a, word=True)
        build("state")
        select(3)
        run(0xfe05, word=True)

    assembly_abi_matrix(tmp, "assembly-owned and exported scalar state", fixtures, exercise)


def assembly_initializer_reachability_workflow(tmp):
    source = (ROOT / "examples/triminit.pas").read_text()
    keep = source.replace("    .local Saved: word", "    .local Saved: word\n    .keep Omitted", 1)
    hole = """assembly unit TrimHole; interface function Value: byte;
implementation
type Shape = record Count: word; Shade: byte end;
var First: array[2] of byte = (15, 16);
var Drop: Shape = ($face, 70);
var Last: array[2] of byte = (42, 43);
function Value: byte;
    .loadref First, #0
    .loadref Last, #0
    .return
.endroutine
end.
"""
    fixtures = {
        "hole": hole,
        "trim": source,
        "getter": unit("ReadTrim", "TrimInit.Pub + TrimInit.FarV()").replace(": byte", ": word"),
        "raw": source.replace("    .loadref Cells, #1", "    .load Saved", 1),
        "keep": keep,
        "keep_small": keep.replace("array[255]", "array[3]").replace("array[253]", "array[3]"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("trim")
        check("only retained scalar slots and the crossing array slice are initialized", """
            lda initial_count
            +assert_a 3
            lda initial_work
            +assert_a $cd
            lda initial_work+1
            +assert_a $ab
            lda initial_work+2
            +assert_a 0
            lda initial_work+3
            +assert_a 0
            lda initial_work+state_width+4
            +assert_a 0
            lda initial_work+state_width+5
            +assert_a 0
            lda initial_work+6
            +assert_a $13
            lda initial_work+7
            +assert_a $57
            lda initial_work+state_width+8
            +assert_a $ff
            lda array_init_offset
            +assert_a $ff
            lda array_init_length
            +assert_a 4
            lda array_init_high
            +assert_a 0
            lda array_data_ram
            +assert_a 0
            lda array_data_ram+$ff
            +assert_a $ef
            lda array_upper_ram
            +assert_a $be
            lda array_upper_ram+3
            +assert_a 0
        """)
        run(0x1234, word=True)
        build("getter")
        run(0xaccc, word=True)
        check("release linked code", "jsr park_library")
        run(0xaccc, word=True)
        build("raw")
        check("the dead Array import and its payload disappear together", """
            lda m_imports
            +assert_a 0
            lda array_init_length
            +assert_a 0
            lda array_init_high
            +assert_a 0
        """)
        run(0x5713, word=True)
        build("keep", 3)
        run(0x5713, word=True)
        build("keep_small")
        check("explicitly retained code also retains its scalar and array state", """
            lda initial_count
            +assert_a 5
            lda initial_work+2
            +assert_a $ad
            lda initial_work+state_width+4
            +assert_a $ce
            lda array_init_offset
            +assert_a 0
            lda array_data_ram
            +assert_a 11
            lda array_data_ram+7
            +assert_a 33
        """)
        run(0x1234, word=True)
        select(1)
        run(0xaccc, word=True)
        build("hole")
        check("dead record bytes clear inside the retained aggregate image", """
            lda current_slot
            +assert_a 2
            lda array_init_length
            +assert_a 7
            lda array_data_ram+$200+2
            +assert_a 0
            lda array_data_ram+$200+3
            +assert_a 0
            lda array_data_ram+$200+4
            +assert_a 0
        """)
        run(42)

    assembly_abi_matrix(tmp, "assembly initializer reachability", fixtures, exercise)


def assembly_external_state_workflow(tmp):
    owner = """unit Owner;
interface
var Count: word = $10a0;
var On: boolean = false;
implementation
end.
"""
    direct = """assembly unit Direct;
interface
function Value: word;
implementation
function Value: word;
    .loadvar Owner.Count
    clc
    adc #2
    bcc Save
    inx
Save:
    .storevar Owner.Count
    lda #$80
    .storevar Owner.On
    .loadvar Owner.On
    cmp #1
    bne Bad
    .loadvar Owner.Count
    .return
Bad:
    lda #0
    tax
    .return
.endroutine
end.
"""
    alias = direct.replace("Direct;", "Alias;").replace(
        "implementation\n", "implementation\nvar Counter: word; external Owner.Count;\n"
        "var Flag: boolean; external Owner.On;\n"
    ).replace(".loadvar Owner.Count", ".loadvar Counter").replace(".storevar Owner.Count", ".storevar Counter"
    ).replace(".loadvar Owner.On", ".loadvar Flag").replace(".storevar Owner.On", ".storevar Flag")
    fixtures = {
        "owner": owner,
        "direct": direct,
        "alias": alias,
        "readback": unit("ReadBack", "Owner.Count").replace(": byte", ": word"),
        "bad_alias": alias.replace("Counter: word", "Counter: byte"),
        "missing": direct.replace("Owner.Count", "Owner.Missing", 1),
        "replacement": owner.replace("$10a0", "$12ff"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("owner")
        build("direct")
        run(0x10a2, word=True)
        build("alias")
        run(0x10a4, word=True)
        build("readback")
        run(0x10a4, word=True)
        build("bad_alias", 4)
        build("missing", 2)
        check("release all linked copies", "jsr park_library")
        select(1)
        run(0x10a6, word=True)
        select(2)
        run(0x10a8, word=True)
        build("replacement")
        select(1)
        run(0x1301, word=True)
        select(3)
        run(0x1301, word=True)

    assembly_abi_matrix(tmp, "assembly imports of typed DLL state", fixtures, exercise)


def assembly_reference_forwarding_workflow(tmp):
    forward = (ROOT / "examples/asmrefs.pas").read_text()
    caller = (ROOT / "examples/refuse.pas").read_text()
    fixtures = {
        "pointers": (ROOT / "examples/ptrsink.pas").read_text(),
        "arrays": (ROOT / "examples/arrmath.pas").read_text(),
        "strings": (ROOT / "examples/wrapstr.pas").read_text(),
        "forward": forward,
        "caller": caller,
        "byte": unit("ReadOne", "AsmRefs.ReadB(@flag)").replace(
            "implementation ", "implementation var flag: byte = 42; "
        ),
        "nil": unit("ReadNil", "AsmRefs.ReadB(nil)"),
        "unused_ref": """assembly unit Untouch;
interface function Value(var items: array of byte): byte;
implementation function Value(var items: array of byte): byte;
    lda #42
.endroutine
end.
""",
        "wrong_kind": forward.replace("PtrSink.Put, n, #3, p", "PtrSink.ReadOr, p"),
        "forged": forward.replace(".prepref p", ".prepbyte", 1),
        "out_of_order": forward.replace(".prepref p", ".prepref p\n    .prepare", 1),
        "raw_read": forward.replace(".prepref p", ".loadarg p", 1),
        "wrong_slot": forward.replace(".prepref bytes", ".prepref step"),
        "no_helper": forward.replace("    .call WrapStr.Frame, text\n    .return", "    lda #0\n    tax"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("pointers")
        build("arrays")
        build("strings")
        build("forward")
        build("caller")
        run(275, word=True)
        build("byte")
        run(42)
        build("nil")
        run(7)
        build("wrong_kind", 2)
        build("forged", 2)
        build("out_of_order", 2)
        build("raw_read", 2)
        build("wrong_slot", 2)
        check("release forwarding module and all providers", "jsr park_library")
        select(4)
        run(285, word=True)
        build("unused_ref")
        build("no_helper")

    assembly_abi_matrix(tmp, "assembly forwards typed references", fixtures, exercise)


def assembly_reference_access_workflow(tmp):
    pointer = (ROOT / "examples/asmptr.pas").read_text()
    aggregate = (ROOT / "examples/asmagg.pas").read_text()
    bounds = """assembly unit AsmBound;
interface
procedure Probe(index: word; var items: array of byte);
implementation
procedure Probe(index: word; var items: array of byte);
    .loadref items, index
    lda #42
    .storeref items, #0
    .return
.endroutine
end.
"""
    ptr_use = """unit PtrUse;
interface
function Value: word;
implementation
var n: word = $12ff;
var b: byte = 41;
var score: word;
function Value: word;
begin
    AsmPtr.IncW(@n);
    AsmPtr.IncB(@b);
    if b = 42 then score := n else score := 0;
    Value := score
end;
end.
"""
    arr_use = """unit ArrUse;
interface
function Value: word;
implementation
var padding: array[255] of byte;
var cells: array[2] of word = ($feff, $8342);
function Value: word;
begin
    Value := AsmAgg.Add(0, cells)
end;
end.
"""
    str_use = """unit StrUse;
interface
function Value: byte;
implementation
var message: string[8] = 'AB';
function Value: byte;
begin
    Value := AsmAgg.Change(message)
end;
end.
"""
    invalid = """unit BadUse;
interface
function Value: byte;
function Read: byte;
implementation
var cells: array[2] of byte = (23, 44);
function Value: byte;
begin
    AsmBound.Probe(2, cells);
    Value := 0
end;
function Read: byte;
begin
    Read := cells[0]
end;
end.
"""
    nil = """unit NilUse;
interface
function Value: byte;
implementation
function Value: byte;
begin
    AsmPtr.IncB(nil);
    Value := 42
end;
end.
"""
    fixtures = {
        "pointer": pointer,
        "aggregate": aggregate,
        "bounds": bounds,
        "ptr_use": ptr_use,
        "arr_use": arr_use,
        "str_use": str_use,
        "nil": nil,
        "invalid": invalid,
        "missing_index": aggregate.replace(".loadref items, index", ".loadref items", 1),
        "scalar_as_ref": aggregate.replace(".loadref items, index", ".loadref index, #0", 1),
        "bad_string": str_use.replace("'AB'", "'A'"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        def runtime_error(symbol):
            check(f"Run reports {symbol}", f"""
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a {symbol}
        """)
        build("pointer")
        build("aggregate")
        build("ptr_use")
        run(0x1300, word=True)
        build("arr_use")
        check("word element starts on last byte of its first arena page",
              "lda array_base_by_var+1\n+assert_a $ff")
        run(0xff00, word=True)
        build("str_use")
        run(90)
        build("nil")
        runtime_error("err_pointer_range")
        build("bounds")
        build("invalid")
        runtime_error("err_array_range")
        check("a pending bounds error suppresses the subsequent valid write", """
        lda #0
        sta run_arg_bytes
        lda #1
        jsr run_export
        bcc +
        jmp done
    +   +assert_a 23
    """)
        build("bad_string")
        runtime_error("err_array_range")
        build("missing_index", 2)
        build("scalar_as_ref", 2)
        check("park both checked helper modules and their users", "jsr park_library")
        select(3)
        run(0xff01, word=True)
        select(4)
        build("str_use")
        run(90)

    assembly_abi_matrix(tmp, "assembly checked borrowed reference access", fixtures, exercise)


def assembly_owned_capture_workflow(tmp):
    pointer = (ROOT / "examples/ownpoint.pas").read_text()
    aggregate = (ROOT / "examples/ownagg.pas").read_text()
    elements = (ROOT / "examples/owncells.pas").read_text()
    byte_array = """assembly unit OwnBytes;
interface function Value: byte;
implementation
var Cells: array[2] of byte = (23, 44);
function Value: byte;
    .call PtrSink.ReadB, @Cells[#1]
    clc
    adc #1
    .storeref Cells, #1
    .loadref Cells, #1
    .return
.endroutine
end.
"""
    fixtures = {
        "ptrsink": (ROOT / "examples/ptrsink.pas").read_text(),
        "arrmath": (ROOT / "examples/arrmath.pas").read_text(),
        "wrapstr": (ROOT / "examples/wrapstr.pas").read_text(),
        "pointer": pointer,
        "aggregate": aggregate,
        "elements": elements,
        "byte_array": byte_array,
        "extended": elements.rjust(5375),
        "missing_bracket": elements.replace("@Cells[#0]", "@Cells[#0", 1),
        "letter": unit("ReadText", "OwnAgg.TextLen()").replace(": byte", ": word"),
        "wrong_pointer": pointer.replace(".setptr Handle, @Number", ".setptr Handle, @Cell"),
        "reu_pointer": pointer.replace("@Number", "@Remote", 1),
        "cast_pointer": pointer.replace(".loadvar Number", ".loadvar Handle"),
        "bad_aggregate": aggregate.replace(".loadref Cells, #0", ".loadref Cells"),
        "wrong_shape": aggregate.replace(".call ArrMath.Bump, #2, Cells", ".call ArrMath.Bump, #2, Message"),
        "nil_array": aggregate.replace(".call ArrMath.Bump, #2, Cells", ".call ArrMath.Bump, #2, nil"),
    }

    def exercise(check, build, run, select, _hosted, backed):
        build("ptrsink")
        build("arrmath")
        build("wrapstr")
        build("pointer")
        run(0x1301, word=True)
        check("reset to nil and check dereference", """
        lda #0
        sta run_arg_bytes
        lda #1
        jsr run_export
        bcs +
        jmp done
    +   lda last_error
        +assert_a err_pointer_range
    """)
        check("pass nil through direct and prepared pointer calls", """
            lda #0
            sta run_arg_bytes
            lda #2
            jsr run_export
            bcc +
            jmp done
        +   +assert_a 7
        """)
        build("wrong_pointer", 2)
        build("reu_pointer", 2)
        build("cast_pointer", 25)
        select(3)
        run(0x1301, word=True)

        build("aggregate")
        run(0xff05, word=True)
        build("letter")
        run(6, word=True)
        build("bad_aggregate", 2)
        build("wrong_shape", 2)
        build("nil_array", 2)
        check("release owned and consuming DLLs", "jsr park_library")
        select(4)
        run(0xff0b, word=True)
        select(5)
        run(14, word=True)
        build("aggregate")
        run(0xff05, word=True)

        build("elements")
        run(0x3456, word=True)
        check("out-of-range element address preserves the owner", """
        lda #0
        sta run_arg_bytes
        lda #1
        jsr run_export
        bcs +
        jmp done
    +   lda last_error
        +assert_a err_array_range
    """)
        check("a valid array value survives the failed address capture", """
            lda #0
            sta run_arg_bytes
            lda #2
            jsr run_export
            bcc +
            jmp done
        +   +assert_a $56
            lda run_high
            +assert_a $34
        """)
        build("missing_bracket", 2)
        select(6)
        run(0x3456, word=True)

        if backed:
            check("give Edit the extended source before borrowing its CPU pages", """
            lda #phase_edit
            jsr overlay_load
            jsr park_source_pairs
            lda #<source_limit
            sta edit_length
            lda #>source_limit
            sta edit_length+1
        """)
            build("extended")
            check("capture and parser share the parked source extension", "lda source_parked\n+assert_a 1")
            run(0x3456, word=True)
            check("release the extended editor text", "jsr reset_source_buffer")
        build("byte_array")
        run(45)

    assembly_abi_matrix(tmp, "assembly-owned reference capture and initializers", fixtures, exercise)


def assembly_stack_pointer_workflow(tmp):
    source = (ROOT / "examples/stackptr.pas").read_text()
    fixtures = {
        "ptrsink": (ROOT / "examples/ptrsink.pas").read_text(),
        "stackptr": source,
        "nil_local": """assembly unit NilLocal;
interface function Value: byte;
implementation
function Value: byte;
    .local Ref: ^char
    .prepref Ref
    .callprep PtrSink.ReadOr
    .return
.endroutine
end.
""",
        "labels": """assembly unit LabelPtr;
interface function Value: byte;
implementation
const Expected = 42;
var Cell: byte = 42;
var Handle: ^byte;
function Value: byte;
Start:
    .setptr Handle, @Cell
    .loadref Handle
    cmp #Expected
    bne Start
    .return
.endroutine
end.
""",
        "bad_init": source.replace("Ref: ^word = nil", "Ref: ^word = 4"),
        "bad_type": source.replace("Ref: ^word = nil", "Ref: ^byte = nil"),
        "raw_load": source.replace(".loadref Ref", ".load Ref"),
        "raw_store": source.replace(".loadref Ref", ".store Ref"),
        "scalar_call": source.replace(".call PtrSink.Put, #$12ff, #1, Ref",
                                      ".call PtrSink.Put, Ref, #1, Ref"),
        "stack_address": source.replace(".setptr Ref, @Cells[Pos]", ".setptr Ref, @Pos"),
        "failed_local": source.replace(".setptr Ref, @Cells[Pos]", ".setptr Ref, @Cells[#2]"),
        "pending": source.replace("    .call PtrSink.Put, #$12ff, #1, Ref\n", "").replace(
            ".setptr Handle, @Cells[#2]", ".loadref Cells, #2\n    .setptr Handle, @Cells[#1]"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        def exported(index, low, high=None, *, error=None):
            args_check = f"+assert_a {low}" if error is None else f"lda last_error\n+assert_a {error}"
            high_check = f"lda run_high\n+assert_a {high}" if high is not None else ""
            check(f"export {index} {'errors' if error else 'returns'}", f"""
                lda #0
                sta run_arg_bytes
                lda #{index}
                jsr run_export
                {'bcs' if error else 'bcc'} +
                jmp done
            +   {args_check}
                {high_check}
            """)

        build("ptrsink")
        check("mark the active private-buffer staging page", """
            ldy #0
        -   tya
            eor #$97
            sta buffer_ram,y
            iny
            bne -
        """)
        build("stackptr")
        check("packed pointer overlay returns all buffer bytes", """
            ldy #0
        -   tya
            eor #$97
            cmp buffer_ram,y
            beq +
            jmp fixture_assert_failed
        +   iny
            bne -
        """)
        run(0x1300, word=True)
        exported(1, 0, error=22)
        exported(2, 0x56, 0x34)
        check("release linked pages retaining the assigned array handle", "jsr park_library")
        exported(2, 0x56, 0x34)
        for bad in ("bad_init", "bad_type", "raw_load", "raw_store", "scalar_call", "stack_address"):
            build(bad, 2)
        select(1)
        exported(2, 0x56, 0x34)
        build("failed_local")
        exported(0, 0, error=22)
        build("nil_local")
        run(7)
        build("pending")
        run(0x1122, word=True)
        exported(1, 0, error=22)
        exported(2, 0x56, 0x34)
        build("labels")
        run(42)

    assembly_abi_matrix(tmp, "assembly stack pointer locals and checked assignment", fixtures, exercise)


def assembly_record_array_workflow(tmp):
    source = (ROOT / "examples/ownrows.pas").read_text()
    byte_fields = """assembly unit RowShade;
interface function Value: byte;
implementation
const Last = 1;
type Entry = record Count: word; Shade: byte end;
var Rows: array[2] of Entry = (($1234, 41), ($0100, 43));
function Value: byte;
    .call PtrSink.ReadB, @Rows[#']'-92].Shade
    .return
.endroutine
end.
"""
    fixtures = {
        "ptrsink": (ROOT / "examples/ptrsink.pas").read_text(),
        "ownrows": source,
        "byte_fields": byte_fields,
        "byte_local": byte_fields.replace(".call PtrSink.ReadB, @Rows[#']'-92].Shade",
            ".local P: ^char\n    .setptr P, @Rows[#Last].Shade\n    .loadref P"),
        "wrong_field": byte_fields.replace("].Shade", "].Color"),
        "wrong_width": source.replace("@Rows[Index].Count", "@Rows[Index].Shade"),
        "unfinished": byte_fields.replace("].Shade", " Shade"),
        "missing_dot": byte_fields.replace("].Shade", "] Shade"),
        "pending": source.replace("    .call PtrSink.Put, #$22ff, #1, @Rows[#0].Count\n", "").replace(
            ".setptr Handle, @Rows[#2].Count", ".loadref @Rows[#2].Count\n    .setptr Handle, @Rows[#0].Count"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        def verify_loan():
            check("record compiler restored both private-buffer pages", """
                lda asm_buffer_loan
                +assert_a 0
                ldy #0
            -   tya
                eor #$c6
                cmp buffer_ram,y
                beq +
                jmp fixture_assert_failed
            +   eor #$7f
                cmp asm_record_ram,y
                beq +
                jmp fixture_assert_failed
            +   iny
                bne -
            """)

        def read_saved():
            check("read the handle saved before the failed row address", """
                lda #0
                sta run_arg_bytes
                lda #2
                jsr run_export
                bcc +
                jmp done
            +   +assert_a 0
                lda run_high
                +assert_a 1
            """)

        def fault():
            check("reject an out-of-range row", """
                lda #0
                sta run_arg_bytes
                lda #1
                jsr run_export
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
            """)

        build("ptrsink")
        check("mark both private-buffer pages before the assembler borrows them", """
            ldy #0
        -   tya
            eor #$c6
            sta buffer_ram,y
            eor #$7f
            sta asm_record_ram,y
            iny
            bne -
        """)
        build("ownrows")
        verify_loan()
        run(0x2300, word=True)
        fault()
        read_saved()
        for bad in ("wrong_field", "wrong_width", "unfinished", "missing_dot"):
            build(bad, 2)
            verify_loan()
        select(1)
        check("evict linked pages while retaining record fields", "jsr park_library")
        read_saved()
        build("pending")
        run(0x1234, word=True)
        fault()
        read_saved()
        build("byte_fields")
        run(43)
        build("byte_local")
        run(43)

    assembly_abi_matrix(tmp, "assembly strided record field handles", fixtures, exercise)


def assembly_buffer_capture_workflow(tmp):
    providers = (ROOT / "examples/asmbuf.pas").read_text()
    indexed = """assembly unit OwnIndex;
interface function Value(index: word; var unused: array of byte): word;
implementation
var Cells: array[2] of word = (23, 44);
function Value(index: word; var unused: array of byte): word;
    .call PtrSink.Put, #$1256, #1, @Cells[index]
    .loadref Cells, index
    .return
.endroutine
end.
"""
    caller = unit("UseIndex", "OwnIndex.Value(1, Dummy)").replace(": byte", ": word").replace(
        "implementation ", "implementation var Dummy: array[1] of byte; "
    )
    fixtures = {
        "first": (ROOT / "examples/ptrsink.pas").read_text(),
        "indexed": indexed,
        "caller": caller,
        "providers": providers,
        "read": unit("ReadBuf", "AsmBuf.Read()").replace(": byte", ": word"),
        "arrmath": (ROOT / "examples/arrmath.pas").read_text(),
        "wrapstr": (ROOT / "examples/wrapstr.pas").read_text(),
        "aggregate": (ROOT / "examples/ownagg.pas").read_text(),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("first")
        build("providers")
        run(0xbeef, word=True)
        build("read")
        run(0xbeef, word=True)
        build("arrmath")
        build("wrapstr")
        build("aggregate")
        run(0xff05, word=True)
        check("park the provider and capture DLLs", "jsr park_library")
        select(2)
        run(0xbeef, word=True)
        build("providers")
        select(2)
        run(0, word=True)
        build("indexed")
        build("caller")
        run(0x1257, word=True)

    assembly_abi_matrix(tmp, "assembly heap, buffers and owned capture", fixtures, exercise)


def assembly_record_capture_workflow(tmp):
    record = (ROOT / "examples/ownrec.pas").read_text()
    fixtures = {
        "ptrsink": (ROOT / "examples/ptrsink.pas").read_text(),
        "record": record,
        "wrong_field_width": record.replace(".setptr Handle, @Item.Count", ".setptr Handle, @Item.Color"),
        "missing_field": record.replace("@Item.Count", "@Item.Missing", 1),
        "readshade": unit("RdShade", "OwnRec.Shade()"),
    }

    def exercise(check, build, run, select, _hosted, _backed):
        build("ptrsink")
        build("record")
        run(0x3500, word=True)
        build("readshade")
        run(41)
        build("wrong_field_width", 2)
        build("missing_field", 2)
        check("release the linked record owner and caller", "jsr park_library")
        select(1)
        run(0x3501, word=True)
        select(2)
        run(41)
        build("record")
        run(0x3500, word=True)
    assembly_abi_matrix(tmp, "assembly capture of typed record-field addresses", fixtures, exercise)


def provider_workflow(tmp):
    def word_unit(name, expression, helpers=""):
        return unit(name, expression).replace(": byte", ": word").replace(
            "implementation ", f"implementation {helpers} ")

    dead = ("function Ghost: word; begin Ghost := State.Next() + Far.Next() "
            "+ Absent.Read() end;")
    near = ("function Inner: word; begin Inner := State.Next() end; "
            "function Bump: word; begin Bump := Inner() + 255 end;")
    fixtures = {
        "dead": word_unit("Main", "2", dead),
        "live": word_unit("Main", "65535 + Bump() + Bump()", near + " " + dead),
        "caller": word_unit("Caller", "Main.Value()"),
        "far": word_unit("Store", "Far.Next() + Far.Read()"),
        "far_owner": (
            "unit Owner; interface function Value: word; implementation "
            + "".join(f"var v{i}: reu word; " for i in range(7)) +
            "var n: reu word = $1234; function Value: word; "
            "begin n := n + 1; Value := n end; end."
        ),
        "replacement": word_unit("Main", "Bump() + State.Read()", near),
        "bad_provider": word_unit("Main", "Far.Missing()"),
        "wrong_type": unit("Wrong", "State.Next()"),
        "shadow": word_unit("State", "3"),
        "similar_provider": word_unit("Stateful", "12"),
        "similar_module": word_unit("Stately", "24"),
        "similar_client": word_unit("Similar", "Stately.Value() + Stateful.Value()"),
        "cycle": word_unit("Main", "Spin()", "function Spin: word; begin Spin := Spin() end;"),
        "invalid_dead": word_unit("Main", "2",
                                  "function Ghost: word; begin Ghost := Unknown() end;"),
        "public_root": ("unit Root; interface function Value: word; function Other: word; "
                        "implementation function Value: word; begin Value := 3 end; "
                        "function Other: word; begin Other := Far.Next() end; end."),
        "distinct_dead_imports": word_unit("Main", "22",
            "function Ghost: word; begin Ghost := " +
            "+".join(f"Missing.F{i}()" for i in range(14)) + " end;"),
    }

    def scenario(check, build, run, select):
        check("initialize with both counter providers installed and no active state", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda near_read
            +assert_a $ad
            lda near_next
            +assert_a $ee
            lda far_read
            +assert_a $a9
            lda far_next
            +assert_a $a9
            lda #$5a
            sta near_counter
            sta near_counter+1
            sta far_counter
            sta far_counter+1
            lda #$90
            jsr far_transfer
        """)
        build("dead")
        run(2, word=True)
        check("unused body emits no code, imports or providers", """
            lda m_imports
            +assert_a 0
            lda m_size
            +assert_a 7
            lda active_providers
            +assert_a 0
            lda near_counter
            +assert_a $5a
            lda near_counter+1
            +assert_a $5a
        """)
        build("live")
        check("one provider selected by retained local calls", """
            lda m_imports
            +assert_a 1
            lda module_providers
            +assert_a %0010
            lda active_providers
            +assert_a 0
        """)
        build("caller")
        run(512, word=True)
        check("State.Next starts at zero and leaves the far counter untouched", """
            lda active_providers
            +assert_a %0010
            lda #$91
            jsr far_transfer
            lda far_counter
            +assert_a $5a
            lda far_counter+1
            +assert_a $5a
        """)
        check("park published code", "jsr park_library")
        run(516, word=True)
        build("replacement")
        select(1)
        run(265, word=True)
        check("near state survives replacement and switching entry points", """
            lda near_counter
            +assert_a 5
            lda active_providers
            +assert_a %0011
        """)
        build("far")
        run(2, word=True)
        check("clobber the far CPU bounce word", """
            lda #$ff
            sta far_counter
            sta far_counter+1
        """)
        run(4, word=True)
        check("far state was read from REU", "lda far_counter\n+assert_a 2")
        build("bad_provider", 4)
        check("known provider with an absent symbol reports missing export", """
            lda link_error_reason
            +assert_a import_export_missing
        """)
        build("wrong_type", 4)
        check("provider with a different return type reports signature mismatch", """
            lda link_error_reason
            +assert_a import_signature_mismatch
        """)
        for name, error in (("shadow", 4), ("cycle", 7), ("invalid_dead", 2)):
            build(name, error)
        run(6, word=True)
        build("distinct_dead_imports")
        run(22, word=True)
        check("dead imports do not consume the eight-entry table", "lda m_imports\n+assert_a 0")
        build("public_root")
        check("uncalled public export still roots its provider", """
            lda module_providers+3
            +assert_a %1000
        """)
        run(3, word=True)
        build("similar_provider")
        build("similar_module")
        build("similar_client")
        run(36, word=True)
        check("near-matching provider names still bind as distinct DLLs", """
            lda module_deps+6
            +assert_a %00110000
            lda module_providers+6
            +assert_a 0
        """)
        build("far_owner")
        check("named REU state occupies the last word in slot seven", """
            lda current_slot
            +assert_a max_modules-1
            lda var_count
            +assert_a max_vars
        """)
        run(4661, word=True)
        select(2)
        run(8, word=True)
        check("reload the runner beside live far state", """
            jsr park_library
            lda #$02
            sta runner_entry
            lda #$ff
            sta active_overlay
        """)
        select(7)
        run(4662, word=True)
        select(2)
        run(10, word=True)

    unit_workflow(tmp, "tree shaking and runtime providers", fixtures, scenario)


def array_backing_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    fixtures = {
        "owner": (ROOT / "examples/arraymem.pas").read_text(),
        "caller": word_unit("Caller", "ArrayMem.Value()"),
        "peer": word_unit("Peer", "Array.ReadW($7f00, 127)"),
        "byte": unit("Bytes", "Array.WriteB($ff00, 255, $a5)"),
        "read_byte": unit("Bytes", "Array.ReadB($ff00, 255)"),
        "shifted_base": word_unit("Range", "Array.WriteW($0273, 2, $cafe)"),
        "index": word_unit("Range", "Array.ReadW($0300, 4)"),
        "index_high": unit("RangeB", "Array.ReadB($ff00, 256)"),
        "byte_shape": unit("RangeB", "Array.WriteB($0100 + 255, 0, $ff)"),
        "word_shape": word_unit("Range", "Array.ReadW($7f01, 0)"),
        "word_span": word_unit("Range", "Array.ReadW($8000, 0)"),
        "wide_byte": unit("RangeB", "Array.WriteB($0000, 0, 256)"),
        "dead": ("unit Dead; interface function Value: word; implementation "
                 "function Ignored: word; begin Ignored := Array.ReadW($0100, 0) end; "
                 "function Value: word; begin Value := 5 end; end."),
        "mixed": word_unit("Mixed", "Buf.Write(254, $1234) + Array.WriteW($7f00, 127, $4321)"),
        "bad_owner": word_unit("ArrayMem", "Array.Absent($7f00, 127)"),
    }

    def scenario(check, build, run, select):
        check("initialize and dirty the first array page", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda #$a5
            sta array_data_ram+254
            sta array_data_ram+255
        """)
        build("owner")
        check("only the array owner is cleared on publication", """
            lda array_data_ram+254
            ora array_data_ram+255
            +assert_a 0
            lda module_providers
            +assert_a provider_array
        """)
        run(1, word=True)
        build("caller")
        check("restore code from REU without clearing arrays", "jsr park_library")
        run(2, word=True)
        build("peer")
        run(0, word=True)
        select(1)
        run(3, word=True)
        build("bad_owner", 4)
        check("a failed replacement preserves the live array", """
            lda array_data_ram+254
            +assert_a 3
        """)
        run(4, word=True)
        build("byte")
        run(0xa5)
        check("last byte does not cross into the next owner", """
            lda array_data_ram+3*$100+255
            +assert_a $a5
        """)
        build("read_byte")
        run(0)
        build("shifted_base")
        run(0xcafe, word=True)
        check("word indexing scales and adds the base byte offset", """
            lda array_data_ram+4*$100+$77
            +assert_a $fe
            lda array_data_ram+4*$100+$78
            +assert_a $ca
        """)
        for name in ("index", "index_high", "byte_shape", "word_shape", "word_span", "wide_byte"):
            build(name)
            check(f"{name} fails before accessing a cell", """
                lda #$5a
                sta array_data_ram+4*$100
                sta array_data_ram+5*$100
                lda $01
                sta $0818
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
                lda array_data_ram+4*$100
                +assert_a $5a
                lda array_data_ram+5*$100
                +assert_a $5a
                lda $01
                cmp $0818
                beq +
                jmp done
            +
            """)
        check("unload the byte-boundary fixture", "jsr unload_current\nbcc +\njmp done\n+")
        check("seed a page for a DLL with dead array code", """
            lda #$5a
            sta array_data_ram+5*$100
        """)
        build("dead")
        run(5, word=True)
        check("no array storage is initialized for an unreachable import", """
            lda m_imports
            ora module_providers+5
            +assert_a 0
            lda array_data_ram+5*$100
            +assert_a $5a
        """)
        build("mixed")
        run(0x5555, word=True)
        check("bulk and array backing use distinct storage", """
            lda buffer_ram+254
            +assert_a $34
            lda array_data_ram+6*$100+254
            +assert_a $21
        """)

    unit_workflow(tmp, "checked DLL-local array backing", fixtures, scenario)


def indexed_array_workflow(tmp):
    owner = (ROOT / "examples/indexed.pas").read_text()
    declaration = "counts: array[First..First + 2] of word"
    fixtures = {
        "owner": owner,
        "caller": unit("Caller", "Indexed.Value()").replace(": byte", ": word"),
        "below": owner.replace("cell: word = First", "cell: word = First - 1"),
        "above": owner.replace("cell: word = First", "cell: word = First + 3"),
        "reversed": owner.replace("First..First + 2", "$ffff..0"),
        "overflow": owner.replace(declaration, "counts, extra: array[0..128] of word"),
        "bare_read": owner.replace("Value := counts[cell]", "Value := counts"),
        "bare_write": owner.replace("counts[cell] :=", "counts :="),
        "scalar_subscript": owner.replace("counts[cell] :=", "cell[cell] :="),
        "bytes": (
            "unit Chars; interface function Value: byte; implementation "
            "var left, right: array[5..7] of char; "
            "var cell: word = 7; var ch: char = 'A'; "
            "function Value: byte; begin left[5] := ch; right[cell] := left[5] + 1; "
            "if right[7] = 'B' then right[7] := right[cell] + 1; "
            "Value := right[cell] end; end."
        ),
        "full": (
            "unit Full; interface function Value: word; implementation "
            "var cells: array[$ff80..$ffff] of word; "
            "function Value: word; begin cells[$ffff] := $cafe; "
            "Value := cells[$ffff] end; end."
        ),
        "nested": (
            "unit Nested; interface function Value: word; implementation "
            "var cells: array[3..5] of word; "
            "function Pick(x: word): word; begin Pick := x end; "
            "function Value: word; begin cells[3] := 5; "
            "cells[Pick(cells[3])] := 1234; Value := cells[cells[3]] end; end."
        ),
    }

    def scenario(check, build, run, select):
        check("initialize a standalone session", "jsr runtime_init\nbcc +\njmp done\n+")
        build("owner")
        run(1, word=True)
        build("caller")
        check("park the live DLLs between caller runs", "jsr park_library")
        run(2, word=True)
        for name, status in (("reversed", 3), ("overflow", 3), ("bare_read", 2),
                             ("bare_write", 2), ("scalar_subscript", 2)):
            build(name, status)
        select(1)
        run(3, word=True)
        for name in ("below", "above"):
            build(name)
            check(f"{name} fails before changing the array", """
                lda #$5a
                sta array_data_ram
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
                lda array_data_ram
                +assert_a $5a
            """)
        build("bytes")
        run(ord("C"))
        check("grouped char arrays use separate byte slices", """
            lda array_data_ram+2*$100
            +assert_a 'A'
            lda array_data_ram+2*$100+5
            +assert_a 'C'
        """)
        build("full")
        run(0xcafe, word=True)
        check("the final word occupies the last two bytes", """
            lda array_data_ram+3*$100+254
            +assert_a $fe
            lda array_data_ram+3*$100+255
            +assert_a $ca
        """)
        build("nested")
        run(1234, word=True)

    unit_workflow(tmp, "native Pascal array declarations and subscripts", fixtures, scenario)


def readyos_compiler_bank_fixture(check):
    check("supply one free bank and one free ReadyOS resource record", """
        lda #$52
        sta $0400
        lda #$43
        sta $0401
        lda #$42
        sta $0402
        lda #$35
        sta $0403
        +fixture_dma $0400, readyos_header, 4, $90
        lda #1
        sta readyos_token
        sta $0400
        +fixture_dma $0400, readyos_token_apps+1, 1, $90
        lda #2
        sta $0400
        lda #1
        sta $0401
        lda #0
        sta $0402
        +fixture_dma $0400, readyos_types, 3, $90
        lda #$ff
        sta $0400
        +fixture_dma $0400, readyos_resources, 1, $90
    """)


def wide_gate_access(mode, bound, index, value=0, slot=0, error=0):
    words = (mode, bound, index, value)
    operands = (word if isinstance(word, tuple) else (f"#{word & 255}", f"#{word >> 8}")
                for word in words)
    args = "\n".join(f"lda {part}\npha" for word in operands for part in word)
    return f"""
        lda #{error}
        sta last_error
        tsx
        stx $0813
        {args}
        jsr array_wide_gates+5*{slot}
        stx $0814
        ldx $0813
        txs
        ldx $0814
    """


def strided_array_workflow(tmp):
    access = wide_gate_access

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("initialize and load the Run overlay", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +   lda #phase_run
            jsr overlay_load
            ldy #0
            lda #0
        -   sta array_data_ram,y
            sta array_upper_ram,y
            sta array_data_ram+$100,y
            sta array_upper_ram+$100,y
            iny
            bne -
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        check("write a strided word across the arena boundary", access(0xc8ff, 0x0202, 0, 0x1234) + """
            +assert_a $34
            txa
            +assert_a $12
            lda array_data_ram+$ff
            +assert_a $34
            lda array_upper_ram
            +assert_a $12
            lda array_upper_ram+1
            +assert_a 0
        """)
        check("write an indexed field owned by another slot", access(0xc8ff, 0x0202, 1, 0xabcd, 1) + """
            +assert_a $cd
            txa
            +assert_a $ab
            lda array_upper_ram+$101
            +assert_a 0
            lda array_upper_ram+$102
            +assert_a $cd
            lda array_upper_ram+$103
            +assert_a $ab
            lda array_upper_ram+2
            +assert_a 0
        """)
        check("evict and reload the Run overlay", """
            lda #phase_edit
            jsr overlay_load
            lda #phase_run
            jsr overlay_load
        """)
        check("read the split word after restoring Run", access(0x48ff, 0x0202, 0) + """
            +assert_a $34
            txa
            +assert_a $12
        """)
        check("the final word fits exactly", access(0xc800, 0x01ff, 255, 0x4321) + """
            +assert_a $21
            txa
            +assert_a $43
            lda array_upper_ram+$fe
            +assert_a $21
            lda array_upper_ram+$ff
            +assert_a $43
        """)
        check("a 128-byte step fits", access(0x8800, 0x7f03, 3, 0x97) + """
            +assert_a $97
            lda array_upper_ram+$80
            +assert_a $97
        """)
        check("mark every byte of the owner before rejected stores", """
            ldy #0
            lda #$a5
        -   sta array_data_ram,y
            sta array_upper_ram,y
            iny
            bne -
            jmp strided_fixture_marked
        strided_fixture_range:
            +assert_a 0
            txa
            +assert_a 0
            lda last_error
            +assert_a err_array_range
        strided_fixture_verify:
            ldy #0
        -   dey
            lda array_data_ram,y
            +assert_a $a5
            lda array_upper_ram,y
            +assert_a $a5
            tya
            bne -
            rts
        strided_fixture_marked:
        """)
        for label, mode, high in (
            ("capture a word split across pages", 0x4cff, 1),
            ("capture a byte at the end of the arena", 0x0dff, 2),
        ):
            check(label, access(mode, 0, 0) + f"""
                +assert_a $ff
                txa
                +assert_a {high}
                lda last_error
                +assert_a 0
                jsr strided_fixture_verify
            """)
        for label, mode, bound, index, value in (
            ("row exceeds declared last row", 0xc8ff, 0x0200, 1, 0x1234),
            ("row has a nonzero high byte", 0xc8ff, 0x7fff, 0x0200, 0x1234),
            ("computed field is outside the arena", 0xc9f4, 0x0303, 3, 0x1234),
            ("word would cross the end of the arena", 0xc9ff, 0, 0, 0x1234),
            ("cannot capture a word at the end of the arena", 0x4dff, 0, 0, 0),
            ("stride encoding has bit seven set", 0xc8ff, 0x8000, 0, 0x1234),
            ("scaled offset is wider than nine bits", 0xc8ff, 0x7fff, 255, 0x1234),
            ("byte value has a nonzero high byte", 0x8800, 0x0200, 0, 0x0100),
        ):
            check(label, access(mode, bound, index, value) + "jsr strided_fixture_range")
        check("the second owner retained its field", access(0x48ff, 0x0202, 1, slot=1) + """
            +assert_a $cd
            txa
            +assert_a $ab
        """)

    unit_workflow(tmp, "checked strided array fields", {}, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "bankless ReadyOS checked strided array fields", {}, scenario,
                  image=hosted)
    unit_workflow(tmp, "banked ReadyOS checked strided array fields", {},
                  lambda check, build, run, select: scenario(check, build, run, select,
                                                            compiler_bank=True),
                  image=hosted, reu_kib=256)


def borrowed_pointer_workflow(tmp):
    read_word, write_word, write_byte = 0x5300, 0xd300, 0xd200
    saved = ("$0815", "$0816")

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("seed two slots with different scalar and aggregate data", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +   lda #$34
            sta near_vars+7*state_width+2
            lda #$12
            sta near_vars+7*state_width+3
            lda #$77
            sta near_vars+2
            sta near_vars+3
            sta array_upper_ram+$700
            sta array_upper_ram+$7ff
            sta array_upper_ram
            sta array_data_ram+$ff
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        check("capture a slot-seven scalar for transport", wide_gate_access(0x1003, 0, 0, slot=7) + """
            +assert_a 3
            sta $0815
            txa
            +assert_a $2e
            sta $0816
        """)
        check("read the owner scalar from another slot", wide_gate_access(read_word, 0, saved) + """
            +assert_a $34
            txa
            +assert_a $12
            lda last_error
            +assert_a 0
        """)
        check("write the owner scalar from a third slot", wide_gate_access(write_word, 0, saved, 0xabcd, 2) + """
            lda near_vars+7*state_width+2
            +assert_a $cd
            lda near_vars+7*state_width+3
            +assert_a $ab
            lda near_vars+2
            +assert_a $77
        """)
        check("reload compiler images between transport and dereference", """
            lda #phase_parse
            jsr overlay_load
            lda #phase_run
            jsr overlay_load
        """)
        check("capture the split word in the owner's low page", wide_gate_access(0x11ff, 0, 0, slot=7) + """
            +assert_a $ff
            sta $0815
            txa
            +assert_a $2f
            sta $0816
        """)
        check("write and read a split word through two different slots",
              wide_gate_access(write_word, 0, saved, 0x789a, 3) + wide_gate_access(read_word, 0, saved) + """
            +assert_a $9a
            txa
            +assert_a $78
            lda array_data_ram+$7ff
            +assert_a $9a
            lda array_upper_ram+$700
            +assert_a $78
            lda array_upper_ram
            +assert_a $77
            lda array_data_ram+$ff
            +assert_a $77
        """)
        check("write the final byte of the upper page", wide_gate_access(write_byte, 0, 0x6eff, 0xa5) + """
            lda array_upper_ram+$7ff
            +assert_a $a5
            lda array_upper_ram+$700
            +assert_a $78
        """)
        check("mark all rejected-run witnesses", """
            jmp borrowed_fixture_marked
        borrowed_fixture_rejected:
            +assert_a 0
            txa
            +assert_a 0
            lda last_error
            +assert_a err_pointer_range
            lda array_upper_ram+$7ff
            +assert_a $a5
            lda array_upper_ram+$700
            +assert_a $78
            rts
        borrowed_fixture_marked:
        """)
        for label, mode, pointer in (
            ("reject nil", write_word, 0),
            ("reject an unbound handle at a borrowed gate", write_word, 0x01ff),
            ("reject an owner tag at a private gate", 0x9300, 0x2fff),
            ("reject the fourth address space", write_word, 0x6fff),
            ("reject a word at the end of the owner's arena", write_word, 0x6eff),
        ):
            check(label, wide_gate_access(mode, 0, pointer, 0x4567) + "jsr borrowed_fixture_rejected")
        check("preserve the first error and suppress the borrowed write",
              wide_gate_access(write_word, 0, saved, 0x2345, error="err_array_range") + """
            +assert_a 0
            txa
            +assert_a 0
            lda last_error
            +assert_a err_array_range
            lda array_upper_ram+$700
            +assert_a $78
        """)

    unit_workflow(tmp, "borrowed pointer gates", {}, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "bankless ReadyOS borrowed pointer gates", {}, scenario, image=hosted)
    unit_workflow(tmp, "banked ReadyOS borrowed pointer gates", {},
                  lambda check, build, run, select: scenario(check, build, run, select, compiler_bank=True),
                  image=hosted, reu_kib=256)


def record_array_layout_workflow(tmp):
    sample = (
        "unit Rows; interface function Value: byte; implementation "
        "type Entry = record tag: byte; count: word end; "
        "type RowList = array[5..74] of Entry; type Alias = RowList; "
        "var a, b: Alias; var tail: array[92] of byte; "
        "function Value: byte; begin tail[91] := 9; Value := tail[91] end; end."
    )
    source = {
        "grouped": sample,
        "oversized": sample.replace("array[92]", "array[93]"),
        "too_many_rows": sample.replace("5..74", "5..261"),
        "too_wide": sample.replace("5..74", "5..200"),
        "initial_value": sample.replace("a, b: Alias;", "a, b: Alias = ();"),
        "as_string": sample.replace("tail[91] end", "Length(a) end"),
        "boolean_array": sample.replace("array[92] of byte", "array[92] of boolean"),
        "inline_array": sample.replace("a, b: Alias;", "a, b: array[5..74] of Entry;"),
        "max_rows": sample.replace("tag: byte; count: word", "tag: byte")
                          .replace("5..74", "0..255")
                          .replace("a, b: Alias; var tail: array[92]", "a: Alias; var tail: array[256]"),
    }

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        build("grouped")
        check("two packed arrays and a tail fill the arena", """
            lda array_base_by_var
            +assert_a 0
            lda array_base_by_var+1
            +assert_a 210
            lda array_base_by_var+2
            +assert_a 164
            lda array_base_hi+2
            +assert_a $81
            lda array_origin_lo
            +assert_a $fb
            lda array_origin_hi
            +assert_a $ff
            lda array_span_by_var
            +assert_a 69
        """)
        run(9)
        for name, status in (("oversized", 3), ("too_many_rows", 3), ("too_wide", 3),
                             ("initial_value", 0), ("as_string", 2)):
            build(name, status)
            run(9)
        build("boolean_array", 2)
        offset = source["boolean_array"].index("boolean")
        check("the diagnostic points at the unsupported scalar type", f"""
            lda error_at
            +assert_a <{offset}
            lda error_at+1
            +assert_a >{offset}
        """)
        build("inline_array")
        run(9)
        build("max_rows")
        check("the full row count fits a byte-sized record", """
            lda array_span_by_var
            +assert_a $ff
            lda array_base_by_var+1
            +assert_a 0
            lda array_base_hi+1
            +assert_a $81
        """)
        run(9)

    unit_workflow(tmp, "packed record array declarations", source, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "ReadyOS fallback packed record array declarations", source, scenario,
                  image=hosted, cycle_limit=11_000_000)
    unit_workflow(tmp, "ReadyOS backed packed record array declarations", source,
                  lambda check, build, run, select: scenario(check, build, run, select,
                                                            compiler_bank=True),
                  image=hosted, reu_kib=256)


def record_array_access_workflow(tmp):
    sample = (ROOT / "examples/recordar.pas").read_text()
    predicate = (
        "unit Decide; interface function Value: word; implementation "
        "type Entry = record tag: byte; score: word end; "
        "var rows: array[2] of Entry; var n: word; "
    )
    tiny = (
        "unit Tiny; interface function Value: byte; implementation "
        "type Entry = record tag: byte end; var rows: array[2] of Entry; "
    )
    fixtures = {
        "sample": sample,
        "caller": unit("Caller", "RecordAr.Value()").replace(": byte", ": word"),
        "invalid_field": sample.replace(".tag := 1", ".missing := 1"),
        "replacement": sample.replace("$1234", "$1300"),
        "low_row": sample.replace("row: byte = 5", "row: byte = 4"),
        "high_row": sample.replace("row: byte = 5", "row: word = 261"),
        "wide_value": sample.replace(".tag := 1", ".tag := 256"),
        "predicate": predicate + (
            "function Index(v: word): word; begin Index := v - 93 end; "
            "function Value: word; begin rows[0].tag := 1; rows[1].tag := 7; "
            "if rows[{]} rows[Index(']')].tag (* ] *)].tag = 7 then n := 21 "
            "else n := 0; Value := n end; end."
        ),
        "word_predicate": predicate + (
            "function Value: word; begin rows[0].score := 256; "
            "if rows[0].score = 256 then n := 42 else n := 0; Value := n end; end."
        ),
        "narrow": tiny + "function Value: byte; begin rows[0].tag := 7; Value := rows[0].tag end; end.",
        "dead": tiny + ("function Hidden: byte; begin Hidden := rows[0].tag end; "
                        "function Value: byte; begin Value := 2 end; end."),
    }

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        build("sample")
        check("two-page object advertises the strided ABI", "lda magic+2\n+assert_a object_strided_record+1")
        run(0x1235, word=True)
        run(0x1236, word=True)
        check("field writes respect the page split and the next record", """
            lda array_data_ram+$ff
            +assert_a 2
            lda array_upper_ram
            +assert_a 0
            lda array_upper_ram+1
            +assert_a 1
            lda array_upper_ram+2
            +assert_a $34
            lda array_upper_ram+3
            +assert_a $12
            lda array_upper_ram+4
            +assert_a 0
        """)
        build("caller")
        run(0x1237, word=True)
        build("invalid_field", 2)
        select(1)
        run(0x1238, word=True)
        build("replacement")
        select(1)
        run(0x1301, word=True)
        check("park the caller and the indexed DLL", "jsr park_library")
        run(0x1302, word=True)
        build("wide_value", 3)
        for name in ("low_row", "high_row"):
            build(name)
            check("invalid normalized row reports range error", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
                lda array_data_ram+$ff
                +assert_a 0
                lda array_upper_ram
                +assert_a 0
            """)
        build("predicate")
        run(21, word=True)
        build("word_predicate")
        run(42, word=True)
        build("narrow")
        check("one-page object uses the strided ABI", "lda magic+2\n+assert_a object_strided_record")
        run(7)
        build("dead")
        check("an unreachable indexed access leaves the original ABI", "lda magic+2\n+assert_a object_version")
        run(2)

    unit_workflow(tmp, "indexed packed record fields", fixtures, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "ReadyOS fallback indexed packed record fields", fixtures, scenario,
                  image=hosted, cycle_limit=14_000_000)
    unit_workflow(tmp, "ReadyOS backed indexed packed record fields", fixtures,
                  lambda check, build, run, select: scenario(check, build, run, select, compiler_bank=True),
                  image=hosted, reu_kib=256, cycle_limit=14_000_000)


def record_array_initializer_workflow(tmp):
    sample = (ROOT / "examples/rowseed.pas").read_text()
    values = "((Start, 'A'), (), ($0200))"
    fixtures = {
        "sample": sample,
        "omitted_rows": sample.replace("left, right: Table", "left, right: array[5..7] of Entry")
                              .replace(values, "((Start, 'A'))"),
        "empty": sample.replace(values, "()"),
        "empty_rows": sample.replace(values, "((), (), ())"),
        "too_many_rows": sample.replace(values, "((), (), (), ())"),
        "too_many_fields": sample.replace(values, "((1, 2, 3, 4))"),
        "invalid_byte": sample.replace("'A'", "256"),
        "invalid_word": sample.replace("(Start, 'A')", "(65536, 'A')"),
        "flat_values": sample.replace(values, "(1, 2)"),
        "replacement": sample.replace("$0200", "$0300"),
        "dead": sample[:sample.index("function Value: word;", sample.index("var pad:"))] + (
            "function Hidden: word; begin Hidden := left[5].count end; "
            "function Value: word; begin Value := 2 end; end."
        ),
    }

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("initialize and dirty both aggregate pages", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +   ldx #0
            lda #$ee
        -   sta array_data_ram,x
            sta array_upper_ram,x
            inx
            bne -
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        build("sample")
        check("canonical row data uses the existing strided and slice formats", """
            lda magic+2
            +assert_a object_strided_record+1
            lda array_init_offset
            +assert_a $ff
            lda array_init_length
            +assert_a 22
            lda array_data_ram+$ff
            +assert_a $34
            lda array_upper_ram
            +assert_a $12
            lda array_upper_ram+1
            +assert_a 'A'
            lda array_upper_ram+2
            ora array_upper_ram+3
            ora array_upper_ram+4
            ora array_upper_ram+5
            ora array_upper_ram+6
            +assert_a 0
            lda array_upper_ram+11
            +assert_a $34
            lda array_upper_ram+12
            +assert_a $12
            lda array_upper_ram+13
            +assert_a 'A'
            lda array_upper_ram+20
            +assert_a 2
        """)
        run(0x2669, word=True)
        check("release code and borrow the compile pages again", "jsr park_library")
        run(0x266a, word=True)
        for name, error in (("too_many_rows", 3), ("too_many_fields", 3), ("invalid_byte", 3),
                            ("invalid_word", 3), ("flat_values", 2)):
            build(name, error)
        run(0x266b, word=True)
        build("replacement")
        run(0x2769, word=True)
        build("omitted_rows")
        run(0x2469, word=True)
        build("empty")
        run(1, word=True)
        build("empty_rows")
        run(1, word=True)
        build("dead")
        check("a dead indexed read has no initialized data or provider", """
            lda magic+2
            +assert_a object_version
            lda m_imports
            +assert_a 0
        """)
        run(2, word=True)

    unit_workflow(tmp, "packed record array initializers", fixtures, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "ReadyOS fallback packed record array initializers", fixtures, scenario,
                  image=hosted, cycle_limit=14_000_000)
    unit_workflow(tmp, "ReadyOS backed packed record array initializers", fixtures,
                  lambda check, build, run, select: scenario(check, build, run, select, compiler_bank=True),
                  image=hosted, reu_kib=256, cycle_limit=14_000_000)


def indexed_record_pointer_workflow(tmp):
    sample = (ROOT / "examples/ptrrow.pas").read_text()

    def unit_with_fields(declarations, body, helper=""):
        return ("unit PtrRow; interface function Value: word; implementation "
                "type Entry = record count: word; tag: byte end; "
                f"{declarations} {helper} function Value: word; begin {body} end; end.")

    rows = "var rows: array[5..6] of Entry = ((10), (20)); var p: ^word;"
    fixtures = {
        "sample": sample,
        "caller": unit("Caller", "PtrRow.Value()").replace(": byte", ": word"),
        "bad_type": sample.replace("q := @rows[row].shade", "q := @rows[row].count"),
        "mixed_types": unit_with_fields(rows, "if @rows[5].count = @rows[5].tag then p := nil; Value := 0"),
        "mixed_reverse": unit_with_fields(rows, "if @rows[5].tag <> @rows[5].count then p := nil; Value := 0"),
        "missing_field": sample.replace("@rows[row].count", "@rows[row].missing"),
        "whole_record": sample.replace("@rows[row].count", "@rows[row]"),
        "narrow": unit_with_fields(rows, "p := @rows[5].count; Value := p^"),
        "retarget": unit_with_fields(rows, "p := @rows[5].count; p^ := Retarget(); Value := rows[5].count + p^",
                                    "function Retarget: word; begin p := @rows[6].count; Retarget := 11 end;"),
        "comparison": unit_with_fields(
            rows + " var indices: array[1] of byte = (5); var score: word;",
            "p := @rows[indices[0]].count; "
            "if @rows[5].count = p then score := p^; "
            "if p = @rows[6].count then score := 0; Value := score"),
        "last_byte": unit_with_fields(
            "type Cell = record tag: byte end; var pad: array[256] of byte; "
            "var rows: array[256] of Cell; var q: ^byte; var score: word;",
            "q := @rows[255].tag; q^ := 7; if q^ = 7 then score := 41; Value := score"),
        "below": unit_with_fields(rows, "p := @rows[4].count; Value := p^"),
        "above": unit_with_fields(rows, "p := @rows[261].count; Value := p^"),
        "dead": unit_with_fields(rows, "Value := 2",
                                 "function Hidden: word; begin p := @rows[5].count; Hidden := p^ end;"),
    }

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        build("sample")
        check("the extended object advertises strided pointer capture",
              "lda magic+2\n+assert_a object_strided_pointer+1")
        run(0x1335, word=True)
        check("the changed index leaves both handles on the original row", """
            lda near_vars+4
            +assert_a 6
            lda near_vars+6
            +assert_a $ff
            lda near_vars+7
            +assert_a 1
            lda near_vars+8
            +assert_a 1
            lda near_vars+9
            +assert_a 2
            lda array_upper_ram+1
            +assert_a 7
            lda array_upper_ram+4
            +assert_a 0
            jsr park_library
        """)
        run(0x1336, word=True)
        build("caller")
        run(0x1337, word=True)
        for name in ("bad_type", "mixed_types", "mixed_reverse", "missing_field", "whole_record"):
            build(name, 2)
        select(1)
        run(0x1338, word=True)
        build("narrow")
        check("one-page form selects version 67", "lda magic+2\n+assert_a object_strided_pointer")
        run(10, word=True)
        for name, result in (("retarget", 31), ("comparison", 10), ("last_byte", 41)):
            build(name)
            run(result, word=True)
        for name in ("below", "above"):
            build(name)
            check("an invalid capture stores nil and preserves the records", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
                lda near_vars+2
                ora near_vars+3
                +assert_a 0
                lda array_data_ram
                +assert_a 10
                lda array_data_ram+3
                +assert_a 20
            """)
        build("dead")
        check("unreachable capture adds no gate or version requirement", """
            lda magic+2
            +assert_a object_version
            lda m_imports
            +assert_a 0
        """)
        run(2, word=True)

    unit_workflow(tmp, "typed pointers to indexed record fields", fixtures, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "ReadyOS fallback pointers to indexed record fields", fixtures, scenario,
                  image=hosted, cycle_limit=14_000_000)
    unit_workflow(tmp, "ReadyOS backed pointers to indexed record fields", fixtures,
                  lambda check, build, run, select: scenario(check, build, run, select, compiler_bank=True),
                  image=hosted, reu_kib=256, cycle_limit=14_000_000)


def array_initializers_workflow(tmp):
    owner = (ROOT / "examples/seeded.pas").read_text()
    char_array = ("unit Letters; interface function Value: byte; implementation "
                  "var a, b: array[5..7] of char = ('A', 'B'); "
                  "function Value: byte; begin Value := a[5] + b[6] + b[7] end; end.")
    fixtures = {
        "owner": owner,
        "caller": unit("Caller", "Seeded.Value()").replace(": byte", ": word"),
        "uninitialized_scalar": owner.replace("cell: word = 1", "cell: word"),
        "overfull": owner.replace("5 * 4", "5 * 4, 3, 4"),
        "zero_count": owner.replace("array[Count]", "array[0]"),
        "oversized_count": owner.replace("array[Count]", "array[257]"),
        "invalid_value": char_array.replace("'A'", "256"),
        "chars": char_array,
        "zero": char_array.replace("('A', 'B')", "(0, 0)"),
        "empty": char_array.replace("('A', 'B')", "()"),
        "dead": owner.replace("function Value: word;\nbegin\n  counts",
                              "function Ghost: word;\nbegin\n  counts")
                     .replace("Value := counts[cell]", "Ghost := counts[cell]")
                     .replace("end.\n", "function Value: word; begin Value := 9 end; end.\n"),
        "full": (
            "unit Full; interface function Value: byte; implementation "
            "var cells: array[256] of byte = ($60," + "0," * 254 + "$a5); "
            "function Value: byte; begin cells[255] := cells[255] + 1; "
            "Value := cells[255] end; end."
        ),
    }

    def scenario(check, build, run, select):
        check("initialize a session with dirty scalar and array work", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda #$5a
            ldx #0
        -   sta array_initial_work,x
            inx
            bne -
        """)
        build("owner")
        check("compact object carries both scalar and array initial values", """
            lda magic+2
            +assert_a object_array_initial
            lda initial_count
            +assert_a 1
            lda array_init_length
            +assert_a 3
            lda array_data_ram
            +assert_a $fe
            lda array_data_ram+1
            +assert_a $ca
            lda array_data_ram+4
            ora array_data_ram+5
            +assert_a 0
        """)
        run(21, word=True)
        build("caller")
        check("restore both DLLs without reapplying initialized values", "jsr park_library")
        run(22, word=True)
        for name in ("overfull", "zero_count", "oversized_count", "invalid_value"):
            build(name, 3)
        select(1)
        run(23, word=True)
        build("owner")
        run(21, word=True)
        check("reject an array trailer that consumes the whole code page", """
            lda #0
            sta array_init_length
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(22, word=True)
        check("poison the scalar image before an array-only publication", """
            lda #$5a
            ldx #2*state_width-1
        -   sta initial_work,x
            dex
            bpl -
        """)
        build("uninitialized_scalar")
        run(0xcaff, word=True)
        build("chars")
        check("array-only object uses zero scalar records", """
            lda magic+2
            +assert_a object_array_initial
            lda initial_count
            +assert_a 0
            lda array_init_length
            +assert_a 5
        """)
        run(ord("A") + ord("B"))
        for name in ("zero", "empty"):
            build(name)
            check(f"{name} uses the existing zero-filled publication", """
                lda magic+2
                +assert_a object_version
            """)
            run(0)
        build("dead")
        check("ignored routines carry no array image or provider import", """
            lda m_imports
            ora module_providers
            +assert_a 0
            lda magic+2
            +assert_a object_version
        """)
        run(9, word=True)
        build("full")
        check("an entire initializer page uses the extended object", """
            lda magic+2
            +assert_a object_array_initial+1
            lda array_init_length
            +assert_a 0
            lda array_data_ram+3*$100+254
            +assert_a 0
        """)
        run(0xa6)
        check("reject an export entry in the initializer image", """
            lda #2
            sta m_exports
            lda #'g'
            sta exports+10
            lda #type_byte
            sta exports+18
            lda m_size
            clc
            adc #1
            sta exports+19
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        check("discard the extended execution pages", "jsr park_library")
        run(0xa7)

    unit_workflow(tmp, "Pascal initialized arrays and canonical DLL data", fixtures, scenario)


def byte_subscripts_workflow(tmp):
    def indexer(expression, declarations="", routines="", bounds="255..256"):
        return (f"unit Indexer; interface function Value: word; implementation "
                f"{declarations} var numbers: array[{bounds}] of word = (111, 222); "
                f"{routines} function Value: word; begin Value := numbers[{expression}] end; end.")

    local = ("function Pick(x: word): byte; "
             "begin count := count + 1; Pick := count end;")
    alias = "function Pick(x: word): byte; external ByteSrc.Pick;"

    def nested(depth):
        expression = "indices[" * (depth - 1) + "0" + "]" * (depth - 1)
        return indexer(expression, "var indices: array[1] of byte;", bounds="0..1")

    fixtures = {
        "owner": (ROOT / "examples/byteidx.pas").read_text(),
        "source": ("unit ByteSrc; interface var Count: byte = 254; "
                   f"function Pick(x: word): byte; implementation {local} end."),
        "source_revised": ("unit ByteSrc; interface var Count: byte = 253; "
                           f"function Pick(x: word): byte; implementation {local} end."),
        "mixed": indexer("base + digit + digit", "var base: word = 253; digit: byte = 1;"),
        "product": indexer("(base + digit * 2) * 2 - 5",
                           "var base: word = 128; digit: byte = 1;"),
        "far": indexer("farIdx + 1", "var farIdx: reu byte = 255;"),
        "negative": indexer("256 - farIdx", "var farIdx: reu byte = 1;"),
        "upper_word": indexer("base + digit", "var base: word = $fffe; digit: byte = 1;",
                              bounds="$fffe..$ffff"),
        "byte_array": indexer("letters[0] + 1", "var letters: array[1] of byte = (255);"),
        "local": indexer("Pick(index) + 1", "var count: byte = 254; index: byte = 1;", local),
        "qualified": indexer("ByteSrc.Pick(0) + 1"),
        "getter": indexer("ByteSrc.Count + 1"),
        "alias": indexer("Pick(2) + 1", routines=alias),
        "uses": indexer("Pick(3) + 1", "uses ByteSrc;"),
        "arity": indexer("Pick()", routines=alias),
        "outside": indexer("0", "var index: byte = 1;").replace("numbers[0]", "index"),
        "wrong_store": ("unit Indexer; interface function Value: word; implementation "
                        "var numbers: array[1] of word; var index: byte; "
                        "function Value: word; begin numbers[index] := index; "
                        "Value := numbers[0] end; end."),
        "low_range": indexer("digit - 1", "var digit: byte = 0;"),
        "depth_eight": nested(8),
        "depth_nine": nested(9),
    }

    def scenario(check, build, run, select):
        check("initialize a standalone session", "jsr runtime_init\nbcc +\njmp done\n+")
        build("owner")
        run(31, word=True)
        check("park a module with mixed-width stores", "jsr park_library")
        run(32, word=True)
        for name, value in (("mixed", 111), ("product", 111), ("far", 222),
                            ("negative", 111), ("upper_word", 222), ("byte_array", 222),
                            ("local", 222)):
            build(name)
            run(value, word=True)
        check("a byte-returning local routine ran exactly once", """
            lda near_vars+state_width
            +assert_a $ff
        """)
        for name in ("qualified", "getter", "alias", "uses"):
            build("source")      # Reset the provider's byte before each binding path.
            build(name)
            getter = name == "getter"
            run(111 if getter else 222, word=True)
            count = 254 if getter else 255
            check("the provider kept its declared byte ABI", f"""
                lda near_vars+2*state_width
                +assert_a {count}
            """)
        check("remember the caller's linked page", "lda module_pages+1\nsta $0818")
        build("source_revised")
        check("replacing the byte provider keeps the existing caller linked", """
            lda module_pages+1
            cmp $0818
            beq +
            jmp done
        +
        """)
        select(1)
        run(111, word=True)
        for name in ("arity", "outside", "wrong_store"):
            build(name, 2)
        build("low_range")
        check("subtraction from a byte keeps full word range checking", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
        """)
        build("depth_eight")
        run(111, word=True)
        build("depth_nine", 3)
        run(111, word=True)

    unit_workflow(tmp, "byte operands in word array subscripts", fixtures, scenario)


def wide_arrays_workflow(tmp):
    owner = (ROOT / "examples/wordpage.pas").read_text()
    fixtures = {
        "owner": owner,
        "caller": unit("Caller", "WordPage.Value()").replace(": byte", ": word"),
        "past_end": owner.replace("cells[0]", "cells[128]"),
        "excess": owner.replace("array[255]", "array[257]"),
        "bytes": ("unit BigByte; interface function Value: byte; implementation "
                  "var cells: array[512] of byte; function Value: byte; "
                  "begin cells[511] := $a5; Value := cells[511] end; end."),
        "words": ("unit BigWord; interface function Value: word; implementation "
                  "var cells: array[256] of word = ($1234); function Value: word; "
                  "begin cells[255] := $beef; Value := cells[255] + cells[0] end; end."),
        "upper_base": ("unit Top; interface function Value: byte; implementation "
                       "var pad: array[256] of byte; cells: array[256] of byte; "
                       "function Value: byte; begin cells[255] := 17; "
                       "Value := cells[255] end; end."),
        "dead": ("unit Dead; interface function Value: byte; implementation "
                 "var first: array[1] of byte; cells: array[511] of byte; "
                 "function Ghost: byte; begin Ghost := cells[510] end; "
                 "function Value: byte; begin Value := first[0] end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize and dirty a private upper page", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda #$5a
            sta array_upper_ram
            sta array_upper_ram+$100
        """)
        build("owner")
        check("publication clears only the owner's upper page", """
            lda array_upper_ram
            +assert_a 0
            lda array_upper_ram+$100
            +assert_a $5a
            lda module_heap_providers
            +assert_a provider_array_wide
        """)
        run(0x0101, word=True)
        check("word at offset 255 crosses between logical pages", """
            lda array_data_ram+255
            +assert_a 1
            lda array_upper_ram
            +assert_a 1
        """)
        build("caller")
        check("release code without clearing the two array pages", "jsr park_library")
        run(0x0202, word=True)
        build("excess", 3)
        select(1)
        run(0x0303, word=True)
        build("past_end")
        check("reject an index at length without modifying the upper page", """
            lda #$5a
            sta array_upper_ram
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
            lda array_upper_ram
            +assert_a $5a
        """)
        build("bytes")
        run(0xa5)
        check("write byte 511 in the owning DLL", """
            lda array_upper_ram+2*$100+255
            +assert_a $a5
        """)
        build("words")
        run(0xd123, word=True)
        build("upper_base")
        run(17)
        check("seed an unused upper page", "lda #$5a\nsta array_upper_ram+5*$100")
        build("dead")
        run(0)
        check("pruning the wide read preserves unused upper backing", """
            lda module_heap_providers+5
            +assert_a 0
            lda array_upper_ram+5*$100
            +assert_a $5a
        """)

    unit_workflow(tmp, "typed arrays across two private pages", fixtures, scenario)


def array_slices_workflow(tmp):
    sample = (ROOT / "examples/pageinit.pas").read_text()
    fixtures = {
        "plain": unit("PageInit", "17").replace(": byte", ": word"),
        "cross": sample,
        "lower_only": sample.replace("array[255]", "array[254]").replace("$cafe, 0, $32", "$1234"),
        "upper": (
            "unit Upper; interface function Value: byte; implementation "
            "var pad: array[511] of byte; cell: array[1] of byte = ($a5); "
            "function Value: byte; begin Value := cell[0] end; end."
        ),
        "full_list": (
            "unit Upper; interface function Value: byte; implementation "
            "var data: array[512] of byte = (" + "0," * 511 + "$a5); "
            "function Value: byte; begin Value := data[511] end; end."
        ),
        "long": (
            "unit LongInit; interface function Value: byte; implementation "
            "var data: array[400] of byte = (1," + "0," * 279 + "$a5); "
            "function Value: byte; begin Value := data[0] + data[280] end; end."
        ),
        "grouped": (
            "unit Group; interface function Value: word; implementation "
            "var pad: array[254] of byte; a,b: array[2] of word = ($0102,$0304); "
            "function Value: word; begin Value := a[1] + b[0] end; end."
        ),
        "dead": (
            "unit Dead; interface function Value: byte; implementation "
            "var pad: array[256] of byte; cell: array[1] of byte = ($a5); "
            "function Ghost: byte; begin Ghost := cell[0] end; "
            "function Value: byte; begin Value := pad[0] end; end."
        ),
        "narrow": (
            "unit Narrow; interface function Value: byte; implementation "
            "var data: array[1] of byte = (7); "
            "function Value: byte; begin Value := data[0] end; end."
        ),
        "too_many": (
            "unit Excess; interface function Value: byte; implementation "
            "var data: array[512] of byte = (" + "0," * 512 + "0); "
            "function Value: byte; begin Value := data[0] end; end."
        ),
        "overflow": (
            "unit Excess; interface function Value: byte; implementation "
            "var data: array[512] of byte = (1," + "0," * 510 + "1); "
            "function Value: byte; begin Value := data[511] end; end."
        ),
    }

    def scenario(check, build, run, select):
        check("initialize the session and mark the upper initializer page", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda #$5a
            sta array_initial_upper
        """)
        build("plain")
        check("an uninitialized unit leaves the upper initializer page alone", """
            lda array_initial_upper
            +assert_a $5a
        """)
        build("cross")
        check("Emit reads the upper initializer from the same page as Parse", """
            lda #phase_parse
            jsr overlay_call
            bcc +
            jmp done
        +   lda array_initial_upper
            +assert_a $ca
            lda #phase_emit
            jsr overlay_load
            lda #$a5
            sta parse_packed_end-1
            jsr emit_canonical
            bcc +
            jmp done
        +   lda array_initial_upper
            +assert_a $ca
            lda array_initial_upper+3
            +assert_a $32
            lda parse_packed_end-1
            +assert_a $a5
            ldx #publish_source
            jsr link_with_saved_zp
            bcc +
            jmp done
        +
        """)
        check("a trimmed slice starts at the last byte of the lower page", """
            lda magic+2
            +assert_a object_array_slice
            lda array_init_offset
            +assert_a $ff
            lda array_init_length
            +assert_a 5
            lda array_init_high
            +assert_a 0
            lda initial_count
            +assert_a 1
            lda array_data_ram+$ff
            +assert_a $fe
            lda array_upper_ram
            +assert_a $ca
            lda array_upper_ram+1
            +assert_a 0
        """)
        build("lower_only")
        check("a wide array with lower-only initial values clears the upper work page", """
            lda array_work_pages+1
            +assert_a >array_initial_upper
            lda array_initial_upper
            +assert_a 0
            lda array_upper_ram
            +assert_a 0
        """)
        run(0x1235, word=True)
        for name, corrupt in (
            ("reserved flags", "lda #4\nsta array_init_high"),
            ("empty length", "lda #0\nsta array_init_length"),
            ("destination overflow", "lda #1\nsta array_init_high"),
        ):
            build("cross")
            check(f"reject {name} without publishing", f"""
                {corrupt}
                ldx #$ff
                jsr link_with_saved_zp
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_cache
            """)
            run(0xcaff, word=True)
        check("release code from the initialized array", "jsr park_library")
        run(0xcb00, word=True)
        build("upper")
        check("the last cell needs only one initializer byte", """
            lda magic+2
            +assert_a object_array_slice
            lda array_init_high
            +assert_a 1
            lda array_init_offset
            +assert_a $ff
            lda array_init_length
            +assert_a 1
        """)
        run(0xa5)
        build("full_list")
        run(0xa5)
        build("long")
        check("a slice longer than 256 bytes occupies an extended object", """
            lda magic+2
            +assert_a object_array_slice+1
            lda array_init_offset
            +assert_a 0
            lda array_init_high
            +assert_a 2
            lda array_init_length
            +assert_a 25
        """)
        run(0xa6)
        check("release code with an extended initializer", "jsr park_library")
        run(0xa6)
        build("grouped")
        run(0x0406, word=True)
        check("dirty the upper page before publishing dead wide code", "lda #$5a\nsta array_upper_ram+4*$100")
        build("dead")
        check("unreachable wide code does not publish the upper initializer", """
            lda module_heap_providers+4
            +assert_a 0
            lda array_upper_ram+4*$100
            +assert_a $5a
        """)
        run(0)
        build("too_many", 3)
        build("overflow", 3)
        build("narrow")
        check("a slice requires a live wide array import", """
            lda #0
            sta array_init_offset
            lda #1
            sta array_init_high
            lda #object_array_slice
            sta magic+2
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(7)

    unit_workflow(tmp, "initialized slices across both array pages", fixtures, scenario,
                  cycle_limit=9_000_000)


def array_parameters_workflow(tmp):
    provider = (ROOT / "examples/arrmath.pas").read_text()
    caller = (ROOT / "examples/arrcall.pas").read_text()
    byte_provider = (
        "unit ByteRef; interface procedure Patch(var cells: array of byte); "
        "implementation procedure Patch(var cells: array of byte); "
        "begin if cells[0] = $a5 then cells[0] := cells[0] + 1 end; end."
    )
    fixtures = {
        "provider": provider,
        "caller": caller,
        "replacement": provider.replace("items[0] + step;", "items[0] + step + 1;"),
        "incompatible": provider.replace("array of word", "array of byte")
                                .replace("items[0] + step;", "items[0] + 1;")
                                .replace("Bump := items[0]", "Bump := step"),
        "wrong_width": caller.replace("of word", "of byte"),
        "element_argument": caller.replace("Bump(2, data)", "Bump(2, data[10])"),
        "cross_page": caller.replace("var data:", "var pad: array[255] of byte; data:")
                            .replace("(10, 20)", "($cafe, 20)"),
        "proxy": (
            "unit Proxy; interface function Touch(var items: array of word): word; "
            "implementation uses ArrMath; "
            "function Touch(var cells: array of word): word; "
            "begin Touch := Bump(0, cells) end; end."
        ),
        "forward": caller.replace("ArrMath.Bump(2, data)", "Proxy.Touch(data)"),
        "byte_provider": byte_provider,
        "byte_caller": (
            "unit ByteCall; interface function Value: byte; implementation "
            "var data: array[511..511] of byte = ($a5); "
            "procedure Patch(var cells: array of byte); external ByteRef.Patch; "
            "function Value: byte; begin Patch(data); Value := data[511] end; end."
        ),
        "byte_out_of_bounds": byte_provider.replace("cells[0]", "cells[1]"),
        "extended": caller.replace("ArrCall;", "ExtRef;")
                          .replace("ArrMath.Bump(2, data)", " + ".join(["ArrMath.Bump(1, data)"] * 4)),
        "private": (
            "unit Private; interface function Value: word; implementation "
            "var data: array[3] of word = (123); "
            "function PeekRef(var cells: array of word): word; forward; "
            "function Value: word; begin Value := PeekRef(data) end; "
            "function PeekRef(var cells: array of word): word; "
            "begin PeekRef := cells[0] end; end."
        ),
    }

    def scenario(check, build, run, select):
        check("initialize the session", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        check("array exports require the typed object format and reject raw Run", """
            lda magic+2
            +assert_a object_array_abi
            lda exports+8
            +assert_a signature_array|signature_array_word|12|type_word
            lda #6
            sta run_arg_bytes
            lda #0
            jsr run_export
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_arguments
            lda #6
            jsr run_export
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_arguments
            lda active_overlay
            +assert_a phase_emit
            lda #0
            sta run_arg_bytes
        """)
        build("caller")
        check("a legacy object version cannot request a typed import", """
            lda #object_array_slice
            sta magic+2
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_link
            lda link_error_reason
            +assert_a import_signature_mismatch
        """)
        run(12, word=True)
        run(14, word=True)
        check("park the caller and its typed dependency", "jsr park_library")
        run(16, word=True)
        check("remember the linked caller", "lda module_pages+1\nsta $0818")
        build("replacement")
        check("a compatible replacement keeps the caller linked", """
            lda module_pages+1
            cmp $0818
            beq +
            jmp done
        +
        """)
        select(1)
        run(19, word=True)
        build("incompatible", 4)
        check("live export comparison detects the element-width change", """
            lda link_error_reason
            +assert_a export_signature_changed
        """)
        run(22, word=True)
        build("wrong_width", 2)
        build("element_argument", 2)
        build("cross_page")
        run(0xcb01, word=True)
        check("the callee wrote the caller's physical array pages", """
            lda array_data_ram+$1ff
            +assert_a 1
            lda array_upper_ram+$100
            +assert_a $cb
        """)
        build("proxy")
        build("forward")
        run(11, word=True)
        build("byte_provider")
        build("byte_caller")
        run(0xa6)
        build("byte_out_of_bounds")
        select(4)
        check("a forwarded reference preserves its actual length", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
            lda array_data_ram+4*$100
            +assert_a $a6
        """)
        build("private")
        check("a reachable private array call also selects the new ABI", """
            lda magic+2
            +assert_a object_array_abi
        """)
        run(123, word=True)
        build("extended")
        check("the typed interface fits on a two-page object", """
            lda magic+2
            +assert_a object_array_abi+1
        """)
        run(60, word=True)

    unit_workflow(tmp, "typed open array parameters across DLLs", fixtures, scenario)


def heap_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    fixtures = {
        "alloc": word_unit("Alloc", "Heap.Alloc(513)"),
        "read": word_unit("Read", "Heap.Read(257, 255)"),
        "write": word_unit("Write", "Heap.Write(257, 255, 4660)"),
        "write_last": word_unit("Write", "Heap.Write(257, 511, 48879)"),
        "read_last": word_unit("Read", "Heap.Read(257, 511)"),
        "past_end": word_unit("Read", "Heap.Read(257, 512) + 1234"),
        "overflow": word_unit("Read", "Heap.Read(257, 65535)"),
        "free": word_unit("Drop", "Heap.Free(257)"),
        "stale": word_unit("Read", "Heap.Read(257, 255)"),
        "reused": word_unit("Read", "Heap.Read(513, 255)"),
        "full": word_unit("Full", "Heap.Alloc(4096)"),
        **{f"bad_alloc_{size}": word_unit("Full", f"Heap.Alloc({size})")
           for size in (0, 4097, 0xff00, 0xff01, 0xffff)},
        "bad_arity": word_unit("Full", "Heap.Alloc(10, 20)"),
        "shadow": word_unit("Heap", "1"),
        "lib": ("unit Args; interface function Sum(a: word; b: word; c: word): word; "
                "implementation function Sum(p: word; q: word; r: word): word; "
                "begin Sum := r + q + p end; end."),
        "alias": ("unit Invoke; interface function Value: word; implementation "
                  "function Total(a: word; b: word; c: word): word; external Args.Sum; "
                  "function Relay(a: word; b: word): word; "
                  "begin Relay := b + Total(a, b, a) + a end; "
                  "function Value: word; begin Value := 1 + Relay(256, 4096) end; end."),
        "bad_lib": ("unit Args; interface function Sum(a: word): word; "
                    "implementation function Sum(a: word): word; begin Sum := a end; end."),
        "bad_alias": ("unit Invoke; interface function Value: word; implementation "
                      "function Total(a: word): word; external Args.Sum; "
                      "function Value: word; begin Value := Total(1, 2) end; end."),
        "bad_qualified": word_unit("Invoke", "Args.Sum(2, 3)"),
    }

    def scenario(check, build, run, select):
        def run_error(error):
            check(f"run fails with {error}", f"""
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a {error}
            """)

        check("REU init", "jsr runtime_init\nbcc +\njmp done\n+")
        build("alloc")
        check("heap has not activated during link", "lda active_heap_providers\n+assert_a 0")
        check("mark the word and block slices after compilation", """
            lda #$02
            sta heap_read
            sta heap_transfer
        """)
        run(257, word=True)
        check("allocation leaves the word and block slices untouched", """
            lda active_heap_providers
            +assert_a heap_provider_alloc
            lda heap_read
            +assert_a $02
            lda heap_transfer
            +assert_a $02
        """)
        build("read")
        check("Parse and Emit evict heap code while preserving the handle", """
            lda active_heap_providers
            and #heap_window_providers
            +assert_a 0
            lda heap_counts
            +assert_a 3
            lda runnable_slots
            and #1
            +assert_a 0
        """)
        run(0, word=True)
        build("write")
        run(4660, word=True)
        select(1)
        run(4660, word=True)
        build("write_last")
        run(48879, word=True)
        build("read_last")
        run(48879, word=True)
        check("a read loads its two code slices and keeps the 513-byte extent", """
            lda active_heap_providers
            +assert_a heap_provider_word+heap_provider_transfer
            lda heap_gen
            +assert_a 1
            lda heap_counts
            +assert_a 3
        """)
        for entry, args in (("heap_write", (257, 511, 0xcafe)),
                            ("heap_read", (257, 511))):
            pushes = "\n".join(f"lda #{byte}\npha" for word in args
                               for byte in (word & 0xff, word >> 8))
            check(f"{entry} reads an argument across the hardware stack wrap", f"""
                php
                sei
                tsx
                stx $0818
                ; The final argument spans $0100 and $01ff.
                ldx #{2 * len(args) - 2}
                txs
                {pushes}
                jsr {entry}
                tay
                stx $0819
                tsx
                stx $081a
                ldx $0818
                txs
                plp
                tya
                +assert_a $fe
                lda $0819
                +assert_a $ca
                lda $081a
                +assert_a $fe
                lda last_error
                +assert_a 0
            """)
        check("multi-page bulk transfer from one handle", """
            ldy #0
        -   tya
            sta $7000,y
            iny
            bne -
            lda #$a5
            sta $7100
            lda #$f1
            sta $7101
            lda #$90
            sta heap_command
            lda #10
            sta heap_offset
            lda #0
            sta heap_offset+1
            sta dma_c64
            lda #$70
            sta dma_c64+1
            lda #2
            sta dma_len
            lda #1
            sta dma_len+1
            lda #1
            ldx #1
            jsr heap_transfer
            bcc +
            jmp done
        +   lda #$91
            sta heap_command
            lda #$72
            sta dma_c64+1
            lda #1
            ldx #1
            jsr heap_transfer
            bcc +
            jmp done
        +   ldy #0
        -   lda $7200,y
            sta $0810
            cmp $7000,y
            beq +
            jmp done
        +   iny
            bne -
            lda $7300
            +assert_a $a5
            lda $7301
            +assert_a $f1
        """)
        for name in ("past_end", "overflow"):
            build(name)
            run_error(11)
        build("free")
        run(1, word=True)
        run_error(10)
        build("stale")
        run_error(10)
        check("mark the byte just beyond the next allocation", """
            lda #$a5
            sta $7401
            lda #1
            sta dma_c64
            sta dma_reu
            sta dma_len
            lda #$74
            sta dma_c64+1
            lda #heap_data_page+2
            sta dma_reu+1
            lda #0
            sta dma_reu+2
            sta dma_len+1
            lda #$90
            jsr dma
        """)
        select(0)
        run(513, word=True)
        check("reuse clears all 513 requested bytes with increment mode restored", """
            lda #heap_provider_transfer
            sta required_heap_providers
            jsr activate_providers
            lda $df0a
            and #$c0
            +assert_a 0
            lda #0
            sta heap_offset
            sta heap_offset+1
            sta dma_c64
            lda #$72
            sta dma_c64+1
            lda #1
            sta dma_len
            lda #2
            sta dma_len+1
            lda #$91
            sta heap_command
            lda #1
            ldx #2
            jsr heap_transfer
            bcc +
            jmp done
        +   ldy #0
        -   lda $7200,y
            ora $7300,y
            bne +
            iny
            bne -
            lda $7400
        +   +assert_a 0
            lda #1
            sta dma_c64
            sta dma_reu
            sta dma_len
            lda #$74
            sta dma_c64+1
            lda #heap_data_page+2
            sta dma_reu+1
            lda #0
            sta dma_len+1
            sta $7401
            lda #$91
            jsr dma
            lda $7401
            +assert_a $a5
        """)
        build("stale")
        run_error(10)
        build("reused")
        run(0, word=True)
        build("full")
        run_error(9)
        for length in (0, 4097, 0xff00, 0xff01, 0xffff):
            build(f"bad_alloc_{length}")
            run_error(11)
        build("bad_arity", 4)
        build("shadow", 4)
        build("lib")
        run_error(8)
        build("alias")
        run(8961, word=True)
        build("bad_lib", 4)
        build("bad_alias", 2)
        build("bad_qualified", 4)
        check("park DLLs with heap still in use", "jsr park_library")
        run(8961, word=True)
        select(1)
        run(0, word=True)

    unit_workflow(tmp, "scalar ABI and REU heap", fixtures, scenario)


def run_entry_workflow(tmp):
    fixtures = {
        "leaf": unit("Leaf", "10").replace(": byte", ": word"),
        "requires_arg": (
            "unit NeedsArg; interface function Value(n: word): word; "
            "implementation function Value(n: word): word; "
            "begin Value := Leaf.Value + Heap.Alloc(n) end; end."
        ),
        "caller": unit("Caller", "NeedsArg.Value(1)").replace(": byte", ": word"),
        "three": (
            "unit Three; interface function Mix(a, b, c: word): word; "
            "implementation function Mix(a, b, c: word): word; "
            "begin Mix := a + a + b + c + c + c end; end."
        ),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        check("empty selection leaves the runner in REU", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_empty
            lda active_overlay
            +assert_a $ff
        """)
        build("leaf")
        build("requires_arg")
        check("park the library before trying the parameterized export", "jsr park_library")
        check("rejected entry leaves code and providers in REU", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_arguments
            lda active_overlay
            +assert_a phase_emit
            lda runnable_slots
            ora module_pages
            ora module_pages+1
            ora active_heap_providers
            +assert_a 0
        """)
        build("caller")
        run(267, word=True)
        check("valid caller restores the DLLs and activates the heap", """
            lda active_overlay
            +assert_a phase_run
            lda window
            +assert_a $20
            lda window+1
            +assert_a <ensure_resident
            lda module_pages
            beq .bad
            lda module_pages+1
            bne +
        .bad:
            jmp done
        +   lda active_heap_providers
            +assert_a heap_provider_alloc
        """)
        select(1)
        check("warm parameterized entry still requires arguments", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_arguments
            lda heap_counts
            +assert_a 1
        """)
        check("named call cleans up arguments on a runtime error", """
            tsx
            stx $0818
            lda #0
            sta run_arguments
            sta run_arguments+1
            lda #2
            sta run_arg_bytes
            lda #0
            jsr run_export
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_heap_range
            tsx
            txa
            cmp $0818
            beq +
            jmp done
        +
        """)
        build("three")
        check("named call pushes three words in order and preserves the result", """
            tsx
            stx $0818
            ldx #5
        -   lda words,x
            sta run_arguments,x
            dex
            bpl -
            lda #6
            sta run_arg_bytes
            lda #0
            jsr run_export
            bcc +
            jmp done
        +   +assert_a $ba
            txa
            +assert_a $55
            tsx
            txa
            cmp $0818
            beq +
            jmp done
        words: !word $1122,$3344,$5566
        +
        """)

    unit_workflow(tmp, "F3 entry checks before REU activation", fixtures, scenario)


def heap_capacity_workflow(tmp):
    fixtures = {
        "alloc": unit("Alloc", "Heap.Alloc(512)").replace(": byte", ": word"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("alloc")
        run(257, word=True)       # Also fetches and initializes the provider.
        check("eight allocations occupy all heap pages", """
            ldy #2
        fill:
            sty $0812
            lda #0
            ldx #2
            jsr alloc_bytes
            cmp $0812
            beq +
            jmp done
        +   txa
            +assert_a 1
            ldy $0812
            iny
            cpy #9
            bne fill
            lda #0
            ldx #2
            jsr alloc_bytes
            +assert_a 0
            lda last_error
            +assert_a err_heap_full
        """)
        check("fragmentation needs adjacent free pages", """
            lda #2
            jsr free_first_generation
            lda #4
            jsr free_first_generation
            lda #6
            jsr free_first_generation
            lda #8
            jsr free_first_generation
        """)
        check("a three-page allocation cannot span a gap", """
            lda #1
            ldx #2                ; 513 bytes needs three adjacent pages
            jsr alloc_bytes
            +assert_a 0
            lda last_error
            +assert_a err_heap_full
        """)
        check("the allocator reuses six contiguous freed pages", """
            lda #3
            jsr free_first_generation
            lda #0
            ldx #6                ; freed slots 2 through 4 make six pages
            jsr alloc_bytes
            +assert_a 2
            txa
            +assert_a 2
            lda heap_first+1
            +assert_a 2
            lda heap_counts+1
            +assert_a 6
        """)
        check("a reused span records its end without changing neighboring blocks", """
            ldx #2
        -   lda heap_page_end,x
            +assert_a 8
            inx
            cpx #8
            bne -
            lda heap_page_end+1
            +assert_a 2
            lda heap_page_end+8
            +assert_a 10
        """)
        check("generation 255 retires the first slot", """
            lda #1
            jsr free_first_generation
            ldy #2
        recycle:
            sty $0812
            lda #1
            ldx #0
            jsr alloc_bytes
            +assert_a 1
            txa
            cmp $0812
            beq +
            jmp done
        +   tax
            lda #1
            jsr free_bytes
            +assert_a 1
            ldy $0812
            iny
            bne recycle
            lda #1
            ldx #0
            jsr alloc_bytes
            +assert_a 3
            txa
            +assert_a 2
            lda #1
            ldx #1
            jsr free_bytes
            +assert_a 0
            lda last_error
            +assert_a err_heap_handle
            lda heap_gen
            +assert_a 255
            lda heap_counts
            +assert_a 0
            jmp heap_checks_done

        free_first_generation:
            ldx #1
            jsr free_bytes
            +assert_a 1
            rts
        free_bytes:
            sta heap_arg_low
            lda #<heap_free
            ldy #>heap_free
            jmp call_heap
        alloc_bytes:
            sta heap_arg_low
            lda #<heap_alloc
            ldy #>heap_alloc
        call_heap:
            sta heap_call+1
            sty heap_call+2
            ldy #0
            sty last_error
            ; Push the low byte first, followed by the high byte.
            lda heap_arg_low
            pha
            txa
            pha
        heap_call:
            jsr heap_alloc
            tay
            pla
            pla
            tya
            rts
        heap_arg_low: !byte 0
        heap_checks_done:
        """)
        check("an occupied block can end at the outer heap boundary", """
            jsr reset_heap
            lda #0
            ldx #16
            jsr alloc_bytes
            +assert_a 1
            lda heap_page_end
            +assert_a 16
            lda heap_page_end+15
            +assert_a 16
            lda #1
            ldx #0
            jsr alloc_bytes
            +assert_a 0
            lda last_error
            +assert_a err_heap_full
            lda #1
            jsr free_first_generation
            lda #1
            ldx #0
            jsr alloc_bytes
            +assert_a 1
            txa
            +assert_a 2
            lda heap_page_end
            +assert_a 1
            lda heap_page_end+15
            +assert_a 0
        """)

    unit_workflow(tmp, "REU heap fragmentation and handle retirement", fixtures, scenario)


def named_type_workflow(tmp):
    provider = (ROOT / "examples/typedemo.pas").read_text()
    caller = (ROOT / "examples/typeuse.pas").read_text()

    def unit(declarations, body="Value := 0", result="word"):
        name = "AliasB" if result == "byte" else "Alias"
        return (f"unit {name}; interface function Value: {result}; "
                f"implementation {declarations} function Value: {result}; "
                f"begin {body} end; end.")

    fixtures = {
        "provider": provider,
        "replacement": provider.replace("Count", "word").replace("Flag", "boolean")
                               .replace("type word = integer;\n     boolean = boolean;\n", "")
                               .replace("Total + step", "Total + step + 1"),
        "client": caller,
        "aggregate": unit("type Letter = char; Code = Letter; var a: array[1] of Code = ('A'); "
                          "var p: ^Letter;", "p := @a[0]; p^ := 'B'; Value := a[0]", result="byte"),
        "boolean": unit("type Flag = boolean; var on: Flag = true; var result: word;",
                        "if on then result := 7; Value := result"),
        "unknown": unit("var n: Missing;"),
        "self": unit("type Ix = Ix;"),
        "reserved": unit("type word = byte;"),
        "duplicate": unit("type Ix = word; ix = byte;"),
        "duplicate_var": unit("type Ix = word; var Ix: word;"),
        "duplicate_const": unit("const Ix = 1; type Ix = word;"),
        "const_as_type": unit("const Ix = 1; var n: Ix;"),
        "type_as_value": unit("type Ix = word;", "Value := Ix"),
        "bool_pointer": unit("type Flag = boolean; var p: ^Flag;"),
        "byte_parameter": unit("type Cell = byte; function Pick(x: Cell): word; "
                               "begin Pick := 1 end;"),
        "full": unit("type " + " ".join(f"T{i} = word;" for i in range(8)) +
                     " const " + " ".join(f"C{i}: T{i} = {i};" for i in range(8)),
                     "Value := C7"),
        "overflow": unit("type " + " ".join(f"T{i} = word;" for i in range(17))),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        build("client")
        run(3, word=True)
        run(5, word=True)
        build("replacement")
        select(1)
        run(4, word=True)
        check("park both DLLs before calling the replacement", "jsr park_library")
        run(7, word=True)
        build("aggregate")
        run(ord("B"))
        build("boolean")
        run(7, word=True)
        for name in ("unknown", "self", "reserved", "duplicate", "duplicate_var",
                     "duplicate_const", "const_as_type", "type_as_value",
                     "bool_pointer", "byte_parameter"):
            build(name, 2)
        build("full")
        run(7, word=True)
        build("overflow", 3)
        run(7, word=True)

    unit_workflow(tmp, "named scalar types and live DLL signatures", fixtures, scenario)


def named_aggregate_type_workflow(tmp):
    def unit(declarations, body="Value := 0", returns="word"):
        return (f"unit Shapes; interface function Value: {returns}; "
                f"implementation {declarations} function Value: {returns}; "
                f"begin {body} end; end.")

    word_row = "type Row = array[4..6] of word;"
    fixtures = {
        "provider": (ROOT / "examples/arrmath.pas").read_text(),
        "example": (ROOT / "examples/aliasarr.pas").read_text(),
        "cross_page": unit(
            "type Pad = array[255] of byte; Row = array[4..6] of word; "
            "CopyRow = Row; var padding: Pad; cells: CopyRow = ($1234,$5678); "
            "var p: ^word;",
            "p := @cells[4]; p^ := p^ + 1; Value := cells[4]"),
        "max_byte": unit("type Full = array[512] of byte; var data: Full; var ok: word;",
                         "data[511] := $e7; if data[511] = $e7 then ok := 1; Value := ok"),
        "different_shapes": unit(
            "const First = 333; type One = array[First..First] of word; "
            "Two = array[2..3] of word; Three = One; var a: Three = (100); "
            "var b: Two = (7,8);",
            "b[2] := b[3]; Value := a[333] + b[2]"),
        "string_provider": (ROOT / "examples/strops.pas").read_text(),
        "string_client": (ROOT / "examples/usestr.pas").read_text().replace(
            "var padding:", "type Text = string[8]; Caption = Text;\nvar padding:").replace(
            "item: string[8]", "item: Caption"),
        "string_concat": unit("type Label = string[8]; var text: Label = 'A';",
                              "text := text + 'BC'; Value := Length(text)"),
        "too_large": unit("type Big = array[257] of word;"),
        "empty": unit("type Empty = array[0] of byte;"),
        "reversed": unit("type Bad = array[9..8] of word;"),
        "empty_string": unit("type Empty = string[0];"),
        "oversized_string": unit("type Big = string[256];"),
        "nested": unit(word_row + " type Nested = array[4] of Row;"),
        "reserved": unit("type string = word;"),
        "pointer": unit(word_row + " var p: ^Row;"),
        "constant": unit(word_row + " const n: Row = 1;"),
        "reu": unit(word_row + " var a: reu Row;"),
        "public": ("unit Shapes; interface " + word_row +
                   " var a: Row; function Value: word; implementation "
                   "function Value: word; begin Value := 1 end; end."),
        "bad_binding": unit("type Bytes = array[4..6] of byte; var a: Bytes;",
                            "Value := ArrMath.Bump(1, a)"),
        "bad_index": unit(word_row + " var a: Row;", "Value := a[3]"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        build("example")
        run(12, word=True)
        check("park the caller and its open-array provider", "jsr park_library")
        run(14, word=True)
        build("cross_page")
        run(0x1235, word=True)
        run(0x1236, word=True)
        build("max_byte")
        run(1, word=True)
        build("different_shapes")
        run(108, word=True)
        for name in ("too_large", "empty", "reversed", "empty_string", "oversized_string"):
            build(name, 3)
        for name in ("nested", "reserved", "pointer", "constant", "reu", "public", "bad_binding"):
            build(name, 2)
        run(108, word=True)
        build("bad_index")
        check("an aliased array retains its original lower bound", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
        """)
        build("string_provider")
        build("string_client")
        run(0x102, word=True)
        check("park the borrowed string caller and provider", "jsr park_library")
        run(2, word=True)
        build("string_concat")
        run(3, word=True)
        run(5, word=True)

    unit_workflow(tmp, "array and bounded string aliases", fixtures, scenario)


def record_workflow(tmp):
    def unit(declarations, body="Value := 0"):
        return ("unit Shapes; interface function Value: word; implementation "
                f"{declarations} function Value: word; begin {body} end; end.")

    data_type = "type Item = record key: word; tag: byte; end;"
    owned_record = data_type + " var x: Item;"
    fields = ", ".join(f"Field_{index}" for index in range(16))
    fixtures = {
        "example": (ROOT / "examples/records.pas").read_text(),
        "caller": unit("", "Value := Records.Read() + 1"),
        "cross_page": unit(
            "type Item = record key, other: word; tag: byte end; "
            "var pad: array[255] of byte; var x: Item;",
            "pad[254] := 7; x.KEY := x.key + $0100; x.other := $1234; "
            "x.tag := pad[254]; Value := x.Key"),
        "layouts": unit(
            "type Octet = char; A = record LongName, Spare: Octet; shared: word end; "
            "B = record shared: byte; other, pair: word end; "
            "var first: A; var second: B; var count: word;",
            "first.LONGNAME := 'Q'; first.shared := $1234; second.shared := 9; "
            "second.other := first.shared + 2; if second.shared = 9 then count := second.other; "
            "Value := count"),
        "qualified": unit("type Item = record key: word end; var records: Item;",
                          "records.key := 123; Value := records.key"),
        "byte_subscript": unit(owned_record + " var values: array[4] of word;",
                               "x.tag := 3; values[x.tag] := 257; Value := values[x.tag]"),
        "sixteen": unit(f"type Item = record {fields}: byte end; var x: Item;",
                        "x.Field_15 := 5; if x.Field_15 = 5 then x.Field_0 := 1; Value := 16"),
        "unused_type": unit(data_type, "Value := 7"),
        "too_many": unit(f"type Item = record {fields}, extra: byte end;"),
        "too_many_types": unit(f"type Item = record {fields}: byte end; Other = record extra: byte end;"),
        "overflow": unit(data_type + " var pad: array[510] of byte; var x: Item;"),
        "empty": unit("type Item = record end;"),
        "duplicate": unit("type Item = record key: word; KEY: byte end;"),
        "duplicate_group": unit("type Item = record key, KEY: word end;"),
        "trailing_comma": unit("type Item = record key,: word end;"),
        "unknown": unit(owned_record, "Value := x.missing"),
        "bad_read_type": unit(owned_record, "Value := x.tag"),
        "bad_write_type": unit(owned_record, "x.tag := x.key; Value := 0"),
        "array_syntax": unit(owned_record, "x[0] := 1; Value := 0"),
        "pointer_syntax": unit(owned_record, "x^ := 1; Value := 0"),
        "reu": unit(data_type + " var x: reu Item;"),
        "pointer": unit(data_type + " var x: ^Item;"),
        "compound_field": unit("type Row = array[2] of word; Item = record cells: Row end;"),
        "as_array_ref": unit(owned_record, "Value := ArrMath.Bump(1, x)"),
        "provider": (ROOT / "examples/arrmath.pas").read_text(),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("example")
        run(0x0110, word=True)
        build("caller")
        run(0x0211, word=True)
        check("park the record owner and its caller", "jsr park_library")
        run(0x0311, word=True)
        build("qualified")
        run(123, word=True)
        build("byte_subscript")
        run(257, word=True)
        build("cross_page")
        run(0x0100, word=True)
        check("inspect the record spanning two arena pages", """
            lda array_data_ram+$1fe
            +assert_a 7
            lda array_data_ram+$1ff
            +assert_a 0
            lda array_upper_ram+$100
            +assert_a 1
            lda array_upper_ram+$101
            +assert_a $34
            lda array_upper_ram+$102
            +assert_a $12
            lda array_upper_ram+$103
            +assert_a 7
        """)
        check("park the spanning record", "jsr park_library")
        run(0x0200, word=True)
        build("layouts")
        run(0x1236, word=True)
        build("sixteen")
        run(16, word=True)
        build("unused_type")
        check("an unused record type imports no provider", "lda m_imports\n+assert_a 0")
        build("provider")
        select(1)
        for name in ("empty", "duplicate", "duplicate_group", "trailing_comma",
                     "unknown", "bad_read_type", "bad_write_type",
                     "array_syntax", "pointer_syntax", "reu", "pointer",
                     "compound_field", "as_array_ref"):
            build(name, 2)
        for name in ("too_many", "too_many_types", "overflow"):
            build(name, 3)
        run(7, word=True)
        select(0)
        run(0x0410, word=True)

    unit_workflow(tmp, "private record fields, aliases, and live DLLs", fixtures, scenario)


def record_initializer_workflow(tmp):
    sample = (ROOT / "examples/recinit.pas").read_text()
    inline = sample.replace("type Entry = record\n  tag: byte;\n  count: word;\n  spare: byte\nend;\n", "")
    inline = inline.replace("a, b: Entry", "a, b: record tag: byte; count: word; spare: byte end")
    fixtures = {
        "sample": sample,
        "inline": inline,
        "empty": sample.replace("('A', Start)", "()"),
        "alias": sample.replace("var pad:", "type Other = Entry;\nvar pad:").replace("a, b: Entry", "a, b: Other"),
        "too_many": sample.replace("('A', Start)", "(1, 2, 3, 4)"),
        "byte_overflow": sample.replace("'A', Start", "256, Start"),
        "word_overflow": sample.replace("'A', Start", "'A', 65536"),
        "reu": inline.replace("a, b: record", "a, b: reu record"),
        "public": ("unit RecInit; interface var a: record tag: byte end = (1); "
                   "function Value: word; implementation function Value: word; "
                   "begin Value := 1 end; end."),
        "wide_only": sample.replace("array[254]", "array[256]"),
    }

    def scenario(check, build, run, select):
        check("initialize and dirty both pages of the arena", """
            jsr runtime_init
            bcc +
            jmp done
        +   ldx #0
            lda #$ee
        -   sta array_data_ram,x
            sta array_upper_ram,x
            inx
            bne -
        """)
        build("sample")
        check("mixed widths and grouped declarations share the existing initial image ABI", """
            lda array_init_offset
            +assert_a $fe
            lda array_init_length
            +assert_a 11
            lda array_data_ram+$fe
            +assert_a 'A'
            lda array_data_ram+$ff
            +assert_a $34
            lda array_upper_ram
            +assert_a $12
            lda array_upper_ram+1
            +assert_a 0
            lda array_upper_ram+2
            +assert_a 'A'
            lda array_upper_ram+3
            +assert_a $34
            lda array_upper_ram+4
            +assert_a $12
            lda array_upper_ram+5
            +assert_a 0
            lda array_upper_ram+6
            +assert_a 0
            lda array_upper_ram+7
            +assert_a 1
            lda array_upper_ram+8
            +assert_a 3
        """)
        run(0x2569, word=True)
        check("park the code while retaining modified fields", "jsr park_library")
        run(0x256a, word=True)
        for name in ("too_many", "byte_overflow", "word_overflow"):
            build(name, 3)
        for name in ("reu", "public"):
            build(name, 2)
        run(0x256b, word=True)
        for name in ("inline", "alias", "wide_only"):
            build(name)
            run(0x2569, word=True)
        build("empty")
        run(0x0101, word=True)

    unit_workflow(tmp, "inline and initialized private records", fixtures, scenario)


def named_constants_workflow(tmp):
    def program(name, declarations, expression, dtype="word"):
        return (f"unit {name}; interface function Value: {dtype}; "
                f"implementation {declarations} function Value: {dtype}; "
                f"begin Value := {expression} end; end.")

    state = """unit Consts;
interface function Value: word;
implementation
const Start: integer = $1200 + %110100;
const Small: byte = %101;
const Alias = SMALL;
var total: reu word = (Start - 2) + 2;
var flag: byte = Alias * 2 div 2;
var hit: byte;
function Pick(Small: word): word;
begin
  Pick := Small
end;
function Check(Small: word): byte;
begin
  if Small = 256 then hit := Alias else hit := 0;
  Check := hit
end;
function Value: word;
begin
  hit := Check(256);
  if hit <> Alias then total := 0;
  if ((Alias)) <> flag then total := 0;
  if flag = Small then total := total + 257;
  Value := total + Pick(ALIAS*2) - Alias + (-Alias)
end;
end."""
    fold = "const Base = ($1200 + %110100); const Delta: byte = (17 mod 7);"
    grouped = program("Fold", fold.replace("const Delta", "(* next *) Tail_2"), "Base + Tail_2 * 2 - Tail_2")
    grouped = " " * (255 - grouped.index("Tail_2:")) + grouped
    table = "const " + " ".join(f"C{i} = {i};" for i in range(16))
    arithmetic = (
        "const ByteSum: byte = 255 + 2; const ByteProd: byte = $80 * 3; "
        "const WordSum: word = 65535 + 3; const Signed: byte = -8 div 3; "
        "const Mix = ((ByteSum + WordSum) * 7 div 4 mod 5) + 9;"
    )
    zero = program("Bad", "const A = 7 div (2 - 2);", "A").rjust(390)
    max_terms = "+".join(["1"] * TERM_CAPACITY)
    fixtures = {
        "state": state,
        "folded": program("Fold", fold, "Base + Delta * 2 - Delta"),
        "grouped": grouped,
        "inlined": program("Fold", "", "$1234 + 3 * 2 - 3"),
        "arithmetic": program("Arith", arithmetic, "ByteSum + ByteProd + Signed + Mix + WordSum"),
        "many_terms": program("Terms", f"const A = {max_terms};", "A + 1"),
        "extra_term": program("Terms", f"const A = {max_terms}+1;", "A"),
        "table": program("Table", table, "C15 + C0"),
        "too_many": program("Extra", table + " C16 = 16;", "C16"),
        "forgotten": program("Forget", "", "C15"),
        "duplicate": program("Bad", "const A = 1; a = 2;", "A"),
        "long_group_name": program("Bad", "const A = 1; Long_Name = 2;", "A"),
        "procedure": program("Proc", "const A = 2; B = A * 3; procedure Spare; begin end;", "B"),
        "variable": program("Bad", "const A = 1; var A: byte;", "A"),
        "after_var": program("Bad", "var A: word; const A = 1;", "A"),
        "export": program("Bad", "const Value = 1;", "1"),
        "private": program("Bad", "const A = 1; function A: word; begin A := 2 end;", "1"),
        "external": program("Bad", "const A = 1; function A: word; external Foo.A;", "1"),
        "self": program("Bad", "const A = A;", "A"),
        "forward": program("Bad", "const A = B; const B = 2;", "A"),
        "declaration_overflow": program("Bad", "const A: byte = 256;", "1"),
        "alias_overflow": program("Bad", "const A = 256; const B: byte = A;", "1"),
        "expression_overflow": program("Bad", "const A = 256;", "A", "byte"),
        "initializer_overflow": program("Bad", "const A = 256; var B: byte = A;", "1"),
        "assignment": program("Bad", "const A = 1;", "1").replace("begin Value", "begin A := 2; Value"),
        "invocation": program("Bad", "const A = 1;", "A()"),
        "nonconstant": program("Bad", "var V: word; const A = V + 1;", "A"),
        "qualified": program("Bad", "const A = State.Next() + 1;", "A"),
        "zero": zero,
        "zero_mod": program("Bad", "const A = 7 mod 0;", "A"),
        "wrap_zero": program("Bad", "const A: byte = 7 div (255 + 1);", "A"),
        "initializer_zero": program("Bad", "var A: word = 7 div (2 - 2);", "A"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("state")
        run(4917, word=True)
        check("park initialized state", "jsr park_library")
        run(5174, word=True)
        build("folded")
        run(4663, word=True)
        check("save the canonical object from named literals", """
            ldy #0
        -   lda meta,y
            sta $7c00,y
            lda object,y
            sta $7d00,y
            iny
            bne -
            lda m_imports
            +assert_a 0
            lda m_relocs
            +assert_a 0
        """)
        for form in ("grouped", "inlined"):
            build(form)
            check(f"{form} literals emit the same canonical object", """
                ldy #0
            -   lda meta,y
                cmp $7c00,y
                bne +
                lda object,y
                cmp $7d00,y
                bne +
                iny
                bne -
                beq ++
            +   jmp done
            ++
            """)
        build("procedure")
        run(6, word=True)
        build("arithmetic")
        run(394, word=True)
        build("many_terms")
        run(TERM_CAPACITY + 1, word=True)
        build("extra_term", 3)
        build("table")
        run(15, word=True)
        build("too_many", 3)
        build("long_group_name", 3)
        build("forgotten", 2)
        for name in ("duplicate", "variable", "after_var", "export", "private",
                     "external", "self", "forward", "assignment", "invocation", "nonconstant", "qualified"):
            build(name, 2)
        for name in ("declaration_overflow", "alias_overflow", "expression_overflow", "initializer_overflow"):
            build(name, 3)
        build("zero", 16)
        offset = zero.index("(2 - 2)")
        check("divide-by-zero points to the divisor across a source page", f"""
            lda source_diagnostic
            +assert_a 1
            lda error_at
            +assert_a <{offset}
            lda error_at+1
            +assert_a >{offset}
        """)
        for name in ("zero_mod", "wrap_zero", "initializer_zero"):
            build(name, 16)
        run(15, word=True)

    unit_workflow(tmp, "named scalar constants", fixtures, scenario)


def radix_workflow(tmp):
    header = "unit Radix; interface function Value: byte; implementation function Value: byte; begin Value := "
    byte_cases = {
        "mixed": "$aF + %10101010 + $0001",
        "folded": "$C8 * %10 div $02",
        "signed": "-$1 + %1",
        "byte_max": "$FF",
        "byte_overflow": "$100",
        "binary_overflow": "%100000000",
        "empty_hex": "$",
        "empty_bin": "%",
        "gap": "$ {split} 1",
        "hex_suffix": "$ffG",
        "binary_digit": "%102",
    }
    fixtures = {name: unit("Radix", expression) for name, expression in byte_cases.items()}
    fixtures["crossed"] = header.ljust(255) + "$fF end; end."
    for name, expression in (
        ("word_max", "$FFFF + %0"),
        ("binary_max", "%1111111111111111"),
        ("word_overflow", "$10000"),
        ("binary_word_overflow", "%10000000000000000"),
    ):
        fixtures[name] = unit("Wide", expression).replace(": byte", ": word")

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name, value in (("mixed", 90), ("folded", 72), ("signed", 0),
                            ("byte_max", 255), ("crossed", 255)):
            build(name)
            run(value)
        for name in ("byte_overflow", "binary_overflow"):
            build(name, 3)
        for name in ("empty_hex", "empty_bin", "gap", "hex_suffix", "binary_digit"):
            build(name, 2)
        for name in ("word_max", "binary_max"):
            build(name)
            run(65535, word=True)
        for name in ("word_overflow", "binary_word_overflow"):
            build(name, 3)
        run(65535, word=True)

    unit_workflow(tmp, "hexadecimal and binary Pascal literals", fixtures, scenario)


def char_workflow(tmp):
    header = "unit Chars; interface function Value: char; implementation function Value: char; begin Value := "
    fixtures = {
        "chars": (ROOT / "examples/chars.pas").read_text(),
        "caller": unit("Caller", "Chars.Value()"),
        "escaped": header + "'''' end; end.",
        "space": header + "' ' end; end.",
        "lowercase": header + "'a' end; end.",
        "word": unit("Wide", "256 + 'A'").replace(": byte", ": word"),
        "condition": ("unit Chars; interface function Value: char; implementation var ch: char = 'Z'; "
                      "function Value: char; begin if 'a' > ch then ch := ''''; Value := ch end; end."),
        "page": header.ljust(255) + "'@' end; end.",
        "empty": header + "'' end; end.",
        "multiple": header + "'AB' end; end.",
        "unterminated": header + "'A",
        "newline": header + "'\n' end; end.",
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("chars")
        build("caller")
        run(33)
        for name, value in (("escaped", 39), ("space", 32), ("lowercase", 97),
                            ("condition", 39), ("page", 64)):
            build(name)
            run(value)
        check("park the character result and its caller", "jsr park_library")
        select(1)
        run(64)
        build("word")
        run(321, word=True)
        for name in ("empty", "multiple", "unterminated", "newline"):
            build(name, 2)
        run(321, word=True)

    unit_workflow(tmp, "Pascal character literals and byte ABI", fixtures, scenario)


def comment_workflow(tmp):
    header = "unit Notes; interface function Value: byte; implementation function Value: byte; begin Value := "
    crossed = header.ljust(255) + "(*" + "x" * 254 + "*)"  # opener at 255, closer at 511
    assert crossed[255:257] == "(*" and crossed[511:513] == "*)"
    prefix = header.replace("implementation ", "implementation var If_2: byte; ")
    prefix = prefix.replace("begin Value", "begin If_2 := 7; Value")
    prefix = " " * (255 - prefix.index("If_2 :=")) + prefix
    fixtures = {
        "crossed": crossed + "2 (* {ignored} **) * {ignored (* } (3+4) end; end. (* done *)",
        "group": header.ljust(255) + "(2 + 3) end; end.",
        "names": "unit{one}Notes; interface function Value:byte; implementation "
                 "function Value:byte; begin Value{two}:={three}9 end; end.{tail}",
        "brace_eof": header + "2 {",
        "star_eof": header + "2 (* unfinished*",
        "split_name": header.replace("interface", "inter{split}face") + "2 end; end.",
        "split_number": header + "1(* split *)2 end; end.",
        "keyword_prefix": prefix + "If_2 end; end.",
        "keyword_miss": " " * 255 + header.replace("unit", "uNiK", 1) + "2 end; end.",
        "at_capacity": (header + "42 end; end.").ljust(2045) + "{}",
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for label, value in (("crossed", 14), ("group", 5), ("names", 9),
                             ("keyword_prefix", 7), ("at_capacity", 42)):
            build(label)
            run(value)
        for label in ("brace_eof", "star_eof"):
            build(label, 2)
            end = len(fixtures[label])
            check("unterminated comment points at EOF", f"""
                lda error_at
                +assert_a {end & 255}
                lda error_at+1
                +assert_a {end >> 8}
            """)
        build("split_name", 2)
        build("split_number", 2)
        build("keyword_miss", 2)
        check("late keyword mismatch restores the start across a source page", """
            lda error_at
            +assert_a $ff
            lda error_at+1
            +assert_a 0
        """)
        run(42)

    unit_workflow(tmp, "Pascal comment scanning", fixtures, scenario)


def early_exit_workflow(tmp):
    owner = (ROOT / "examples/exits.pas").read_text()
    caller = (ROOT / "examples/exituse.pas").read_text()

    def routine(statements, result="word"):
        return (f"unit Returner; interface function Value: {result}; implementation "
                f"var n: word; function Value: {result}; begin {statements} end; end.")

    missing = routine("if n = 0 then Exit(17)")
    wide = routine("if n = 1 then begin " + "n := n + 1; " * 28
                   + "Exit($4321) end else Exit($1234)")
    late = routine("if n = 0 then Exit(55) else Exit(66)").replace(
        "var n: word; function", "var n: word; procedure Spare; "
        "begin while n = 1 do begin " + "; ".join(["break"] * 142)
        + " end end; function")
    late_missing = late.replace(" else Exit(66)", "")
    fixtures = {
        "owner": owner,
        "caller": caller,
        "replacement": owner.replace("$1234", "$1300"),
        "bad_replacement": owner.replace("else Exit(id = 3)", ""),
        "nested": routine("if n = 0 then begin Exit($1234); n := 1 end else Exit(21)"),
        "loop": routine("repeat if n = 0 then Exit(37); Exit(1) until n = 2"),
        "case": routine("case n of 0: Exit(43); 1: Exit(22) else Exit(39) end"),
        "case_fallthrough": routine("case n of 0: Exit(43); 1: Exit(22) end"),
        "loop_fallthrough": routine("while n = 0 do Exit(37)"),
        "missing": missing,
        "wrong_boolean": routine("Exit(true)", result="word"),
        "overflow": routine("Exit(256)", result="byte"),
        "missing_value": routine("Exit"),
        "empty_body": routine(""),
        "procedure_value": owner.replace("if id = 0 then Exit;", "if id = 0 then Exit(7);"),
        "shadow": (routine("Exit(); Value := n").replace(
            "var n: word; function", "var n: word; procedure Exit; begin n := 51 end; function"
        )),
        "wide_false": wide,
        "wide_true": wide.replace("var n: word;", "var n: word = 1;"),
        "late": late,
        "late_missing": late_missing,
        "loop_jump": routine("while n < 4 do begin n := n + 1; "
                              "if n = 3 then Exit(n + 20); if n = 2 then break end; Exit(n)"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for label, result in (("nested", 0x1234), ("loop", 37), ("case", 43),
                              ("shadow", 51), ("loop_jump", 2)):
            build(label)
            run(result, word=True)
        build("missing", 2)
        check("reachable fallthrough points at the function END", f"""
            lda error_at
            +assert_a {missing.rindex("end; end.")}
            lda error_at+1
            +assert_a 0
        """)
        for label in ("empty_body", "case_fallthrough", "loop_fallthrough",
                      "wrong_boolean", "missing_value", "procedure_value"):
            build(label, 2)
        build("overflow", 3)
        run(23, word=True)
        build("late")
        run(55, word=True)
        build("late_missing", 2)
        check("check reachable fallthrough in a body above statement 128", f"""
            lda error_at
            +assert_a <{late_missing.rindex("end; end.")}
            lda error_at+1
            +assert_a >{late_missing.rindex("end; end.")}
        """)
        run(55, word=True)
        for label, result in (("wide_false", 0x1234), ("wide_true", 0x4321)):
            build(label)
            check("the early exit crosses a relaxed branch in a two-page DLL", """
                lda magic+2
                and #1
                +assert_a 0
                jsr park_library
            """)
            run(result, word=True)
        build("owner")
        build("caller")
        run(0x2237, word=True)
        build("bad_replacement", 2)
        check("park the live caller and provider after rejection", "jsr park_library")
        run(0x223a, word=True)
        build("replacement")
        select(2)
        run(0x2303, word=True)

    unit_workflow(tmp, "early routine exits, return paths, and live replacement", fixtures, scenario)


def routine_locals_workflow(tmp):
    source = (ROOT / "examples/locals.pas").read_text()
    prefix = "unit Scope; interface function Value: word; implementation "

    def definition(locals_and_body):
        return "function Value: word; " + locals_and_body + " end."

    fixtures = {
        "demo": source,
        "replace": source.replace("$0100", "$0200"),
        "caller": (ROOT / "examples/localuse.pas").read_text(),
        "eight": prefix + definition("var a,b,c,d,e,f,g,h: word; "
                                     "begin a := 100; h := 300; Exit(a + h) end;"),
        "nine": prefix + definition("var a,b,c,d,e,f,g,h,i: word; begin Exit(1) end;"),
        "byte": ("unit ByteLoc; interface function Value: byte; implementation "
                 "function Value: byte; var a: byte = 250; b: byte = 9; "
                 "begin a := a + b; Exit(a) end; end."),
        "boolean": prefix + definition("var ready: boolean; begin ready := (3 = 3) and not ready; "
                                        "if ready then Exit($1234); Exit(0) end;"),
        "local_loop": prefix + definition("var i: byte; j, total: word; begin "
                                           "for i := 3 downto 1 do begin if i = 2 then continue; "
                                           "for j := 1 to 2 do total := total + j end; "
                                           "Exit(total) end;"),
        "write_control": prefix + definition("var i: byte; "
                                              "begin for i := 1 to 2 do i := 2; Exit(0) end;"),
        "bad_init": prefix + definition("var a: byte = 256; begin Exit(0) end;"),
        "bad_boolean": prefix + definition("var a: boolean = 2; begin Exit(0) end;"),
        "duplicate": prefix + definition("var a: word; a: byte; begin Exit(0) end;"),
        "result_collision": prefix + definition("var Value: word; begin Exit(0) end;"),
        "param_collision": (prefix + "function Inner(n: word): word; var n: word; "
                            "begin Exit(0) end; " + definition("begin Exit(Inner(1)) end;")),
        "out_of_scope": (prefix + "function Inner: word; var n: word; begin Exit(n) end; "
                         + definition("begin Exit(n) end;")),
        "local_address": (prefix + "var a: word; p: ^word; "
                          + definition("var a: word; begin p := @a; Exit(0) end;")),
        "array_shadow": (prefix + "var a: array[1] of word; "
                         + definition("var a: word; begin Exit(a[0]) end;")),
        "dead": (prefix + "function Unused: word; var n: word; begin Exit(n) end; "
                 + definition("begin Exit(1) end;")),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("eight")
        check("locally allocated frames select the new relocation ABI", """
            lda magic+2
            +assert_a object_routine_locals
            lda #object_pointer_argument
            sta magic+2
            jsr validate_object
            bcs +
            jmp done
        +
        """)
        run(400, word=True)
        check("a low stack reports an error and unwinds without allocating", """
            tsx
            stx $0813
            ldx #$4f
            txs
            jsr run_current
            php
            pla
            sta $0814
            tsx
            stx $0815
            ldx $0813
            txs
            lda $0814
            and #1
            +assert_a 1
            lda $0815
            +assert_a $4f
            lda last_error
            +assert_a err_stack
        """)
        run(400, word=True)
        for label, expected in (("boolean", 0x1234), ("local_loop", 6), ("dead", 1)):
            build(label)
            run(expected, word=True)
        check("an unreachable local frame keeps the old object version", """
            lda magic+2
            cmp #object_routine_locals
            bcc +
            jmp done
        +
        """)
        build("byte")
        run(3)
        run(3)
        for label in ("bad_boolean", "write_control", "duplicate", "result_collision", "param_collision",
                      "out_of_scope", "local_address", "array_shadow"):
            build(label, 2)
        for label in ("nine", "bad_init"):
            build(label, 3)
        run(3)
        build("demo")
        run(0x320b, word=True)
        build("caller")
        run(0x3416, word=True)
        check("park the caller and local-frame provider", "jsr park_library")
        run(0x3416, word=True)
        build("replace")
        select(3)
        run(0x3816, word=True)

    unit_workflow(tmp, "routine-local frames, scalar scope, and live replacement", fixtures, scenario)


def frame_pointer_workflow(tmp):
    def program(locals_and_body, *, variables="var n: word;", result="word", name="Scope"):
        return (f"unit {name}; interface function Value: {result}; implementation {variables} "
                f"function Value: {result}; {locals_and_body} end.")

    owner = (ROOT / "examples/ptrsink.pas").read_text()
    fixtures = {
        "owner": owner,
        "replacement": owner.replace("p^ := a + b", "p^ := a + b + 1"),
        "caller": (ROOT / "examples/frameptr.pas").read_text(),
        "nested": (ROOT / "examples/nestptr.pas").read_text(),
        "literals": program("begin Exit(Add($1212, Add($FFFF, $1212, $1212), $1212)) end;",
                            variables="function Add(a, b, c: word): word; begin Exit(a + b + c) end;",
                            name="LitStack"),
        "fresh": program("var p: ^word; begin if p = nil then n := n + 1; p := @n; Exit(p^) end;"),
        "byte": program("var p: ^byte; begin p := @n; p^ := 254; if p^ = 254 then p^ := p^ + 2; "
                        "Exit(p^) end;", variables="var n: byte;", result="byte", name="BytePtr"),
        "copy": program("var p: ^word; begin root := @n; p := root; root := p; "
                        "if p = root then Exit(p^); Exit(0) end;", variables="var n: word = 300; root: ^word;"),
        "nil_read": program("var p: ^word; begin Exit(p^) end;"),
        "nil_write": program("var p: ^word = nil; begin p^ := 1; Exit(0) end;"),
        "local_address": program("var p: ^word; n: word; begin p := @n; Exit(0) end;"),
        "invalid_type": program("var p: ^boolean; begin Exit(0) end;"),
        "mismatch": program("var p: ^word; q: ^byte; begin p := q; Exit(0) end;"),
        "shadow": program("var p: word; begin p^ := 1; Exit(0) end;", variables="var p: ^word;"),
        "numeric": program("var p: ^word; begin p := 42; Exit(0) end;"),
        "counter": program("var p: ^word; begin for p := 1 to 2 do n := 1; Exit(0) end;"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("fresh")
        run(1, word=True)
        run(2, word=True)
        build("byte")
        run(0)
        build("copy")
        run(300, word=True)
        for label in ("local_address", "invalid_type", "mismatch", "shadow", "numeric", "counter"):
            build(label, 2)
        run(300, word=True)
        for label in ("nil_read", "nil_write"):
            build(label)
            check("checked nil access through a local pointer", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_pointer_range
            """)
        build("owner")
        build("caller")
        run(0x1234, word=True)
        check("park both DLLs before invoking the borrowed frame pointer", "jsr park_library")
        run(0x1234, word=True)
        build("replacement")
        select(3)
        run(0x1235, word=True)
        build("nested")
        run(0x0406, word=True)
        check("park the nested pointer unit with its mutated value", "jsr park_library")
        run(0x0203, word=True)
        build("literals")
        run(0x4847, word=True)

    unit_workflow(tmp, "routine-local pointers, frame lifetime, and borrowed calls", fixtures, scenario)


def subtraction_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    fixtures = {
        "literal": unit("Tiny", "-1 + 5 - 6 - 2"),
        "wide_literal": word_unit("Wrap", "-65535 - 2 + 256"),
        "near": ("unit Near; interface function Value: word; implementation var n: word; "
                 "function Value: word; begin n := 257; n := n - 1; "
                 "if n - 1 = -65281 then n := n - 2; Value := +1000 - n - 2 + 1 end; end."),
        "byte_near": ("unit ByteNear; interface function Value: byte; implementation var n: byte; "
                      "function Value: byte; begin n := 4; Value := -n + 1 end; end."),
        "condition": ("unit Near; interface function Value: word; implementation var b: byte; var n: word; "
                      "function Value: word; begin b := 1; "
                      "if -b = 255 then b := +b + 1; if +b = 2 then b := b - 2; "
                      "if b = 0 then n := 5; Value := n end; end."),
        "far": ("unit Remote; interface function Value: word; implementation var n: reu word; "
                "function Value: word; begin n := 257; Value := 512 - n end; end."),
        "dependency": ("unit Delta; interface function Step(a: word; b: word): word; "
                       "implementation function Step(a: word; b: word): word; "
                       "begin Step := a - b end; end."),
        "client": word_unit("Client", "State.Next() - Delta.Step(800 - State.Next(), State.Next() + 256) + State.Next()"),
        "caller": word_unit("Caller", "-Delta.Step(257, 2)"),
        "shared": ("unit Shared; interface var n: word; implementation end."),
        "shared_client": ("unit Client; interface function Value: word; implementation "
                          "var n: word; external Shared.n; function Value: word; "
                          "begin n := n + 257; Value := 512 - n end; end."),
        "unreachable": ("unit Tiny; interface function Value: byte; implementation "
                        "function Dead: byte; begin Dead := 0 - Absent.Value() end; "
                        "function Value: byte; begin Value := 5 - 2 end; end."),
        "bad": unit("Tiny", "2 -"),
        "range": unit("Tiny", "-256"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("literal")
        run(252)
        build("bad", 2)
        build("range", 3)
        run(252)
        build("wide_literal")
        run(255, word=True)
        build("near")
        check("a near subtraction advertises v21 with an empty import dictionary", """
            lda magic+2
            +assert_a object_subtraction
            lda m_imports
            +assert_a 0
            lda unit_name_count
            +assert_a 0
        """)
        run(745, word=True)
        build("byte_near")
        run(253)
        build("far")
        run(255, word=True)
        build("dependency")
        build("client")
        run(65002, word=True)
        check("each nested operand ran exactly once", "lda near_counter\n+assert_a 4")
        build("caller")
        run(65281, word=True)
        check("park the caller and the providers", "jsr park_library")
        run(65281, word=True)
        select(2)
        run(745, word=True)
        select(4)
        run(255, word=True)
        build("condition")
        run(5, word=True)
        check("start a fresh session for shared-state arithmetic", """
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        build("shared")
        build("shared_client")
        run(255, word=True)
        run(65534, word=True)
        build("unreachable")
        check("dead subtraction does not affect the object format or imports", """
            lda magic+2
            +assert_a object_version
            lda m_imports
            +assert_a 0
        """)
        run(3)

    unit_workflow(tmp, "native subtraction and left-to-right evaluation", fixtures, scenario)


def grouped_expression_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    grouped = "(" * 7 + "Delta.Step(257, 2)" + ")" * 7
    fixtures = {
        "byte": unit("Small", "250 - (10 - (7 + 3))"),
        "conditions": ("unit Small; interface function Value: byte; implementation var b: byte; "
                       "function Value: byte; begin b := 1; "
                       "if ((-b)) = (255) then b := 5; Value := b end; end."),
        "dependency": ("unit Delta; interface function Step(a: word; b: word): word; "
                       "implementation function Step(a: word; b: word): word; "
                       "begin Step := a - b end; end."),
        "client": word_unit("Client", "1000 - (Delta.Step((512 - State.Next()), (256 + State.Next())) "
                                     "- State.Next()) + State.Next()"),
        "parameter": ("unit Param; interface function Value: word; implementation "
                      "function Apply(a: word; b: word): word; begin Apply := (a - (b - a)) end; "
                      "function Relay(a: word; b: word): word; begin Relay := -Apply((a), (b - 1)) end; "
                      "function Value: word; begin Value := Relay(257, 256) end; end."),
        "far": ("unit FarGroup; interface function Value: word; implementation var n: reu word; "
                "function Value: word; begin n := 257; Value := -(n - (1 + 1)) end; end."),
        "depth": word_unit("Depth", grouped),
        "too_deep": word_unit("Depth", "(" + grouped + ")"),
        "unclosed": word_unit("Depth", "(1 + 2"),
        "empty": word_unit("Depth", "()"),
        "unreachable": ("unit Small; interface function Value: byte; implementation "
                        "function Dead: byte; begin Dead := (1 - Absent.Value()) end; "
                        "function Value: byte; begin Value := (5) end; end."),
        "cycle": ("unit Small; interface function Value: byte; implementation "
                  "function Dead: byte; begin Dead := ((Dead())) end; "
                  "function Value: byte; begin Value := (5) end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("byte")
        run(250)
        build("conditions")
        run(5)
        build("dependency")
        build("client")
        run(754, word=True)
        check("grouped operands run exactly once", "lda near_counter\n+assert_a 4")
        build("parameter")
        run(65277, word=True)
        build("far")
        run(65281, word=True)
        build("depth")
        run(255, word=True)
        build("too_deep", 3)
        build("unclosed", 2)
        build("empty", 2)
        check("park after failed grouped builds", "jsr park_library")
        run(255, word=True)
        build("unreachable")
        check("unreachable group adds no imports", "lda m_imports\n+assert_a 0")
        run(5)
        build("cycle", 7)
        run(5)

    unit_workflow(tmp, "grouped arithmetic and DLL calls", fixtures, scenario)


def multiplication_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    fixtures = {
        "byte": unit("Small", "250 - 3 * 4 + 17 * 2 * 2"),
        "constant": unit("Small", "3 * 4 + 17 * 2 * 2"),
        "dense": word_unit("Mixed", " + ".join(["2 * 3"] * 21)),
        "mixed": word_unit("Mixed", "1 + 257 * 257 - 2 + (2 + 3) * 4"),
        "overflow": word_unit("Mixed", "65535 * 65535 * 32768 - 1"),
        "signed": word_unit("Mixed", "-2 * 3 - 2 * (3 + 4)"),
        "ordered": word_unit("Mixed", "State.Next() * (State.Next() + State.Next()) * State.Next()"),
        "zero": word_unit("Mixed", "0 * State.Next() + State.Next()"),
        "parameter": ("unit Param; interface function Value: word; implementation "
                      "function Mul(a: word; b: word): word; begin Mul := a * (b * (a + 1)) end; "
                      "function Value: word; begin Value := Mul(20, 1 + 3 * 2) end; end."),
        "cond": ("unit Small; interface function Value: byte; implementation var b: byte; "
                 "function Value: byte; begin b := 2; "
                 "if b * 3 = 2 * (1 + 2) then b := b * 4; Value := b end; end."),
        "dead": ("unit Small; interface function Value: byte; implementation "
                 "function Dead: byte; begin Dead := 3 * Absent.Value() end; "
                 "function Value: byte; begin Value := 3 end; end."),
        "bad": word_unit("Mixed", "1 *"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("byte")
        run(50)
        build("constant")
        run(80)
        check("literal multiplication emits no relocated calls", """
            lda magic+2
            +assert_a object_version
            lda m_imports
            +assert_a 0
            lda m_relocs
            +assert_a 0
        """)
        build("mixed")
        run(532, word=True)
        build("dense")
        check("42 literal terms fold into a seven-byte object body", """
            lda m_size
            +assert_a 7
            lda m_relocs
            +assert_a 0
        """)
        run(126, word=True)
        build("overflow")
        run(32767, word=True)
        build("signed")
        run(65516, word=True)
        build("ordered")
        run(20, word=True)
        build("zero")
        run(6, word=True)
        build("bad", 2)
        build("parameter")
        check("park the two stack operands and reload the DLL on run", "jsr park_library")
        run(2940, word=True)
        build("cond")
        run(8)
        check("older objects reject a multiplication relocation", """
            lda #object_subtraction
            sta magic+2
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(8)
        build("dead")
        check("unused multiplication emits neither imports nor a version bump", """
            lda magic+2
            +assert_a object_version
            lda m_imports
            +assert_a 0
        """)
        run(3)

    unit_workflow(tmp, "multiplicative precedence and native products", fixtures, scenario)


def division_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    crossed = word_unit("Mixed", "42 DiV(* gap *) 3 + 17 MoD 5")
    crossed = " " * (255 - crossed.index("DiV")) + crossed
    crossed_prefix = word_unit("Mixed", "1 MoD2")
    crossed_prefix = " " * (255 - crossed_prefix.index("MoD2")) + crossed_prefix
    fixtures = {
        "byte": unit("Quotient", "255 DIV 16 MOD 7 * 10 + 2"),
        "mixed": word_unit("Mixed", "7 + 65535 div 32768 * 11 + 65535 mod 32768"),
        "signed": word_unit("Mixed", "-8 div 2 + 20 - 9 mod 5"),
        "wrap": unit("Quotient", "200 * 2 div 2"),
        "dynamic": ("unit Quotient; interface function Value: byte; implementation var n: byte; "
                    "function Value: byte; begin n := 255; Value := n div 16 mod 7 * 10 end; end."),
        "partial": word_unit("Mixed", "3 * 4 div State.Next() * 2 + State.Next()"),
        "literal_zero": word_unit("Mixed", "6 * 2 div 0 mod 3"),
        "ordered": word_unit("Mixed", "(100 + State.Next()) div (State.Next() + 1) mod State.Next() + State.Next()"),
        "folded": word_unit("Mixed", "(0 div 65535) + (65535 mod 65535) + (2 div 7) + (65535 div 1)"),
        "zero": word_unit("Mixed", "State.Next() div 0 + State.Next()"),
        "modzero": word_unit("Mixed", "State.Next() mod 0"),
        "prefix": word_unit("Mixed", "1 divvy 2"),
        "crossed": crossed,
        "crossed_prefix": crossed_prefix,
        "bad": word_unit("Mixed", "1 mod"),
        "dead": ("unit Quotient; interface function Value: byte; implementation "
                 "function Dead: byte; begin Dead := Absent.Value() div 0 end; "
                 "function Value: byte; begin Value := 3 end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("byte")
        run(12)
        check("constant chain uses the original object version", """
            lda magic+2
            +assert_a object_version
            lda m_relocs
            +assert_a 0
        """)
        build("dynamic")
        run(10)
        check("each multiplicative operator has a versioned relocation", """
            lda magic+2
            +assert_a object_division
            lda m_imports
            +assert_a 0
            lda imports+6
            +assert_a rel_divide
            lda imports+8
            +assert_a rel_modulo
            lda imports+10
            +assert_a rel_multiply
        """)
        build("mixed")
        run(32785, word=True)
        build("signed")
        run(12, word=True)
        build("wrap")
        run(72)
        build("ordered")
        run(4, word=True)
        check("operand evaluation is strictly left to right", "lda near_counter\n+assert_a 4")
        check("park before reloading division relocations", "jsr park_library")
        run(9, word=True)
        check("old multiplication versions reject division", """
            lda #object_multiply
            sta magic+2
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        build("folded")
        run(65535, word=True)
        build("partial")
        run(12, word=True)
        build("literal_zero")
        check("literal zero divisor remains a runtime operation", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_divide_zero
        """)
        for label, counter in (("zero", 12), ("modzero", 13)):
            build(label)
            check(f"{label} reports an error and leaves the stack balanced", f"""
                tsx
                stx $0818
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_divide_zero
                lda near_counter
                +assert_a {counter}
                tsx
                txa
                cmp $0818
                beq +
                jmp done
            +
            """)
        build("prefix", 2)
        build("crossed_prefix", 2)
        check("a failed product keyword rewinds to the original page", """
            lda source_diagnostic
            +assert_a 1
            lda error_at
            +assert_a $ff
            lda error_at+1
            +assert_a 0
        """)
        build("crossed")
        run(16, word=True)
        build("bad", 2)
        build("dead")
        check("dead division produces no imports and retains the legacy version", """
            lda magic+2
            +assert_a object_version
            lda m_imports
            +assert_a 0
        """)
        run(3)

    unit_workflow(tmp, "unsigned division and remainder", fixtures, scenario)


def forward_workflow(tmp):
    source = (
        "unit Helper; interface function Value: word; implementation "
        "function Calc(a, b: integer): word; forward; "
        "procedure Bump; forward; "
        "function Value: word; begin Bump; Value := Calc(256, 3) end; "
        "function Calc(x: word; y: word): integer; begin Calc := x + y end; "
        "procedure Bump; begin end; end."
    )
    edges = (
        "unit Edges; interface function Value: word; implementation "
        "var Keep: word = 40; var Dead: word = 200; "
        + " ".join(f"function P{i}: word; begin P{i} := {value} end;"
                   for i, value in enumerate(["Dead", 1, 2, 3, 4, 5, "Keep"]))
        + " function Value: word; begin Value := P6() + P6() end; end."
    )
    fixtures = {
        "forward": source,
        "replacement": source.replace("x + y", "x + y + 1"),
        "caller": unit("Caller", "Helper.Value()").replace(": byte", ": word"),
        "duplicate": source.replace("procedure Bump; forward;", "procedure Bump; forward; procedure BUMP; forward;"),
        "missing": " " * 240 + source.replace("procedure Bump; begin end; ", ""),
        "missing_export": source.replace(
            "function Value: word; begin Bump; Value := Calc(256, 3) end; ", ""
        ).replace("procedure Bump; begin end; ", ""),
        "wrong_arity": source.replace("Calc(x: word; y: word)", "Calc(x: word)"),
        "wrong_type": source.replace("procedure Bump; begin end;", "function Bump: word; begin Bump := 0 end;"),
        "cycle": source.replace("x + y", "Value()"),
        "unused": source.replace("Bump; Value", "Value"),
        "edges": edges,
        "dead_cycle": edges.replace("P0 := Dead", "P0 := P0()"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("forward")
        run(259, word=True)
        build("caller")
        run(259, word=True)
        build("replacement")
        for name, error in (("duplicate", 2), ("wrong_arity", 2),
                            ("wrong_type", 2), ("cycle", 7)):
            build(name, error)
        for name, token in (("missing", "forward;",), ("missing_export", "function Value")):
            build(name, 2)
            offset = (fixtures[name].rindex(token) if name == "missing"
                      else fixtures[name].index(token))
            check(f"{name} points to its source declaration", f"""
                lda source_diagnostic
                +assert_a 1
                lda source_error_offset
                +assert_a <{offset}
                lda source_error_offset+1
                +assert_a >{offset}
            """)
        check("restore the caller and the replacement from REU", "jsr park_library")
        select(1)
        run(260, word=True)
        build("unused")
        check("unused forward procedure does not select procedure object format", """
            lda magic+2
            +assert_a object_version
            lda m_exports
            +assert_a 1
        """)
        run(259, word=True)
        build("edges")
        check("the last routine is reachable and the first private initializer is pruned", """
            lda body_calls
            +assert_a $80
            lda body_variables+1
            +assert_a 2
            lda body_variables+7
            +assert_a 1
            lda body_marks+1
            +assert_a 0
            ldx current_slot
            ldy variable_offsets,x
            lda near_vars+2,y
            ora near_vars+3,y
            +assert_a 0
        """)
        run(80, word=True)
        build("dead_cycle", 7)
        check("a rejected dead cycle preserves the published routine", "jsr park_library")
        run(80, word=True)

    unit_workflow(tmp, "private forward declarations", fixtures, scenario)


def integer_type_workflow(tmp):
    owner = (
        "unit Owner; interface function Value: word; function Add(n: word): word; "
        "var Count: word; implementation var Seed: reu word = $8000; "
        "function Value: word; begin Value := Add(3) end; "
        "function Add(n: word): word; begin Count := Count + 1; Add := Seed + n + Count end; end."
    )
    caller = (
        "unit Caller; interface function Value: integer; implementation "
        "var Seen: integer; external Owner.Count; "
        "function Add(n: InTeGeR): integer; external Owner.Add; "
        "function Value: word; begin Value := Add(7) + Seen end; end."
    )
    fixtures = {
        "owner": owner,
        "alias": owner.replace(": word", ": integer"),
        "caller": caller,
        "bad_type": owner.replace("n: word", "n: integer2", 1),
        "bad_return": owner.replace("Value: word", "Value: integer_", 1),
        "bad_var": owner.replace("Count: word", "Count: integers", 1),
        "overflow": owner.replace("reu word = $8000", "reu integer = 65536"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("owner")
        check("save the word-spelled object's canonical fingerprint", """
            lda module_sum
            sta $0818
            lda module_sum_hi
            sta $0819
        """)
        build("caller")
        run(32777, word=True)
        build("alias")
        check("integer spelling emits the same canonical fingerprint", """
            lda module_sum
            cmp $0818
            beq +
            jmp done
        +   lda module_sum_hi
            cmp $0819
            beq +
            jmp done
        +
        """)
        run(32772, word=True)
        for name, error in (("bad_type", 2), ("bad_return", 2), ("bad_var", 2), ("overflow", 3)):
            build(name, error)
        check("restore both units through the REU cache", "jsr park_library")
        select(1)
        run(32779, word=True)

    unit_workflow(tmp, "integer type spelling and word ABI", fixtures, scenario)


def argument_expression_workflow(tmp):
    def word_unit(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    target = ("unit Target; interface function First(a: word; b: word): word; "
              "implementation function First(a: word; b: word): word; "
              "begin First := {expression} end; end.")
    alias = "function Take(a: word; b: word): word; external Target.First; "
    caller = ("unit Use; interface function Value: word; implementation " + alias +
              "function Wrap(a: word; b: word): word; "
              "begin Wrap := 256 + Take(a + 1, a + Take(b, a)) + a end; "
              "function Value: word; begin Value := Wrap(100 + 5, 4096) end; end.")
    dense_sum = " + ".join(["a", "b"] * 6)
    # Twelve parameter additions would have needed 48 scratch relocations.
    dense = ("unit Dense; interface function Value: word; "
             "function Twice(a: word): word; implementation "
             "function Twice(a: word): word; begin Twice := a + a end; "
             f"function Total(a: word; b: word): word; begin Total := {dense_sum} end; "
             "function Value: word; begin Value := Twice(32769) + Total(65535, 2) end; end.")
    chain = "Target.First(" * 9 + "1" + ", 1)" * 9
    grouped = target.replace("a: word; b: word", "a, b: integer")
    fixtures = {
        "first": target.format(expression="a"),
        "dense": dense,
        "second": target.format(expression="b"),
        "grouped": grouped.format(expression="b"),
        "group_duplicate": grouped.replace("a, b:", "a, A:", 1).format(expression="b"),
        "group_overflow": grouped.replace("a, b:", "a, b, c, d:", 1).format(expression="b"),
        "group_trailing": grouped.replace("a, b:", "a, b,:", 1).format(expression="b"),
        "group_byte": grouped.replace(": integer", ": byte", 1).format(expression="b"),
        "mixed_groups": (
            "unit Trio; interface function Value: word; implementation "
            "function Pick(a: word; b, c: integer): word; begin Pick := a + b + c end; "
            "function Value: word; begin Value := Pick(1, 256, 512) end; end."
        ),
        "caller": caller,
        "order": word_unit("Order", "Target.First(State.Next() + 255, State.Next()) + State.Read()"),
        "mixed": unit("Mixed", "Target.Low(511 + 1) + 3"),
        "byte_lib": ("unit Target; interface function Low(a: word): byte; "
                     "implementation function Low(a: word): byte; begin Low := 17 end; end."),
        "bad_type": (word_unit("Use", "Target.First(1, Small())").replace(
            "implementation ", "implementation function Small: byte; begin Small := 1 end; ")),
        "bad_arity": (word_unit("Use", "Take(1 + 2)").replace(
            "implementation ", "implementation " + alias)),
        "bad_nested_arity": " " * 256 + word_unit("Use", "Take(Target.First(1, 2))").replace(
            "implementation ", "implementation " + alias),
        "depth": word_unit("Use", chain),
        "at_depth": word_unit("Depth", "Target.First(" * 8 + "1" + ", 2)" * 8),
        "cycle": word_unit("Use", "Loop()").replace(
            "implementation ", "implementation function Loop: word; "
            "begin Loop := Target.First(1, Loop()) end; "),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("first")
        build("caller")
        run(467, word=True)
        build("order")
        run(258, word=True)
        build("bad_type", 2)
        build("bad_arity", 2)
        build("bad_nested_arity", 2)
        call_offset = fixtures["bad_nested_arity"].index("Take(Target")
        check("wrong arity points to the outer call across a source page", f"""
            lda source_diagnostic
            +assert_a 1
            lda error_at
            +assert_a <{call_offset}
            lda error_at+1
            +assert_a >{call_offset}
        """)
        build("depth", 3)
        build("cycle", 7)
        select(1)
        run(467, word=True)
        build("at_depth")
        run(1, word=True)
        build("second")
        check("park DLLs after replacing the dependency", "jsr park_library")
        select(1)
        run(571, word=True)
        select(3)
        run(2, word=True)
        build("grouped")
        for name, error in (("group_duplicate", 2), ("group_overflow", 3),
                            ("group_trailing", 2), ("group_byte", 2)):
            build(name, error)
        check("restore grouped replacement and its existing caller", "jsr park_library")
        select(1)
        run(571, word=True)
        build("mixed_groups")
        run(769, word=True)
        check("reset REU", "jsr runtime_init\nbcc +\njmp done\n+")
        build("byte_lib")
        build("mixed")
        run(20)
        build("dense")
        check("parameter additions fit in two pages with six relocations", """
            lda magic+2
            +assert_a 8
            lda m_relocs
            +assert_a 6
        """)
        run(8, word=True)
        check("parameter spans the hardware stack wrap", """
            php
            sei
            tsx
            stx $0818
            ; Start at $00 so the argument bytes occupy $0100 and $01ff.
            ldx #0
            txs
            lda #$81
            pha
            lda #$ff
            pha
            jsr gates+(2*max_exports+1)*3
            tay
            stx $0819
            tsx
            stx $081a
            ldx $0818
            txs
            plp
            tya
            +assert_a $02
            lda $0819
            +assert_a $ff
            lda $081a
            +assert_a $fe
        """)
        check("park the parameter-heavy DLL", "jsr park_library")
        run(8, word=True)

    unit_workflow(tmp, "computed and nested call arguments", fixtures, scenario)


def procedure_workflow(tmp):
    example_library = (ROOT / "examples/actions.pas").read_text()
    library = ("unit Actions; interface procedure Add(n: word); function Read: word; "
               "procedure Noop; implementation var n: reu word; "
               "procedure Add(amount: word); begin n := n + amount end; "
               "function Read: word; begin Read := n end; procedure Noop; begin end; end.")
    caller = ("unit Caller; interface procedure Run; implementation "
              "procedure Alias(amount: word); external Actions.Add; "
              "procedure Local(n: word); begin Alias(n + 1) end; "
              "procedure Run; begin if 1 = 1 then Local(255); "
              "Actions.Noop; Actions.Add(1 + 1) end; end.")
    fixtures = {
        "lib": library,
        "caller": caller,
        "reader": unit("Reader", "Actions.Read()").replace(": byte", ": word"),
        "replacement": library.replace("n := n + amount", "n := n + amount + 1"),
        "from_function": ("unit Control; interface function Value: word; implementation "
                          "function Value: word; begin Actions.Add(1); "
                          "Value := Actions.Read() end; end."),
        "wrong_type": library.replace("procedure Noop", "function Noop: word").replace(
            "begin end; end.", "begin Noop := 1 end; end."),
        "missing_args": caller.replace("Local(255)", "Local"),
        "proc_in_sum": caller.replace("Local(255)", "Local(Actions.Noop())"),
        "func_as_call": caller.replace("Actions.Noop;", "Actions.Read();"),
        "assign_result": caller.replace("if 1 = 1 then Local(255)", "Run := 1"),
        "cycle": ("unit Loop; interface procedure Run; implementation "
                  "procedure Run; begin Run end; end."),
        "empty": ("unit Empty; interface procedure Run; implementation "
                  "procedure Run; begin end; end."),
        "prune": ("unit Prune; interface procedure Run; implementation "
                  "procedure Dead; begin Missing.DoIt end; "
                  "procedure Run; begin end; end."),
        "example_library": example_library,
        "example_runner": (ROOT / "examples/actionrun.pas").read_text(),
        "uses_procedure": (ROOT / "examples/actionrun.pas").read_text().replace(
            "procedure Add(amount: word); external Actions.Add;\n", ""
        ),
        "parameterized": ("unit Param; interface procedure Run(n: word); implementation "
                          "procedure Run(n: word); begin end; end."),
    }

    def scenario(check, build, run, select):
        def run_procedure(status=0):
            check(f"run procedure => {status}", f"""
                jsr run_current
                {"bcs" if status else "bcc"} +
                jmp done
            +   lda last_error
                +assert_a {status}
                {"lda run_type" if not status else ""}
                {"+assert_a type_procedure" if not status else ""}
            """)

        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("lib")
        run_procedure(8)
        build("caller")
        run_procedure()
        build("reader")
        run(258, word=True)
        build("from_function")
        run(259, word=True)
        build("wrong_type", 4)
        build("missing_args", 2)
        build("assign_result", 2)
        build("proc_in_sum", 4)
        build("func_as_call", 4)
        build("cycle", 7)
        run(260, word=True)
        check("release before replacing the procedure library", "jsr park_library")
        build("replacement")
        select(1)
        run_procedure()
        select(2)
        run(260, word=True)
        build("empty")
        check("empty procedure fits in three bytes", "lda m_size\n+assert_a 3")
        run_procedure()
        build("prune")
        check("unused procedure contributes no imports", "lda m_imports\n+assert_a 0")
        run_procedure()
        build("parameterized")
        run_procedure(8)
        check("new library session for the examples", "jsr runtime_init\nbcc +\njmp done\n+")
        build("example_library")
        build("example_runner")
        run(256, word=True)
        run(512, word=True)
        build("uses_procedure")
        run(768, word=True)

    unit_workflow(tmp, "Pascal procedure DLL exports and calls", fixtures, scenario)


def uses_workflow(tmp):
    scope = "uses Left, Left, Noise;"
    client = unit("Consumer", "Score()")
    qualified = client.replace("Score()", "Left.Score()")
    with_clause = client.replace("implementation", "implementation " + scope)
    ambiguous = client.replace("implementation", "implementation uses Left, Right;")
    ambiguous = " " * (255 - ambiguous.index("Score()")) + ambiguous
    missing = client.replace("implementation", "implementation uses Missing;")
    missing = " " * (255 - missing.index("Missing")) + missing
    fixtures = {
        "left": unit("Left", "7", "Score"),
        "new_left": unit("Left", "11", "Score"),
        "right": unit("Right", "40", "Score"),
        "noise": unit("Noise", "9", "Sound"),
        "qualified": qualified,
        "with_clause": with_clause.replace(
            "function Value: byte;\nbegin",
            "function Ghost: byte; begin Ghost := Sound() end;\nfunction Value: byte;\nbegin",
        ),
        "ambiguous": ambiguous,
        "unknown_unit": missing,
        "no_clause": client,
        "arguments": with_clause.replace("Score()", "Score(1)"),
        "local": ambiguous.replace("function Value: byte;\nbegin",
                                   "function Score: byte; begin Score := 19 end;\nfunction Value: byte;\nbegin"),
        "alias": ambiguous.replace("function Value: byte;\nbegin",
                                    "function Score: byte; external Left.Score;\nfunction Value: byte;\nbegin"),
        "condition": with_clause.replace("begin Value :=", "begin if Score() = 7 then begin end; Value :="),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name in ("left", "right", "noise", "qualified"):
            build(name)
        check("record the qualified DLL and park dependencies", """
            ldy #0
        -   lda meta,y
            sta $7c00,y
            lda object,y
            sta $7d00,y
            iny
            bne -
            jsr park_library
        """)
        build("with_clause")
        check("uses preserves canonical bytes and retains only the live import", """
            lda m_imports
            +assert_a 1
            lda module_deps+3
            +assert_a 1
            lda module_pages
            +assert_a 0
            lda module_pages+2
            +assert_a 0
            ldy #0
        -   lda meta,y
            cmp $7c00,y
            bne +
            lda object,y
            cmp $7d00,y
            bne +
            iny
            bne -
            beq ++
        +   jmp done
        ++
        """)
        run(7)
        for label, status in (("ambiguous", 20), ("unknown_unit", 21)):
            build(label, status)
            check(f"{label} points to the name across a source page", """
                lda error_at
                +assert_a $ff
                lda error_at+1
                +assert_a 0
            """)
        build("no_clause", 2)
        build("arguments", 2)
        run(7)
        build("local")
        run(19)
        build("alias")
        run(7)
        build("condition")
        run(7)
        build("new_left")
        check("park before resolving the new provider through the old caller", "jsr park_library")
        select(3)
        run(11)

    unit_workflow(tmp, "uses lists and live DLL routines", fixtures, scenario)


def uses_provider_workflow(tmp):
    def client(scope, expression, declarations=""):
        return (
            "unit Client; interface function Value: word; "
            f"implementation uses {scope}; {declarations} "
            f"function Value: word; begin Value := {expression} end; end."
        )

    fixtures = {
        "unused": client("State, Far, Heap, Buf", "7",
                         "function Ghost: word; begin Ghost := Alloc(32) end;"),
        "near": client("State, Heap, Buf", "Next()"),
        "far": client("Far, Far", "Next()"),
        "extra": ("unit Extra; interface function Read: word; function Added: word; "
                  "implementation function Read: word; begin Read := 2 end; "
                  "function Added: word; begin Added := 10 end; end."),
        "mixed": client("Far, Extra", "Next() + Added()"),
        "ambiguous_providers": client("State, Far", "Read()"),
        "ambiguous_mixed": client("Extra, Far", "Read()"),
        "buffer": client("Buf", "Read(1)", "var ignored: word;").replace(
            "begin Value :=", "begin ignored := Write(1, $1234); Value :="
        ),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("unused")
        run(7, word=True)
        check("listed providers and dead calls do not retain any slices", """
            lda m_imports
            +assert_a 0
            lda module_providers
            ora module_heap_providers
            ora active_providers
            ora active_heap_providers
            +assert_a 0
        """)
        build("near")
        check("only the reachable provider's signature went into the import", """
            lda m_imports
            +assert_a 1
            lda module_providers
            +assert_a %0010
            lda active_providers
            +assert_a 0
        """)
        run(1, word=True)
        build("far")
        run(1, word=True)
        build("extra")
        build("mixed")
        check("one provider and one registered dependency share a scope", """
            lda module_deps
            +assert_a 2
            lda module_providers
            +assert_a %1000
            jsr park_library
        """)
        run(12, word=True)
        for label in ("ambiguous_providers", "ambiguous_mixed"):
            build(label, 20)
            offset = fixtures[label].index("Read()")
            check(f"{label} locates the unresolved routine", f"""
                lda error_at
                +assert_a <{offset}
                lda error_at+1
                +assert_a >{offset}
            """)
        run(13, word=True)
        build("buffer")
        run(0x1234, word=True)
        check("buffer name lookup leaves other slices idle", """
            lda module_providers
            +assert_a provider_buffer
            lda active_providers
            +assert_a provider_buffer|%1010
            lda active_heap_providers
            +assert_a 0
        """)

    unit_workflow(tmp, "uses lists and runtime providers", fixtures, scenario)


def grouped_variables_workflow(tmp):
    owner = "unit Group; interface var A: word = 7; var B: word = 7; implementation end."
    section_owner = owner.replace("var B:", "B:")
    section_owner = " " * (255 - section_owner.index("B:")) + section_owner
    client = (
        "unit Client; interface function Value: word; implementation "
        "var x: word; external Group.A; var y: word; external Group.B; "
        "var p, q: reu integer = 256; var z, t: word; "
        "function Value: word; begin x := x + 1; p := p + 1; z := z + 1; "
        "Value := x + y + p + q + z + t end; end."
    )
    fixtures = {
        "owner": owner,
        "grouped": owner.replace("A: word = 7; var B: word = 7", "A, B: integer = 7"),
        "section_owner": section_owner,
        "client": client,
        "section_client": client.replace("; var ", "; "),
        "duplicate": client.replace("p, q:", "p, P:"),
        "external": client.replace("var x:", "var x, extra:"),
        "overflow": client.replace("z, t:", "z, t, a, b, c:"),
        "trailing": client.replace("p, q:", "p, q,:"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("owner")
        check("save the original public state object's fingerprint", """
            lda module_sum
            sta $0818
            lda module_sum_hi
            sta $0819
        """)
        build("client")
        check("save the original private state object's fingerprint", """
            lda module_sum+1
            sta $081a
            lda module_sum_hi+1
            sta $081b
        """)
        build("section_client")
        check("a var section preserves CPU, REU and external storage", """
            lda module_sum+1
            cmp $081a
            bne +
            lda module_sum_hi+1
            cmp $081b
            beq ++
        +   jmp done
        ++
        """)
        run(529, word=True)
        for form in ("grouped", "section_owner"):
            build(form)
            check(f"{form} public variables retain the canonical object", """
                lda module_export_counts
                +assert_a 4
                lda module_sum
                cmp $0818
                beq +
                jmp done
            +   lda module_sum_hi
                cmp $0819
                beq +
                jmp done
            +
            """)
        check("both accessors point to the second grouped declaration", """
            lda export_source_lo+2
            +assert_a $ff
            lda export_source_lo+3
            +assert_a $ff
            lda export_source_hi+2
            +assert_a 0
            lda export_source_hi+3
            +assert_a 0
        """)
        for name, status in (("duplicate", 2), ("external", 2), ("overflow", 3), ("trailing", 2)):
            build(name, status)
        check("release code before reusing grouped state", "jsr park_library")
        select(1)
        run(531, word=True)
        run(534, word=True)

    unit_workflow(tmp, "grouped variable declarations", fixtures, scenario)


def exported_state_workflow(tmp):
    owner = ("unit Shared; interface var Count: word; var Flag: reu byte; "
             "implementation end.")
    client = ("unit Client; interface function Value: word; implementation "
              "var n: word; external Shared.Count; "
              "var marker: byte; external Shared.Flag; "
              "function Value: word; begin n := n + 256; marker := marker + 1; "
              "if marker = 2 then n := n + 1; Value := n end; end.")
    fixtures = {
        "owner": owner,
        "client": client,
        "replacement": owner.replace("Count: word", "Count: reu word").replace(
            "Flag: reu byte", "Flag: byte"),
        "wrong_width": client.replace("n: word", "n: byte").replace("n + 256", "n + 1").replace(
            "Value := n", "Value := 1"),
        "bad_owner": owner.replace("Count: word", "Count: byte"),
        "wrong_writer": ("unit Writer; interface procedure Run; implementation "
                         "var n: byte; external Shared.Count; "
                         "procedure Run; begin n := 3 end; end."),
        "read_only": ("unit ReadOnly; interface function Value: word; implementation "
                      "var n: word; external Shared.Count; "
                      "function Value: word; begin Value := n end; end."),
        "duplicate": owner.replace("var Flag: reu byte", "var count: byte"),
        "own_use": ("unit Local; interface function Value: word; var Count: reu word; "
                    "implementation function Value: word; begin Count := Count + 1; "
                    "Value := Count end; end."),
        "dead": ("unit Dead; interface function Value: word; implementation "
                 "var unused: word; external Absent.State; "
                 "function Ghost: word; begin unused := 5; Ghost := unused end; "
                 "function Value: word; begin Value := 7 end; end."),
        "direct": ("unit Direct; interface function Value: word; implementation "
                   "function Value: word; begin Shared.Count := Shared.Count + 256; "
                   "Shared.Flag := Shared.Flag + 1; "
                   "if 2 = Shared.Flag then Shared.Count := Shared.Count + 1; "
                   "Value := Shared.Count end; end."),
        "direct_alias": ("unit Direct; interface function Value: word; implementation "
                         "var n: word; external Shared.Count; "
                         "function Value: word; begin Shared.Count := n + 1; "
                         "Value := Shared.Count end; end."),
        "dead_direct": ("unit Direct; interface function Value: word; implementation "
                        "procedure Ghost; begin Shared.Count := 12 end; "
                        "function Value: word; begin Value := 7 end; end."),
        "missing_direct": ("unit Direct; interface function Value: word; implementation "
                           "function Value: word; begin Absent.Count := 1; "
                           "Value := 7 end; end."),
        "direct_read": ("unit Direct; interface function Value: word; implementation "
                        "function Value: word; begin Value := Shared.Count end; end."),
        "direct_write": ("unit Direct; interface function Value: word; implementation "
                         "function Value: word; begin Shared.Count := 42; "
                         "Value := 0 end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("client", 4)
        offset = fixtures["client"].index("Shared.")
        check("external state binding points to the declared provider", f"""
            lda source_diagnostic
            +assert_a 1
            lda error_at
            +assert_a <{offset}
            lda error_at+1
            +assert_a >{offset}
        """)
        build("owner")
        run(0, word=True)
        check("park owner before compiling the client", "jsr park_library")
        build("client")
        check("read and write gates for both widths", """
            lda m_imports
            +assert_a 4
            lda module_pages
            +assert_a 0
            lda module_deps+1
            +assert_a 1
        """)
        run(256, word=True)
        run(513, word=True)
        select(0)
        run(513, word=True)
        build("wrong_width", 4)
        build("wrong_writer", 4)
        build("bad_owner", 4)
        offset = fixtures["bad_owner"].index("var Count")
        check("exported state reports its declaration and Pascal name", f"""
            lda link_error_reason
            +assert_a export_signature_changed
            lda source_diagnostic
            +assert_a 1
            lda error_at
            +assert_a <{offset}
            lda error_at+1
            +assert_a >{offset}
            lda link_error_name+7
            +assert_a 'C'
            lda link_error_name+11
            +assert_a 'T'
            lda link_error_name+12
            +assert_a 0
        """)
        build("duplicate", 2)
        build("read_only")
        check("read-only use imports only the getter", "lda m_imports\n+assert_a 1")
        run(513, word=True)
        select(1)
        run(769, word=True)
        build("replacement")
        check("park both generations' execution pages", "jsr park_library")
        select(1)
        run(256, word=True)
        run(513, word=True)
        build("own_use")
        run(1, word=True)
        run(2, word=True)
        build("dead")
        check("dead state alias contributed no imports", "lda m_imports\n+assert_a 0")
        run(7, word=True)

    unit_workflow(tmp, "cross-unit byte and word state", fixtures, scenario)

    def direct_access(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("owner")
        check("park the owner before resolving direct variables", "jsr park_library")
        build("direct")
        check("reuse the external IDs and leave the owner parked", """
            lda var_count
            +assert_a 2
            lda m_imports
            +assert_a 4
            lda module_pages
            +assert_a 0
        """)
        run(256, word=True)
        run(513, word=True)
        build("replacement")
        check("release the caller and the replacement owner", "jsr park_library")
        select(1)
        run(256, word=True)
        run(513, word=True)
        build("direct_alias")
        check("alias and qualified access share one variable key", """
            lda var_count
            +assert_a 1
            lda m_imports
            +assert_a 2
        """)
        run(514, word=True)
        build("direct_read")
        check("qualified read imports only the getter", "lda m_imports\n+assert_a 1")
        run(514, word=True)
        build("direct_write")
        check("qualified write imports only the setter", "lda m_imports\n+assert_a 1")
        run(0, word=True)
        select(0)
        run(42, word=True)
        build("dead_direct")
        check("discard the setter used only by a dead body", "lda m_imports\n+assert_a 0")
        run(7, word=True)
        build("missing_direct", 2)

    unit_workflow(tmp, "direct cross-unit variable access", fixtures, direct_access)


def variable_workflow(tmp):
    def state_unit(name="Owned", body="local := local + 256; remote := remote + local; Value := remote",
                   declarations="var local: word; var remote: reu word;", helpers=""):
        return (f"unit {name}; interface function Value: word; implementation "
                f"{declarations} {helpers} function Value: word; begin {body} end; end.")

    fixtures = {
        "first": state_unit(),
        "heapvars": (ROOT / "examples/heapvars.pas").read_text(),
        "other": state_unit("Other"),
        "caller": state_unit("Caller", "Value := Owned.Value()", ""),
        "failed": state_unit(body="local := 42; Value := Missing.Bad()"),
        "replacement": state_unit(body="local := local + 2; remote := remote + local; Value := remote"),
        "dead": state_unit("Dead", "Value := 7", "var unused: reu word; var local: word;",
                           "function Ghost: word; begin local := 2; unused := unused + 1; "
                           "Ghost := local + unused end;"),
        "inc_word": state_unit("IncWord", "remote := remote + 1; Value := remote",
                               "var remote: reu word;"),
        "inc_byte": state_unit("IncByte", "guard := 43981; remote := 255; remote := remote + 1; "
                               "if remote <> 0 then guard := 0; Value := guard",
                               "var remote: reu byte; var guard: reu word;"),
        "bytes": state_unit("Bytes", "local := 255; local := local + 2; remote := local; Value := remote",
                            "var local: byte; var remote: reu byte;").replace("Value: word", "Value: byte"),
        "duplicate": state_unit(declarations="var local: word; var LOCAL: reu word;"),
        "collision": state_unit(declarations="var Value: word;"),
        "type_error": state_unit(body="local := 2; Value := remote", declarations="var local: word; var remote: byte;"),
        "drop_far": state_unit(body="local := local + 1; Value := local", declarations="var local: word;"),
    }

    def scenario(check, build, run, select):
        check("init", "jsr runtime_init\nbcc +\njmp done\n+")
        check("poison three adjacent near state blocks", """
            lda #$a5
            ldx #3*state_width-1
        -   sta near_vars,x
            dex
            bpl -
        """)
        build("dead")
        run(7, word=True)
        check("unreachable variable access leaves storage and providers idle", """
            lda module_providers
            +assert_a 0
            lda active_providers
            +assert_a 0
            lda near_vars
            +assert_a $a5
        """)
        check("far-variable activation uses the helper installed at boot", """
            lda far_var_read
            +assert_a $a9
            lda #$5a
            sta far_var_value
            lda #provider_vars
            sta required_providers
            lda #0
            sta required_heap_providers
            jsr activate_providers
            lda far_var_value
            +assert_a $5a
            lda active_providers
            +assert_a provider_vars
            lda #0
            sta active_providers
        """)
        build("first")
        check("clear exactly the new generation's near state block", """
            ldx #state_width-1
        -   lda near_vars,x
            +assert_a $a5
            lda near_vars+state_width,x
            +assert_a 0
            lda near_vars+2*state_width,x
            +assert_a $a5
            dex
            bpl -
        """)
        build("caller")
        run(256, word=True)
        run(768, word=True)
        check("reload from cache after releasing code", "jsr park_library")
        run(1536, word=True)
        build("other")
        run(256, word=True)
        build("failed", 4)
        select(2)
        run(2560, word=True)
        build("replacement")
        select(2)
        run(2, word=True)
        run(6, word=True)
        select(3)
        run(768, word=True)
        build("drop_far")
        run(1, word=True)
        build("replacement")
        run(2, word=True)
        check("poison the near block for a far-only DLL", """
            lda #$5a
            sta near_vars+6*state_width
        """)
        build("bytes")
        run(1)
        for name in ("duplicate", "collision", "type_error"):
            build(name, 2)
        run(1)
        build("heapvars")
        run(4660, word=True)
        run(4660, word=True)
        check("word variable handle was freed twice", "lda heap_gen\n+assert_a 2\nlda heap_counts\n+assert_a 0")
        build("inc_word")
        check("word increment and read use one relocation each", """
            lda magic+2
            +assert_a object_far_increment
            lda m_size
            +assert_a 13
            lda m_relocs
            +assert_a 2
            lda relocs+1
            +assert_a rel_far_word_inc
            lda pending_providers
            +assert_a provider_vars
            lda near_vars+6*state_width
            +assert_a $5a
        """)
        run(1, word=True)
        check("seed the actual REU word with $fffe", """
            ldx current_slot
            lda variable_offsets,x
            sta dma_reu
            lda #$fe
            sta $5000
            lda #$ff
            sta $5001
            lda #$50
            sta dma_c64+1
            lda #0
            sta dma_c64
            sta dma_len+1
            lda host_reu_page
            clc
            adc #far_var_data_page
            sta dma_reu+1
            lda host_reu_bank
            sta dma_reu+2
            lda #2
            sta dma_len
            lda #$90
            jsr dma
            jsr park_library
        """)
        run(65535, word=True)
        run(0, word=True)
        build("inc_byte")
        check("byte increment binds a separate helper", """
            lda relocs+5
            +assert_a rel_far_byte_inc
        """)
        run(43981, word=True)
        select(6)
        run(1, word=True)

    unit_workflow(tmp, "named near and REU variables", fixtures, scenario)


def initializer_workflow(tmp):
    owner = ("unit Init; interface function Value: word; var Shared: reu word = $1200; "
             "implementation var Seed: word = 52; var Flag: byte = %101; "
             "function Value: word; begin Seed := Seed + 1; Shared := Shared + Seed; "
             "Value := Shared end; end.")
    fixtures = {
        "owner": owner,
        "replace": owner.replace("$1200", "$2000"),
        "failed": owner.replace("$1200", "$3000").replace("Value := Shared", "Value := Gone.Read()"),
        "caller": unit("Use", "Init.Value()").replace(": byte", ": word"),
        "overflow": owner.replace("%101", "256"),
        "missing": owner.replace("%101", ""),
        "alias": owner.replace("var Flag: byte = %101;", "var Flag: byte = 0; external Nope.Flag;"),
        "unused_far": unit("Dead", "7").replace(
            "implementation", "implementation var Idle: reu word = 9; "
            "function Ghost: word; begin Ghost := Idle end;"),
        "zero": unit("Zero", "7").replace("implementation", "implementation var Idle: word = 0;"),
        "wide": (ROOT / "examples/wide.pas").read_text().replace("var n: word;", "var n: word = 9;"),
        "access": ("unit Access; interface function Value: word; var Public: word = 72; "
                   "implementation var Seed: word = 24; var Sink: word = 9; "
                   "function Twice(n: word): word; begin Twice := n + n end; "
                   "function Read: word; begin Read := Twice(Seed) end; "
                   "function Value: word; begin Sink := 7; Value := Read() end; end."),
        "access_client": ("unit Client; interface function Value: word; implementation "
                          "var Seen: word; external Access.Public; "
                          "function Value: word; begin Value := Seen end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize with stale metadata and initializer scratch", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda #$ff
            ldx #0
        -   sta meta,x
            inx
            bne -
            ldx #2*state_width-1
        -   sta initial_work,x
            dex
            bpl -
        """)
        build("owner")
        check("canonical initial images and live near state", """
            lda magic+2
            +assert_a object_initial_values
            lda initial_far+1
            +assert_a $12
            lda initial_near+2
            +assert_a 52
            lda near_vars+4
            +assert_a 0
            lda initial_far+state_width-1
            +assert_a 0
        """)
        build("caller")
        run(4661, word=True)
        build("failed", 4)
        run(4715, word=True)
        check("park code without rerunning initializers", "jsr park_library")
        run(4770, word=True)
        build("replace")
        select(1)
        run(8245, word=True)
        for name, error in (("overflow", 3), ("missing", 2), ("alias", 2)):
            build(name, error)
        build("unused_far")
        check("unused initialized REU variable does not activate its helper", """
            lda module_providers+2
            +assert_a 0
            lda magic+2
            +assert_a object_version
        """)
        run(7)
        build("zero")
        check("zero initialization retains old object version", "lda magic+2\n+assert_a object_version")
        build("wide")
        check("wide initialized object uses two pages", "lda magic+2\n+assert_a object_initial_values+1")
        run(790, word=True)
        build("access")
        check("export, nested argument, and write-only variable keep their values", """
            lda initial_near
            +assert_a 72
            lda initial_near+2
            +assert_a 24
            lda initial_near+4
            +assert_a 9
        """)
        run(48, word=True)
        build("access_client")
        run(72, word=True)
        build("wide")
        check("reject relocations that overlap the initial images", """
            lda #7
            sta m_imports
            sta unit_name_count
            lda #20
            sta m_relocs
            ldy #<(imports+1+7*8)
            lda #0
        -   sta meta,y
            pha
            tya
            clc
            adc #10
            tay
            pla
            cpy #<(imports+1+7*18)
            bne -
            jsr relocation_layout
            bcc +
            jmp done
        +   inc m_relocs
            jsr relocation_layout
            bcs +
            jmp done
        +
        """)

    unit_workflow(tmp, "initialized near and REU variables", fixtures, scenario)


def case_workflow(tmp):
    prefix = "unit CaseDemo; interface function Value: word; implementation "

    def case_unit(body, declarations="var n: word;"):
        return f"{prefix}{declarations} function Value: word; begin {body} end; end."

    fixtures = {
        "demo": (ROOT / "examples/casedemo.pas").read_text(),
        "group": case_unit("n := 0; case 'B' of 'A', 'B', 'C': n := 7; 'D': n := 9 end; Value := n"),
        "default": case_unit("n := 0; case 500 of 12: n := 9; else n := 7; n := n + 1 end; Value := n"),
        "else_only": case_unit("case 3 of else n := 14 end; Value := n"),
        "no_match": case_unit("n := 4; case $0201 of 1: n := 8; $0101: n := 9 end; Value := n"),
        "nested": case_unit("n := 0; case 2 * 3 of 6: case 6 of 5: n := 2; 6: n := 4 end; "
                            "22: n := 3 else n := 8 end; Value := n"),
        "loop": case_unit("n := 0; for i := 0 to 4 do case i of 1: continue; 3: break; "
                          "else n := n + i end; Value := n", "var n, i: word;"),
        "reu_selector": case_unit("n := 0; x := $1234; case x of $34: n := 1; $1234: n := 15 end; Value := n",
                                  "var n: word; var x: reu word;"),
        "wide": case_unit("n := 0; case 500 of 1: begin " + "; ".join(["n := n + 1"] * 29)
                          + " end; 500: n := 6; else n := 2 end; Value := n"),
        "duplicate": case_unit("case 5 of 4, 2 + 3: n := 1; 5: n := 2 end; Value := n"),
        "duplicate_group": case_unit("case 5 of 4, 5, 2 + 3: n := 1 end; Value := n"),
        "nonconstant": case_unit("case 1 of n: n := 1 end; Value := n"),
        "no_separator": case_unit("case 1 of 1: n := 1 2: n := 2 end; Value := n"),
        "byte_overflow": case_unit("x := 1; case x of 256: n := 1 end; Value := n", "var x: byte; var n: word;"),
        "no_slot": case_unit("case 1 of 1: n := 7 end; Value := n", "var n, a, b, c, d, e, f, g: word;"),
        "calls": ("unit Keys; interface function Read: byte; function Count: byte; "
                  "implementation var n: byte; function Read: byte; "
                  "begin n := n + 1; Read := n end; function Count: byte; begin Count := n end; end."),
        "client": ("unit Menu; interface function Value: byte; implementation uses Keys; "
                   "var n: byte; function Value: byte; begin case Read() of 1, 2: n := 4; "
                   "5: n := 5 else n := 8 end; Value := n + Count() end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name, value in (("demo", 22), ("group", 7), ("default", 8), ("else_only", 14), ("no_match", 4),
                            ("nested", 4), ("loop", 2), ("reu_selector", 15)):
            build(name)
            run(value, word=True)
        build("duplicate", 2)
        duplicate_at = fixtures["duplicate"].index("5: n := 2")
        check("the duplicate error points at the second label", f"""
            lda error_at
            +assert_a <{duplicate_at}
            lda error_at+1
            +assert_a >{duplicate_at}
        """)
        for name in ("duplicate_group", "nonconstant", "no_separator"):
            build(name, 2)
        for name in ("byte_overflow", "no_slot"):
            build(name, 3)
        check("restore the published case DLL after syntax errors", "jsr park_library")
        run(15, word=True)
        build("wide")
        check("a case miss gets an absolute branch across the code boundary", """
            lda magic+2
            and #1
            +assert_a 0
            lda branch_mode+2
            +assert_a $80
            jsr park_library
        """)
        run(6, word=True)
        build("calls")
        build("client")
        run(5)
        check("release the case caller and its linked selector", "jsr park_library")
        run(6)
        run(11)

    unit_workflow(tmp, "case selection", fixtures, scenario)


def counted_loop_workflow(tmp):
    prefix = "unit Counted; interface function Value: word; implementation "

    def counted(body, declarations="var i, n: word;"):
        return f"{prefix}{declarations} function Value: word; begin {body} end; end."

    fixtures = {
        "example": (ROOT / "examples/counted.pas").read_text(),
        "word_max": counted("n := 0; for i := $fffe to $ffff do n := n + 1; Value := n"),
        "word_min": counted("n := 0; for i := 1 downto 0 do n := n + 1; Value := n"),
        "empty": counted("n := 3; for i := 4 to 3 do n := 9; for i := 2 downto 3 do n := 9; Value := n"),
        "single": counted("n := 0; for i := 4 to 4 do n := n + 1; Value := n"),
        "jump": counted("n := 0; for i := 5 downto 0 do begin if i = 4 then continue; "
                        "if i = 2 then break; n := n + i end; Value := n"),
        "nested": counted("n := 0; for i := 1 to 3 do for j := i downto 1 do n := n + j; Value := n",
                          "var i, j, n: word;"),
        "array_init": counted("n := 0; for i := 0 to 1 do n := n + a[i]; Value := n",
                              "var i, n: word; var a: array[2] of word = (4, 5);"),
        "far": counted("n := 0; for i := 253 to 255 do n := n + 1; Value := n", "var i: reu byte; var n: word;"),
        "reuse": counted("for i := 0 to 1 do for i := 2 to 3 do n := 7; Value := n"),
        "assignment": counted("for i := 0 to 1 do i := 7; Value := i"),
        "array": counted("for i := 0 to 1 do n := 7; Value := n", "var i: array[2] of word; var n: word;"),
        "direction": counted("for i := 0 until 1 do n := 7; Value := n"),
        "no_slot": counted("for i := 0 to 1 do n := 7; Value := n", "var i, n, a, b, c, d, e, f: word;"),
        "provider": ("unit EndPt; interface function Limit: byte; function Calls: byte; "
                     "implementation var hits: byte; function Limit: byte; "
                     "begin hits := hits + 1; Limit := 255 end; function Calls: byte; "
                     "begin Calls := hits end; end."),
        "caller": ("unit ForUse; interface function Value: byte; implementation uses EndPt; "
                   "var i, n: byte; function Value: byte; begin n := 0; "
                   "for i := 254 to Limit() do n := n + 1; Value := n + Calls() end; end."),
    }
    fixtures["extended"] = fixtures["example"].replace(
        "  Value := total", "  total := total + 1;\n" * 4 + "  Value := total")

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name, value in (("example", 13), ("word_max", 2), ("word_min", 2), ("empty", 3),
                            ("single", 1), ("jump", 8), ("nested", 10), ("array_init", 9), ("far", 3)):
            build(name)
            run(value, word=True)
        build("extended")
        check("two-page counted object uses version 38", """
            lda magic+2
            +assert_a object_counted+1
            lda #object_array_abi+1
            sta magic+2
            jsr validate_object
            bcs +
            jmp done
        +   jsr park_library
        """)
        run(17, word=True)
        for name, error in (("reuse", 2), ("assignment", 2), ("array", 2), ("direction", 2), ("no_slot", 3)):
            build(name, error)
        check("park the earlier counted DLL", "jsr park_library")
        run(17, word=True)
        build("provider")
        build("caller")
        run(3)
        check("release caller and the DLL supplying its bound", "jsr park_library")
        run(4)

    unit_workflow(tmp, "inclusive counted loops", fixtures, scenario)


def loop_jump_workflow(tmp):
    def program(body, *, variables="var n: word;", helpers="", name="Flow"):
        return (f"unit {name}; interface function Value: word; implementation "
                f"{variables} {helpers} function Value: word; begin {body} end; end.")

    long_body = "; ".join(["n := n + 1"] * 16 + ["n := n + 2"])
    fixtures = {
        "while_jumps": program("n := 0; t := 0; while n < 8 do begin n := n + 1; "
                               "if n < 3 then continue; if n = 5 then break; "
                               "t := t + n end; Value := t + n", variables="var n, t: word;"),
        "repeat_continue": program("n := 0; repeat n := n + 1; if n <= 3 then continue; "
                                   "n := 99 until n >= 3; Value := n"),
        "loopjump": (ROOT / "examples/loopjump.pas").read_text(),
        "long_break": program(f"n := 0; while n < 36 do begin if n = 0 then break; "
                              f"{long_body} end; Value := n"),
        "break_to_return": program("n := 1; Head; Value := n", helpers=
                                   "procedure Head; begin while n = 1 do break end;"),
        "named_jump": program("Continue(); Value := Break", variables="var Break: word;",
                              helpers="procedure Continue; begin Break := Break + 1 end;"),
        "outside_break": program("if 1 = 1 then BrEaK; Value := n"),
        "outside_continue": program("CoNtInUe; Value := n"),
    }
    offset = fixtures["outside_continue"].index("CoNtInUe")
    fixtures["outside_continue"] = fixtures["outside_continue"].replace(
        "CoNtInUe", " " * (253 - offset) + "CoNtInUe")

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name, expected in (("while_jumps", 12), ("repeat_continue", 3),
                               ("break_to_return", 1), ("named_jump", 1), ("long_break", 0),
                               ("loopjump", 33)):
            build(name)
            if name == "long_break":
                check("distant break uses a relocatable jump", """
                    lda branch_mode+3
                    +assert_a $80
                """)
            run(expected, word=True)
        check("restore nested loop jumps", "jsr park_library")
        run(33, word=True)
        for name, keyword in (("outside_break", "BrEaK"), ("outside_continue", "CoNtInUe")):
            build(name, 2)
            location = fixtures[name].index(keyword)
            check(f"diagnostic points to {keyword}", f"""
                lda error_at
                +assert_a <{location}
                lda error_at+1
                +assert_a >{location}
            """)
        run(33, word=True)

    unit_workflow(tmp, "native loop jumps", fixtures, scenario)


def boolean_condition_workflow(tmp):
    prefix = ("unit Logic; interface function Value: word; implementation var n, i: word; "
              "function Value: word; begin ")

    def condition(body):
        return prefix + body + " end; end."

    long_rhs = " + ".join(["n"] * 19)
    fixtures = {
        "logic": (ROOT / "examples/logic.pas").read_text(),
        "precedence": condition("if 1 = 1 or 0 = 1 and 0 = 1 then n := 7 else n := 3; Value := n"),
        "grouped": condition("if (1 = 1 or 0 = 1) and 0 = 1 then n := 7 else n := 3; Value := n"),
        "negated": condition("if not not (1 = 1 and not (3 > 4 or 5 <> 5)) then n := 9; Value := n"),
        "literal": condition("if ('<' (* > <= ignored *) + 1) = 61 and ('(' < ')') then n := 8; Value := n"),
        "skipped_error": condition("if 1 = 0 and 1 div 0 = 0 or 1 = 1 then n := 11; Value := n"),
        "loop": condition("while i < 8 and n < 10 do begin i := i + 1; "
                          "if i < 3 then continue; n := n + 2 end; Value := n + i"),
        "repeat": condition("repeat i := i + 1; if i < 3 then continue; n := n + 1 "
                            "until i >= 3 and n >= 1; Value := n + i"),
        "long_rhs": condition(f"n := 0; if n = 0 or {long_rhs} > 20 then n := 15; Value := n"),
        "page": (prefix + "if 1 = 0 ").ljust(255) + "oR 2 = 2 then n := 13; Value := n end; end.",
        "missing_rhs": condition("if 1 = 1 and then n := 7; Value := n"),
        "missing_close": condition("if (1 = 1 or 0 = 1 then n := 7; Value := n"),
        "sensor": ("unit Sensor; interface function Read: word; function Bump: word; implementation "
                   "var ticks: reu word; function Read: word; begin Read := ticks end; "
                   "function Bump: word; begin ticks := ticks + 1; Bump := ticks end; end."),
        "caller": ("unit Caller; interface function Value: word; implementation uses Sensor; "
                   "var n: word; function Value: word; begin "
                   "if 1 = 1 or Bump() = 1 then n := 1; "
                   "if 1 = 2 and Bump() = 1 then n := 99; "
                   "if n = 1 and (1 = 2 or Bump() = 1) then n := 17; Value := n end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name, expected in (("logic", 71), ("precedence", 7), ("grouped", 3), ("negated", 9),
                               ("literal", 8), ("skipped_error", 11), ("loop", 17),
                               ("repeat", 4), ("long_rhs", 15), ("page", 13)):
            build(name)
            if name == "long_rhs":
                check("long OR shortcut uses a relocatable jump", """
                    lda branch_mode+2
                    +assert_a $80
                """)
            run(expected, word=True)
        for bad in ("missing_rhs", "missing_close"):
            build(bad, 2)
        run(13, word=True)
        build("sensor")
        build("caller")
        check("release both caller and sensor", "jsr park_library")
        run(17, word=True)
        select(1)
        run(1, word=True)

    unit_workflow(tmp, "short-circuit Boolean conditions", fixtures, scenario)


def boolean_value_workflow(tmp):
    def flag_unit(body, variables="var flag: boolean; var n: word;"):
        return ("unit Flags; interface function Value: word; implementation "
                f"{variables} function Value: word; begin {body} end; end.")

    page_prefix = flag_unit("flag := ").removesuffix(" end; end.")
    fixtures = {
        "demo": (ROOT / "examples/flagdemo.pas").read_text(),
        "predicates": flag_unit("flag := false or 2 <= 3 and not FALSE; "
                                "if (flag = true) and not (flag <> true) then n := 13; "
                                "if false or not (flag) then n := 99; Value := n"),
        "constants": flag_unit("if (flag = Alias) and not Off then n := 73; Value := n",
                               "type Switch = boolean; const On: Switch = true; Alias = ON; "
                               "Off: boolean = false; var flag: reu boolean = Alias; var n: word;"),
        "shadow_constant": flag_unit("if Pick(256) = 256 and Flag then n := 74; Value := n",
                                    "const Flag = true; var n: word; "
                                    "function Pick(Flag: word): word; begin Pick := Flag end;"),
        "literals": flag_unit("flag := false and 1 div 0 = 0; "
                              "if (false) or TRUE then flag := not flag; "
                              "if flag then n := 31; Value := n"),
        "page": page_prefix.ljust(255) + "tRuE; if flag then n := 41; Value := n end; end.",
        "hex": flag_unit("if ($face) = $face then n := 53; Value := n", "var face: boolean; var n: word;"),
        "false_init": flag_unit("if flag then n := 9 else n := 12; Value := n",
                                "var flag: reu boolean = false; var n: word;"),
        "number": flag_unit("flag := 1; Value := n"),
        "arithmetic": flag_unit("if flag + 1 = 2 then n := 7; Value := n"),
        "scalar": flag_unit("n := flag; Value := n"),
        "mixed": flag_unit("flag := true = 1; Value := n"),
        "ordering": flag_unit("flag := false < true; Value := n"),
        "initializer": flag_unit("Value := n", "var flag: boolean = 1; var n: word;"),
        "numeric_constant_as_bool": flag_unit("Value := n", "const On = 1; var flag: boolean = On; var n: word;"),
        "numeric_as_bool_constant": flag_unit("Value := n", "const On: boolean = 1; var n: word;"),
        "bool_constant_as_number": flag_unit("Value := On", "const On = true;"),
        "bool_constant_as_number_init": flag_unit("Value := n", "const On = true; var n: word = On;"),
        "bool_constant_as_type": flag_unit("Value := n", "const On = true; var n: On;"),
        "constant_compared_to_number": flag_unit("if 1 = On then n := 7; Value := n",
                                                 "const On = true; var n: word;"),
        "counted": flag_unit("for flag := 0 to 1 do n := 7; Value := n"),
        "case_selector": flag_unit("case flag of 0: n := 7 end; Value := n"),
        "external_reu": flag_unit("Value := n", "var flag: reu boolean; external Sensor.Flag; var n: word;"),
        "external_initial": flag_unit("Value := n", "var flag: boolean = true; external Sensor.Flag; var n: word;"),
        "sensor": ("unit Sensor; interface function Count: word; function Next: word; "
                   "implementation var ticks: reu word; "
                   "function Count: word; begin Count := ticks end; "
                   "function Next: word; begin ticks := ticks + 1; Next := ticks end; end."),
        "caller": ("unit Caller; interface function Value: word; implementation uses Sensor; "
                   "var flag: boolean; var n: word; function Value: word; begin "
                   "flag := true or Next() = 1; "
                   "flag := flag and false and Next() = 1; "
                   "flag := flag or Next() = 1; "
                   "if flag then n := 23; Value := n + Count() end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        run(1, word=True)
        check("release the initialized Boolean DLL", "jsr park_library")
        run(2, word=True)
        run(2, word=True)
        for name, expected in (("predicates", 13), ("literals", 31), ("page", 41), ("hex", 53), ("false_init", 12)):
            build(name)
            run(expected, word=True)
        build("constants")
        check("park code using a named REU Boolean initializer", "jsr park_library")
        run(73, word=True)
        for name in ("number", "arithmetic", "scalar", "mixed", "ordering", "initializer",
                     "counted", "case_selector", "external_reu", "external_initial",
                     "numeric_constant_as_bool", "numeric_as_bool_constant", "bool_constant_as_number",
                     "bool_constant_as_number_init", "bool_constant_as_type", "constant_compared_to_number"):
            build(name, 2)
        run(73, word=True)
        build("shadow_constant")
        run(74, word=True)
        build("sensor")
        build("caller")
        check("release caller and sensor before evaluating", "jsr park_library")
        run(24, word=True)
        select(2)
        run(1, word=True)

    unit_workflow(tmp, "private Boolean values", fixtures, scenario)


def boolean_result_workflow(tmp):
    guard = (ROOT / "examples/guard.pas").read_text()
    caller = (ROOT / "examples/gateuse.pas").read_text()
    wide_body = "; ".join(["n := n + 1"] * 32)
    fixtures = {
        "guard": guard,
        "gateuse": caller,
        "alias": caller.replace("uses Guard;", "").replace(
            "function Value: word;\nbegin",
            "function Try(id: word): boolean; external Guard.Allow; "
            "function Read: word; external Guard.Count; function Value: word;\nbegin",
        ).replace("Allow(0)", "Try(0)").replace("Guard.Allow(300)", "Try(300)").replace("Count()", "Read()"),
        "replacement": guard.replace("id >= 300", "id < 300"),
        "byte_replacement": guard.replace(": boolean", ": byte").replace("id >= 300", "1"),
        "wrong_return": guard.replace("id >= 300", "1"),
        "wrong_argument": caller.replace("Guard.Allow(300)", "Guard.Allow()"),
        "numeric_context": caller.replace("score := 0", "score := Guard.Allow(300)"),
        "private": ("unit Local; interface function Value: byte; implementation var n: byte; "
                    "function Test(x: word): boolean; forward; "
                    "function Probe: boolean; begin Probe := Test(900) end; "
                    "function Test(x: word): boolean; begin Test := x > 800 end; "
                    "function Value: byte; begin if (Probe()) then n := 3; Value := n end; end."),
        "wide": ("unit WideBool; interface function Value: boolean; implementation var n, i: word; "
                 f"function Value: boolean; begin n := 0; {wide_body}; "
                 "for i := 0 to 1 do n := n + 1; Value := n = 34 end; end."),
        "array": ("unit ArrBool; interface function Match(var data: array of word): boolean; "
                  "implementation function Match(var data: array of word): boolean; "
                  "begin Match := data[0] = 300 end; end."),
        "array_user": ("unit ArrayUse; interface function Value: byte; implementation var n: byte; "
                       "var data: array[5..6] of word; function Value: byte; "
                       "begin data[5] := 300; if ArrBool.Match(data) then n := 9; Value := n end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("guard")
        check("Boolean exports select version 39 and cannot use an older tag", """
            lda magic+2
            +assert_a object_boolean
            lda exports+8
            +assert_a type_boolean|4
            lda #object_counted
            sta magic+2
            jsr validate_object
            bcs +
            jmp done
        +
        """)
        build("gateuse")
        check("the Boolean import selects version 39 without a Boolean export", """
            lda magic+2
            +assert_a object_boolean
            lda #object_counted
            sta magic+2
            ldx #publish_disk
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_link
            jsr park_library
        """)
        run(101, word=True)
        build("alias")
        run(102, word=True)
        build("wrong_argument", 2)
        build("numeric_context", 2)
        build("wrong_return", 2)
        build("byte_replacement", 4)
        run(103, word=True)
        build("replacement")
        select(1)
        run(1, word=True)
        build("private")
        check("a reachable private result leaves the old object format available", """
            lda magic+2
            cmp #object_boolean
            bcc +
            jmp done
        +
        """)
        run(3)
        build("wide")
        check("Boolean versions retain counted-loop relocations and both code pages", """
            lda magic+2
            +assert_a object_boolean+1
            jsr park_library
        """)
        run(1)
        build("array")
        build("array_user")
        run(9)

    unit_workflow(tmp, "Boolean function results and DLL signatures", fixtures, scenario)


def boolean_state_workflow(tmp):
    panel = (ROOT / "examples/panel.pas").read_text()
    caller = (ROOT / "examples/paneluse.pas").read_text()
    fixtures = {
        "panel": panel,
        "caller": caller,
        "compatible": panel.replace("Enabled: boolean = true", "Enabled: reu boolean = false")
                           .replace("Pending: reu boolean", "Pending: boolean"),
        "byte_owner": panel.replace("boolean", "byte").replace(" = true", " = 1"),
        "read": ("unit ReadFlag; interface function Value: byte; implementation var n: byte; "
                 "function Value: byte; begin if Panel.Enabled then n := 7; Value := n end; end."),
        "write": ("unit SetFlag; interface procedure SetIt; implementation procedure SetIt; "
                  "begin Panel.Enabled := true end; end."),
        "alias_write": ("unit SetFlag; interface procedure SetIt; implementation "
                        "var Active: boolean; external Panel.Enabled; "
                        "procedure SetIt; begin Active := true end; end."),
        "byte_alias": ("unit BadFlag; interface procedure SetIt; implementation "
                       "var Active: byte; external Panel.Enabled; "
                       "procedure SetIt; begin Active := 1 end; end."),
        "numeric_write": caller.replace("not Panel.Enabled", "1"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("panel")
        check("Boolean setters require version 41 and a reserved export name", """
            lda magic+2
            +assert_a object_boolean_state
            lda exports+8
            +assert_a type_boolean
            lda exports+18
            +assert_a signature_boolean_setter
            lda #object_boolean
            sta magic+2
            jsr validate_object
            bcs +
            jmp done
        +   lda #object_boolean_state
            sta magic+2
            lda exports+11
            and #$7f
            sta exports+11
            jsr validate_object
            bcs +
            jmp done
        +
        """)
        build("caller")
        run(16, word=True)
        check("release the owner and the Boolean reader and writer", "jsr park_library")
        run(1, word=True)
        build("byte_owner", 4)
        build("byte_alias", 4)
        build("numeric_write", 2)
        run(16, word=True)
        build("compatible")
        select(1)
        run(0, word=True)
        build("read")
        check("a getter-only import retains version 39", "lda magic+2\n+assert_a object_boolean")
        run(7)
        build("write")
        check("a setter-only import uses 41 and rejects downgrade", """
            lda magic+2
            +assert_a object_boolean_state
            lda #object_boolean
            sta magic+2
            ldx #publish_disk
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_link
        """)
        build("alias_write")
        select(1)
        run(17, word=True)

    unit_workflow(tmp, "shared Boolean state and typed getters and setters", fixtures, scenario)


def string_workflow(tmp):
    def program(declarations, body):
        return (f"unit Text; interface function Value: word; implementation {declarations} "
                f"var n: word; function Value: word; begin {body} end; end.")

    fixtures = {
        "demo": (ROOT / "examples/textdemo.pas").read_text(),
        "empty": program("var a: string[5]; var b: string[8] = '';",
                         "Value := Length(a) + Length(b)"),
        "group": program("var a, b: string[4] = 'A''B';",
                         "if a[2] = '''' then n := Length(a); a[1] := 'X'; "
                         "if b[1] = 'A' then n := n + Length(b); Value := n"),
        "cross": program("var padding: array[255] of byte; var s: string[7] = 'XY';",
                         "if s[2] = 'Y' then n := Length(s); s[2] := 'Z'; Value := n"),
        "upper": program("var padding: array[256] of byte; var s: string[7] = 'XY';",
                         "if s[2] = 'Y' then n := Length(s); s[2] := 'Z'; Value := n"),
        "full": program(f"var s: string[255] = '{'A' * 255}';",
                        "if s[255] = 'A' then n := Length(s); Value := n"),
        "subscript": program("var s: string[3] = 'A'; var a: array[65..65] of word;",
                             "a[65] := 256; Value := a[s[1]] + Length(s)"),
        "zero_index": program("var s: string[5] = 'ABC';", "s[0] := 'X'; Value := Length(s)"),
        "past_length": program("var s: string[5] = 'ABC';",
                               "if s[4] = 'X' then n := 5; Value := n"),
        "empty_index": program("var s: string[5];", "s[1] := 'X'; Value := Length(s)"),
        "capacity": program("var s: string[256];", "Value := 0"),
        "overlong": program("var s: string[2] = 'ABC';", "Value := 0"),
        "unterminated": program("var s: string[5] = 'ABC\n;", "Value := 0"),
        "array_length": program("var s: array[5] of byte;", "Value := Length(s)"),
        "array_ref": ("unit Refuse; interface function Value: word; implementation var s: string[3]; "
                      "function Read(var a: array of byte): word; begin Read := 7 end; "
                      "function Value: word; begin Value := Read(s) end; end."),
        "legacy_length": ("unit Legacy; interface function Value: word; implementation var n: word; "
                          "function Length: word; begin Length := 17 end; "
                          "function Value: word; begin if Length = 17 then n := Length(); "
                          "Value := n end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("checked string indexing selects the new format", "lda magic+2\n+assert_a object_strings")
        run(261, word=True)
        check("park the edited string DLL", "jsr park_library")
        run(5, word=True)
        for name, expected in (("empty", 0), ("group", 6), ("cross", 2),
                               ("upper", 2), ("full", 255), ("subscript", 257)):
            build(name)
            if name == "full":
                check("the full initializer uses two object pages", "lda magic+2\n+assert_a object_strings+1")
            run(expected, word=True)
        for name in ("zero_index", "past_length", "empty_index"):
            build(name)
            expected_length = 0 if name == "empty_index" else 3
            check(f"{name} returns a range error and preserves the string", f"""
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
                lda #0
                sta ptr
                lda current_slot
                ora #>array_data_ram
                sta ptr+1
                ldy #0
                lda (ptr),y
                +assert_a {expected_length}
                iny
                lda (ptr),y
                +assert_a {0 if name == "empty_index" else 65}
            """)
        for name, status in (("capacity", 3), ("overlong", 3), ("unterminated", 2),
                             ("array_length", 2), ("array_ref", 2)):
            build(name, status)
        build("legacy_length")
        run(17, word=True)

    unit_workflow(tmp, "bounded string literals, length and character access", fixtures, scenario)


def string_copy_workflow(tmp):
    def program(declarations, body):
        return (f"unit Copies; interface function Value: word; implementation {declarations} "
                f"var n: word; function Value: word; begin {body} end; end.")

    fixtures = {
        "demo": (ROOT / "examples/copydemo.pas").read_text(),
        "empty": program("var a: string[7] = 'keep'; var b: string[7] = 'same';",
                         "a := ''; if Length(a) = 0 then b := a else b := 'X'; "
                         "Value := Length(a) + Length(b)"),
        "self": program("var a: string[3] = 'A''B';",
                        "a := a; if a[2] = '''' then n := Length(a); Value := n"),
        "counters": program("var a: string[3] = 'XYZ'; var b: string[3];",
                            "n := State.Next() + Far.Next(); b := a; Value := n + Length(b)"),
        "source_crosses": program("var padding: array[254] of byte; "
                                  "var a: string[6] = 'AWZ'; var b: string[6];",
                                  "b := a; if b[3] = 'Z' then n := Length(b); Value := n"),
        "destination_crosses": program("var padding: array[254] of byte; "
                                       "var b: string[6]; var a: string[6] = 'BCD';",
                                       "b := a; if b[3] = 'D' then n := Length(b); Value := n"),
        "full": program("var b: string[255];",
                        f"b := '{'Z' * 255}'; if b[255] = 'Z' then n := Length(b); Value := n"),
        "exact_empty": program("var padding: array[509] of byte; var s: string[1] = 'A';",
                               "s := ''; Value := Length(s)"),
        "overflow": program("var b: string[2] = 'OK'; var a: string[5] = 'large';",
                            "b := a; Value := Length(b)"),
        "literal_overflow": program("var b: string[2];", "b := 'ABC'; Value := Length(b)"),
        "arena_overflow": program("var padding: array[509] of byte; var b: string[1];",
                                  "b := 'X'; Value := Length(b)"),
        "wrong_type": program("var a: array[2] of byte; var b: string[2];",
                              "b := a; Value := Length(b)"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("copy selects version 45 even when checked indexing is present",
              "lda magic+2\n+assert_a object_string_copy")
        run(259, word=True)
        check("park the edited source and its destination", "jsr park_library")
        run(2, word=True)
        for name, expected in (("empty", 0), ("self", 3), ("counters", 5), ("source_crosses", 3),
                               ("destination_crosses", 3), ("full", 255), ("exact_empty", 0)):
            build(name)
            if name == "full":
                check("a full-capacity assignment uses the two-page format and restores",
                      "lda magic+2\n+assert_a object_string_copy+1\njsr park_library")
            run(expected, word=True)
        build("overflow")
        check("overflow preserves the destination header and both characters", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
            lda #0
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            ldy #0
            lda (ptr),y
            +assert_a 2
            iny
            lda (ptr),y
            +assert_a 'O'
            iny
            lda (ptr),y
            +assert_a 'K'
        """)
        build("literal_overflow", 3)
        build("arena_overflow", 3)
        build("wrong_type", 2)

    unit_workflow(tmp, "whole-string assignment", fixtures, scenario)


def string_compare_workflow(tmp):
    def program(declarations, body, *, helpers=""):
        return (f"unit StrCmp; interface function Value: word; implementation {declarations} "
                f"var n: word; {helpers} function Value: word; begin {body} end; end.")

    def crossing(first, second):
        return program(f"var padding: array[255] of byte; var {first}: string[7] = 'ABCD'; "
                       f"var {second}: string[7] = 'ABCE';",
                       "if a < b then n := 1 else n := 2; Value := n")

    fixtures = {
        "demo": (ROOT / "examples/strcmp.pas").read_text(),
        "client": ("unit Client; interface function Value: word; implementation uses StrCmp; "
                   "function Value: word; begin Value := StrCmp.Value() end; end."),
        "replacement": program("var a: string[3] = 'Z';",
                               "if a >= 'A' then n := 128; Value := n"),
        "operators": program(
            "var a: string[3] = 'AB'; var b: string[8] = 'AB'; var c: string[3] = 'ABC';",
            "if a = b then n := n + 1; if a <> c then n := n + 2; "
            "if a < c then n := n + 4; if a <= b then n := n + 8; "
            "if c > a then n := n + 16; if c >= b then n := n + 32; Value := n"),
        "left_crosses": crossing("a", "b"),
        "right_crosses": crossing("b", "a"),
        "full": program(f"var a: string[255] = '{'Z' * 255}';",
                        "if a = a then n := Length(a); Value := n"),
        "empty": program("var a: string[2];",
                         "if ('' = a) and (a < 'A') and ('A' > a) and ('aa' <> '') "
                         "then n := 3; Value := n"),
        "literals": program("",
                            "if ('A''<B' < 'A''<C') and ('Z' < 'ZA') and ('A' = 65) "
                            "then n := 11; Value := n"),
        "characters": program("var a: string[3] = 'X';",
                              "if (a[1] = 'X') and ('X' = a[1]) and ('\t' = 9) "
                              "then n := 9; Value := n"),
        "shadow": program("var a: string[3] = 'X';", "Value := Pick(88)", helpers=
                          "function Pick(a: word): word; begin if a = 88 then n := 7; Pick := n end;"),
        "reverse": program("var a: string[3] = 'ZZ';",
                           "if a > 'A' then n := 3; if 'ZZZ' >= a then n := n + 4; Value := n"),
        "loop": program("var a: string[3] = 'CA';",
                        "while a <> 'CB' do a[2] := 'B'; "
                        "repeat n := n + 1 until a = 'CB'; Value := n"),
        "invalid_rhs": program("var a: string[4];", "if a < 7 then n := 1; Value := n"),
        "range": program("var a: string[2] = 'OK'; var b: string[2] = 'OK';",
                         "if a = b then n := 1; Value := n"),
        "short_circuit": program("var a: string[2] = 'OK';",
                                 "if not (false and (a = 'X')) then n := 3; "
                                 "if true or (a > '') then n := n + 4; Value := n"),
        "unused": program("var a: string[3];", "Value := 7", helpers=
                          "function Dead: word; begin if a <= '' then n := 6; Dead := n end;"),
    }

    def corrupt_header(check, offset):
        check("set a length greater than the declared capacity", f"""
            lda #{offset}
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            ldy #0
            lda #3
            sta (ptr),y
        """)

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("compilation selects the two-page string comparison format",
              "lda magic+2\n+assert_a object_string_compare+1")
        run(259, word=True)
        check("park the edited strings", "jsr park_library")
        run(4, word=True)
        for name, expected in (("operators", 63), ("left_crosses", 1), ("right_crosses", 2),
                               ("full", 255), ("empty", 3), ("literals", 11),
                               ("characters", 9), ("shadow", 7), ("reverse", 7), ("loop", 1)):
            build(name)
            if name == "full":
                check("a full string selects the two-page comparison format",
                      "lda magic+2\n+assert_a object_string_compare+1\njsr park_library")
            if name == "reverse":
                check("a smaller unit selects the single-page comparison format",
                      "lda magic+2\n+assert_a object_string_compare")
            run(expected, word=True)
        build("short_circuit")
        corrupt_header(check, 0)
        run(7, word=True)
        for offset in (0, 3):
            build("range")
            corrupt_header(check, offset)
            check("comparison rejects a corrupt length", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
            """)
        build("invalid_rhs", 2)
        build("unused")
        check("a dead comparison adds no provider or comparison ABI", """
            lda m_imports
            +assert_a 0
            lda magic+2
            cmp #object_string_compare
            bcc +
            jmp done
        +
        """)
        run(7, word=True)
        build("demo")
        build("client")
        run(259, word=True)
        build("replacement")
        select(1)
        run(128, word=True)
        check("park the unchanged caller and its replacement", "jsr park_library")
        run(128, word=True)

    unit_workflow(tmp, "whole-string comparisons", fixtures, scenario)


def string_reference_compare_workflow(tmp):
    def caller(initializer):
        return (
            "unit Client; interface function Value: word; implementation "
            f"var padding: array[255] of byte; var item: string[8] = '{initializer}'; "
            "function Value: word; begin Value := MatchStr.Check(item) end; end."
        )

    def provider(statements, *, declarations=""):
        return (
            "unit MatchStr; interface function Check(var item: string): word; "
            f"implementation {declarations} var score: word; "
            "function Check(var item: string): word; begin "
            f"{statements}; Check := score end; end."
        )

    fixtures = {
        "provider": (ROOT / "examples/matchstr.pas").read_text(),
        "demo": (ROOT / "examples/trymatch.pas").read_text(),
        "replacement": provider(
            "if (item <= pivot) and (pivot >= item) and (item <> '') "
            "then score := 7 else score := 0",
            declarations="var pivot: string[8] = 'ABCF';",
        ),
        "empty": caller(""),
        "literal_left": caller("Z"),
        "prefix": caller("ABC"),
        "equal": caller("ABCE"),
        "greater": caller("ABCF"),
        "invalid_rhs": provider("if item < 7 then score := 9"),
        "range": provider("if '' <= item then score := 4"),
        "skip": provider("if true or ('' = item) then score := 7"),
        "dead": (
            "unit Client; interface function Value: word; implementation "
            "function Dead(var item: string): word; begin if item = '' then begin end; "
            "Dead := 0 end; function Value: word; begin Value := 8 end; end."
        ),
        "scalar_shadow": (
            "unit Client; interface function Value: word; implementation "
            "var score: word; var item: string[4]; "
            "function Pick(item: word): word; begin if 'A' = item then score := 7; "
            "Pick := score end; function Value: word; begin Value := Pick(65) end; end."
        ),
        "self": ("unit Client; interface function Value: word; implementation "
                 "var item: string[255] = '" + "X" * 255 + "'; var score: word; "
                 "function Same(var text: string): word; begin "
                 "if text = text then score := 255; Same := score end; "
                 "function Value: word; begin Value := Same(item) end; end."),
    }
    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        check("a reachable borrowed comparison uses the new object ABI", """
            lda magic+2
            cmp #object_string_reference_compare
            bcs +
            jmp done
        +
        """)
        build("demo")
        run(257, word=True)
        check("restore the two arenas and preserve the caller's edit", "jsr park_library")
        run(2, word=True)
        for name, expected in (("empty", 257), ("literal_left", 3), ("prefix", 257),
                               ("equal", 2), ("greater", 0), ("self", 255),
                               ("scalar_shadow", 7), ("dead", 8)):
            build(name)
            if name == "self":
                check("a full string uses the two-page reference comparison format",
                      "lda magic+2\n+assert_a object_string_reference_compare+1")
            if name == "dead":
                check("discard a dead borrowed comparison without upgrading the object", """
                    lda m_imports
                    +assert_a 0
                    lda magic+2
                    cmp #object_string_reference
                    bcc +
                    jmp done
                +
                """)
            run(expected, word=True)
        build("replacement")
        select(1)
        run(7, word=True)
        build("invalid_rhs", 2)
        run(7, word=True)
        build("range")
        check("a reference on the right alone also requires the new ABI", """
            lda magic+2
            +assert_a object_string_reference_compare
        """)
        build("equal")
        check("the owned-left mode rejects a corrupt borrowed source length", """
            lda #$ff
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            lda $01
            pha
            and #$fe
            sta $01
            ldy #0
            lda #9
            sta (ptr),y
            pla
            sta $01
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
        """)
        build("skip")
        select(2)
        run(7, word=True)

    unit_workflow(tmp, "whole-string comparisons through references", fixtures, scenario)


def string_concat_workflow(tmp):
    def program(declarations, body, *, helpers=""):
        return (f"unit JoinDemo; interface function Value: word; implementation {declarations} "
                f"var n: word; {helpers} function Value: word; begin {body} end; end.")

    small = "var a: string[3] = 'AB'; var b: string[3] = 'K';"
    fixtures = {
        "demo": (ROOT / "examples/joindemo.pas").read_text(),
        "narrow": program(small, "b := 'X' + a; Value := Length(b)"),
        "aliases": program("var a: string[7] = 'XY';",
                           "a := 'A' + a + a + 'Z'; "
                           "if a = 'AXYXYZ' then n := Length(a); Value := n"),
        "empty": program(small, "a := '' + '' + ''; Value := Length(a)"),
        "grouped": program(small, "b := (('A' + '') + ('B' + 'C')); "
                           "if b = 'ABC' then n := 9; Value := n"),
        "quoted": program(small, "b := 'A' + '''' + 'C'; "
                          "if b[2] = '''' then n := Length(b); Value := n"),
        "branches": program(small, "if false then a := 'X' + 'Y' "
                            "else a := (a + 'Z'); if a = 'ABZ' then n := 7; Value := n"),
        "loop": program(small, "while Length(a) < 3 do a := a + 'Z'; Value := Length(a)"),
        "cross": program("var padding: array[255] of byte; "
                         "var a: string[4] = 'XYZ'; var b: string[4];",
                         "b := '' + a + '!'; if b = 'XYZ!' then n := Length(b); Value := n"),
        "full": program("var padding: array[253] of byte; "
                        f"var a: string[255] = '{'A' * 254}';",
                        "a := a + 'Z'; if a[255] = 'Z' then n := Length(a); Value := n"),
        "overflow": program(small, "a := 'X' + a + b; Value := Length(a)"),
        "mid_overflow": program(small, "a := 'X' + a + b + ''; Value := Length(a)"),
        "first_overflow": program("var a: string[2] = 'OK'; var b: string[4] = 'ABCD';",
                                  "a := b + ''; Value := Length(a)"),
        "wrap": program(f"var a: string[255] = '{'A' * 255}';",
                        "a := a + 'Z'; Value := Length(a)"),
        "corrupt": program(small, "a := 'Z' + b + ''; Value := Length(a)"),
        "unused": program(small, "Value := 17", helpers=
                          "function Dead: word; begin a := 'X' + b; Dead := 7 end;"),
        "wrong_type": program(small, "a := b + n; Value := 0"),
        "literal_overflow": program(small, "a := b + 'TOOLONG'; Value := 0"),
        "dangling": program(small, "a := b +; Value := 0"),
        "unclosed": program(small, "a := (a + b; Value := 0"),
        "unexpected_close": program(small, "a := a + b); Value := 0"),
        "too_deep": program(small, "a := " + "(" * 9 + "b + a" + ")" * 9 + "; Value := 0"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("compilation selects the two-page concatenation format",
              "lda magic+2\n+assert_a object_string_concat+1")
        run(259, word=True)
        check("park the edited strings", "jsr park_library")
        run(4, word=True)
        for name, expected in (("narrow", 3), ("aliases", 6), ("empty", 0),
                               ("grouped", 9), ("quoted", 3), ("branches", 7),
                               ("loop", 3), ("cross", 4), ("full", 255), ("unused", 17)):
            build(name)
            if name == "narrow":
                check("small concatenations use one payload page",
                      "lda magic+2\n+assert_a object_string_concat")
            if name == "full":
                check("restore the page-spanning 255-character fixture", "jsr park_library")
            if name == "unused":
                check("dead concatenation adds no provider or ABI requirement", """
                    lda m_imports
                    +assert_a 0
                    lda magic+2
                    cmp #object_string_concat
                    bcc +
                    jmp done
                +
                """)
            run(expected, word=True)
        for name, initializer in (("overflow", "AB"), ("mid_overflow", "AB"), ("first_overflow", "OK"),
                                  ("wrap", "A" * 255), ("corrupt", "AB")):
            build(name)
            if name == "corrupt":
                check("simulate a source header beyond its span", """
                    ldx current_slot
                    txa
                    ora #>array_data_ram
                    sta ptr+1
                    lda #0
                    sta ptr
                    ldy #4
                    lda #7
                    sta (ptr),y
                """)
            if len(initializer) == 255:
                verify_characters = """
                    ldy #1
                -   lda (ptr),y
                    +assert_a 'A'
                    iny
                    bne -
                """
            else:
                verify_characters = f"""
                    ldy #1
                    lda (ptr),y
                    +assert_a '{initializer[0]}'
                    iny
                    lda (ptr),y
                    +assert_a '{initializer[1]}'
                """
            check(f"{name} preserves the destination length and every live byte", f"""
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
                lda #0
                sta ptr
                lda current_slot
                ora #>array_data_ram
                sta ptr+1
                ldy #0
                lda (ptr),y
                +assert_a {len(initializer)}
                {verify_characters}
            """)
        for name, error in (("wrong_type", 2), ("literal_overflow", 3), ("dangling", 2),
                            ("unclosed", 2), ("unexpected_close", 2), ("too_deep", 3)):
            build(name, error)

    unit_workflow(tmp, "string concatenation assignments", fixtures, scenario)


def string_character_workflow(tmp):
    formatter = (ROOT / "examples/chrfmt.pas").read_text()
    fixtures = {
        "basic": ("unit ChBasic; interface function Value: byte; implementation "
                  "var s: string[8]; c: char = 'Z'; function Value: byte; begin s := c; Exit(s[1]) end; end."),
        "indexed": ("unit ChIndex; interface function Value: byte; implementation var src: string[3] = 'XYZ'; "
                    "dst: string[8]; function Value: byte; begin dst := 'a' + src[2] + 'b'; Exit(dst[2]) end; end."),
        "nested": ("unit ChNested; interface function Value: byte; implementation var outer: string[8]; "
                   "inner: string[4]; tail: char = '?'; function Pick: byte; begin inner := 'X' + tail; "
                   "Exit(inner[2]) end; function Value: byte; begin outer := 'AB' + Pick() + tail; "
                   "if outer[1] = 'A' then Exit(outer[4]); Exit(0) end; end."),
        "overflow": ("unit ChSmall; interface function Value: byte; procedure Fail; implementation "
                     "var s: string[1] = 'Z'; c: char = '?'; function Value: byte; begin Exit(s[1]) end; "
                     "procedure Fail; begin s := c + c end; end."),
        "invalid_char": ("unit ChFault; interface function Value: byte; procedure Fail; implementation "
                         "var s: string[1] = 'Z'; function ReadPast: byte; begin Exit(s[3]) end; "
                         "function Value: byte; begin Exit(s[1]) end; "
                         "procedure Fail; begin s := ReadPast() end; end."),
        "word": ("unit ChBasic; interface function Value: byte; implementation "
                 "var s: string[8]; n: word; function Value: byte; begin s := n; Exit(s[1]) end; end."),
        "formatter": formatter,
        "replacement": formatter.replace("'!'", "'?'"),
        "caller": (ROOT / "examples/chrrun.pas").read_text(),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("basic")
        check("a single byte-valued operand selects the character string ABI", """
            lda magic+2
            +assert_a object_string_character
        """)
        run(90)
        build("word", 2)
        run(90)
        build("indexed")
        run(89)
        build("nested")
        run(63)
        for label in ("overflow", "invalid_char"):
            build(label)
            check("failed character evaluation leaves the destination untouched", """
                lda #0
                sta run_arg_bytes
                lda #1
                jsr run_export
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
            """)
            run(90)
        build("formatter")
        build("caller")
        run(0x1234, word=True)
        check("release the formatter and caller", "jsr park_library")
        run(0x1234, word=True)
        build("replacement")
        select(6)
        run(5, word=True)

    unit_workflow(tmp, "byte-valued string operands and nested concatenation", fixtures, scenario)


def nested_string_workspace_workflow(tmp):
    fixtures = {"leaf": unit("Leaf", "90", "Get")}
    levels = [f"Level{i}" for i in range(6)]
    for index, name in enumerate(levels):
        provider = levels[index + 1] if index + 1 < len(levels) else "Leaf"
        fixtures[name] = (
            f"unit {name}; interface function Get: byte; implementation var a,b: string[3]; "
            f"function Deep: byte; begin b := 'X' + {provider}.Get(); Exit(b[1]) end; "
            "function Get: byte; begin a := 'Y' + Deep(); Exit(a[1]) end; end."
        )
    fixtures["extra"] = fixtures[levels[-1]].replace("var a,b:", "var a,b,c:").replace(
        "function Deep:", "function Extra: byte; begin c := 'W' + Leaf.Get(); Exit(c[1]) end; function Deep:"
    ).replace("'X' + Leaf.Get()", "'X' + Extra()")
    fixtures["full"] = (
        "unit MaxText; interface function Value: word; function Last: byte; implementation "
        f"var s: string[255] = '{'A' * 254}'; c: char = 'Z'; "
        "function Value: word; begin s := s + c; Exit(Length(s)) end; "
        "function Last: byte; begin Exit(s[255]) end; end."
    )

    def expect_range_error(check):
        check("report a range error from the string operation", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
        """)

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("leaf")
        for name in reversed(levels):
            build(name)
        run(89)
        build("extra")
        select(len(levels))
        expect_range_error(check)
        build(levels[-1])
        select(len(levels))
        run(89)
        build("full")
        run(255, word=True)
        expect_range_error(check)
        check("the rejected append leaves byte 255 intact", """
            lda #1
            jsr run_export
            bcc +
            jmp done
        +   +assert_a 90
        """)

    unit_workflow(tmp, "nested string scratch limit and maximum byte length", fixtures, scenario,
                  cycle_limit=12_000_000)


def string_reference_concat_workflow(tmp):
    fixtures = {
        "provider": (ROOT / "examples/wrapstr.pas").read_text(),
        "demo": (ROOT / "examples/trywrap.pas").read_text(),
        "overflow": (
            "unit Client; interface function Value: word; implementation "
            "var padding: array[255] of byte; var item: string[5] = 'AB'; "
            "function Value: word; begin Value := WrapStr.Frame(item) end; end."
        ),
        "borrowed_source": (
            "unit WrapStr; interface function Frame(var item: string): word; implementation "
            "var saved: string[24]; function Frame(var item: string): word; "
            "begin saved := item + '!'; Frame := Length(saved) end; end."
        ),
        "short_destination": (
            "unit Client; interface function Value: word; implementation "
            "var item: string[2] = 'AB'; "
            "function Frame(var text: string): word; "
            "begin text := 'ABC' + ''; Frame := Length(text) end; "
            "function Value: word; begin Value := Frame(item) end; end."
        ),
        "full": (
            "unit Client; interface function Value: word; implementation "
            "var padding: array[253] of byte; var item: string[255]; "
            "function Extend(var text: string): word; "
            "begin text := text + 'Z'; Extend := Length(text) end; "
            "function Value: word; begin Value := Extend(item) end; end."
        ),
        "wrong_type": (
            "unit Client; interface function Value: word; implementation "
            "var item: string[8]; num: word; function Frame(var text: string): word; "
            "begin text := 'AB' + num; Frame := Length(text) end; "
            "function Value: word; begin Value := Frame(item) end; end."
        ),
    }

    def expect_range_error(check):
        check("report a capacity error", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
        """)

    def inspect_wrapped_text(check, expected):
        assertions = "\n".join(
            f"lda (ptr),y\n+assert_a '{char}'\niny" for char in expected)
        check("verify the complete header and characters in the caller's arena", f"""
            lda $01
            pha
            and #$fe
            sta $01
            lda #$ff
            sta ptr
            ldx current_slot
            txa
            ora #>array_data_ram
            sta ptr+1
            ldy #0
            lda (ptr),y
            +assert_a {len(expected)}
            sty ptr
            txa
            ora #>array_upper_ram
            sta ptr+1
            {assertions}
            pla
            sta $01
        """)

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        check("reachable borrowed concatenation selects the two-page ABI version",
              "lda magic+2\n+assert_a object_string_reference_concat+1")
        build("demo")
        run(262, word=True)
        inspect_wrapped_text(check, "[AB]AB")
        check("release both owners before appending again", "jsr park_library")
        run(270, word=True)
        inspect_wrapped_text(check, "[[AB]AB][AB]AB")
        build("overflow")
        expect_range_error(check)
        inspect_wrapped_text(check, "AB")
        build("borrowed_source")
        check("an owned destination with a borrowed source selects the new ABI",
              "lda magic+2\n+assert_a object_string_reference_concat")
        select(1)
        run(271, word=True)
        inspect_wrapped_text(check, "[[AB]AB][AB]AB")
        build("short_destination")
        expect_range_error(check)
        check("a rejected first segment leaves the caller's short string intact", """
            lda #0
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            lda $01
            pha
            and #$fe
            sta $01
            ldy #0
            lda (ptr),y
            +assert_a 2
            iny
            lda (ptr),y
            +assert_a 'A'
            iny
            lda (ptr),y
            +assert_a 'B'
            pla
            sta $01
        """)
        build("full")
        check("set the live length to 254 bytes with the header near a page boundary", """
            lda #$fd
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            lda $01
            pha
            and #$fe
            sta $01
            ldy #0
            lda #254
            sta (ptr),y
            pla
            sta $01
        """)
        run(255, word=True)
        expect_range_error(check)
        check("the full aliased string retains its length and last character", """
            lda $01
            pha
            and #$fe
            sta $01
            lda #$fd
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            ldy #0
            lda (ptr),y
            +assert_a 255
            lda #$fc
            sta ptr
            lda current_slot
            ora #>array_upper_ram
            sta ptr+1
            lda (ptr),y
            +assert_a 'Z'
            pla
            sta $01
        """)
        build("wrong_type", 2)

    unit_workflow(tmp, "borrowed string concatenation and atomic capacity checks", fixtures, scenario)


def pointer_argument_workflow(tmp):
    fixtures = {name: (ROOT / f"examples/{name}.pas").read_text()
                for name in ("ptrsink", "ptrrelay", "ptrarg")}
    fixtures.update({
        "byte": "unit PtrByte; interface function Value: byte; implementation "
                "var n: byte = 42; function Value: byte; begin Value := PtrSink.ReadB(@n) end; end.",
        "span": (ROOT / "examples/pageinit.pas").read_text().replace("unit PageInit;", "unit PtrSpan;")
                .replace("cells[0] := cells[0] + step;", "PtrRelay.Pass(512, @cells[0]);"),
        "nil": "unit PtrNil; interface function Value: byte; implementation "
               "function Value: byte; begin Value := PtrSink.ReadB(nil) end; end.",
        "checked_nil": "unit PtrNil; interface function Value: byte; implementation "
                       "function Value: byte; begin Value := PtrSink.ReadOr(nil) end; end.",
        "wrong_width": "unit BadPtr; interface function Value: byte; implementation "
                       "var n: word; function Value: byte; begin Value := PtrSink.ReadB(@n) end; end.",
        "bad_alias": "unit BadPtr; interface function Value: word; implementation var n: byte; "
                     "procedure SetIt(a, b: word; p: ^byte); external PtrSink.Put; "
                     "function Value: word; begin SetIt(1, 2, @n); Value := 0 end; end.",
        "escape": "unit Escape; interface procedure Save(p: ^word); implementation "
                  "var saved: ^word; procedure Save(p: ^word); begin saved := p end; end.",
        "grouped": "unit BadPtr; interface procedure Save(a, p: ^word); implementation end.",
        "two": "unit BadPtr; interface procedure Save(a: ^byte; p: ^word); implementation end.",
        "mixed": "unit BadPtr; interface procedure Save(p: ^word); implementation "
                 "var q: ^word; var n: word; procedure Save(p: ^word); begin if p = q then n := 0 end; end.",
        "bad_sink": fixtures["ptrsink"].replace("function ReadB(p: ^byte)", "function ReadB(p: ^word)")
                    .replace("ReadB := p^", "ReadB := 9"),
        "guard_sink": fixtures["ptrsink"].replace("if nil = p then sample := 7\n  else sample := p^;",
                    "if (p <> nil) and (p^ = 42) then sample := 42 else sample := 7;"),
        "wide_sink": fixtures["ptrsink"].replace("  ReadB := p^",
                     "  sample := sample + 1;\n" * 8 + "  ReadB := p^"),
        "guard_byte": "unit PtrByte; interface function Value: byte; implementation var n: byte = 42; "
                      "function Value: byte; begin Value := PtrSink.ReadOr(@n) end; end.",
        "replace_relay": fixtures["ptrrelay"].replace(
            "implementation", "implementation\nprocedure Save(a, b: word; p: ^word); external PtrSink.Put;")
            .replace("PtrSink.Put(n, 2, p)", "Save(n, 3, p)"),
    })

    def scenario(check, build, run, select, banked=False):
        if banked:
            readyos_compiler_bank_fixture(check)
        check("initialize", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        build("ptrsink")
        check("publish typed byte and word pointer signatures", """
            lda magic+2
            +assert_a object_pointer_argument
            lda exports+8
            +assert_a type_byte|4|signature_pointer
            lda exports+18
            +assert_a type_procedure|12|signature_pointer|signature_pointer_word
            lda #2
            sta run_arg_bytes
            lda #0
            jsr run_export
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_arguments
        """)
        for name in ("ptrrelay", "ptrarg"):
            build(name)
        run(259, word=True)
        build("bad_sink", 4)
        build("bad_alias", 4)
        build("replace_relay")
        select(2)
        check("release the entire caller and provider chain", "jsr park_library")
        run(260, word=True)
        build("byte")
        run(42)
        build("span")
        run(515, word=True)
        build("nil")
        check("nil is passed through and rejects dereference", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_pointer_range
        """)
        build("checked_nil")
        run(7)
        build("guard_sink")
        select(5)
        run(7)
        build("guard_byte")
        run(42)
        for name in ("wrong_width", "escape", "grouped", "two", "mixed"):
            build(name, 2)
        build("wide_sink")
        check("replace the compact pointer provider with a two-page object", """
            lda magic+2
            +assert_a object_pointer_argument+1
            jsr park_library
        """)
        select(2)
        run(260, word=True)

    unit_workflow(tmp, "typed pointer arguments across three DLLs", fixtures, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "ReadyOS fallback typed pointer arguments", fixtures, scenario,
                  image=hosted, cycle_limit=18_000_000)
    unit_workflow(tmp, "ReadyOS backed typed pointer arguments", fixtures,
                  lambda *calls: scenario(*calls, banked=True), image=hosted, reu_kib=256)


def typed_pointer_workflow(tmp):
    def unit(declarations, statements, *, kind="word", helpers=""):
        name = "BytePtr" if kind == "byte" else "PtrRead"
        return (
            f"unit {name}; interface function Value: {kind}; implementation "
            f"{declarations} {helpers} function Value: {kind}; begin {statements} end; end."
        )

    fixtures = {
        "demo": (ROOT / "examples/ptrread.pas").read_text(),
        "initial": unit("var target: word = $cafe; p: ^word;",
                        "p := @target; Value := p^"),
        "byte": unit("var target: char = 'A'; p: ^byte;", "p := @target; Value := p^",
                     kind="byte"),
        "nil": unit("var p: ^word = nil;", "Value := p^"),
        "cleared": unit("var target: word = 2; p: ^word;",
                        "p := @target; p := nil; Value := p^"),
        "first_width": unit("var target: byte = 48; p: ^byte; n: byte;",
                            "p := @target; if 48 = p^ then n := 7; Value := n", kind="byte"),
        "mismatch": unit("var target: byte; p: ^word;", "p := @target; Value := 0"),
        "copy_type": unit("var p: ^word; q: ^byte;", "p := q; Value := 0"),
        "address_far": unit("var target: reu word; p: ^word;", "p := @target; Value := 0"),
        "address_parameter": unit("var target: word; p: ^word;", "Value := Bad(7)",
                                  helpers="function Bad(target: word): word; "
                                          "begin p := @target; Bad := 1 end;"),
        "address_pointer": unit("var p, q: ^word;", "p := @q; Value := 0"),
        "numeric": unit("var p: ^word;", "Value := p"),
        "initializer": unit("var p: ^word = 7;", "Value := 0"),
        "far": unit("var p: reu ^word;", "Value := 0"),
        "public": ("unit PtrRead; interface var p: ^word; function Value: word; "
                   "implementation function Value: word; begin Value := 0 end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("reachable pointer loads select the new object version", """
            lda magic+2
            +assert_a object_typed_pointer
        """)
        run(0x1235, word=True)
        check("release code with the copied pointer still stored", "jsr park_library")
        run(0x1236, word=True)
        build("mismatch", 2)
        run(0x1237, word=True)
        build("initial")
        run(0xcafe, word=True)
        build("byte")
        run(ord("A"))
        build("first_width")
        run(7)
        for name in ("nil", "cleared"):
            build(name)
            check(f"{name} dereference fails with the pointer error", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_pointer_range
            """)
        for name in ("copy_type", "address_far", "address_parameter", "address_pointer",
                     "numeric", "initializer", "far", "public"):
            build(name, 2)

    unit_workflow(tmp, "typed near scalar pointer reads", fixtures, scenario)


def typed_pointer_write_workflow(tmp):
    def unit(name, declarations, body, *, kind="word", helper=""):
        return (
            f"unit {name}; interface function Value: {kind}; implementation "
            f"{declarations} {helper} function Value: {kind}; begin {body} end; end."
        )

    word_state = "var target: word = $cafe; p, q: ^word;"
    byte_state = "var target: byte = 3; p: ^byte;"
    fixtures = {
        "demo": (ROOT / "examples/ptrput.pas").read_text(),
        "nested": unit("PtrPut", word_state, "p := @target; p^ := Add(p^); Value := target",
                       helper="function Add(n: word): word; begin Add := n+1 end;"),
        "nil_target": unit("PtrPut", word_state, "p^ := 0; Value := target"),
        "nil_rhs": unit("PtrPut", word_state, "q := @target; q^ := p^; Value := target"),
        "byte": unit("BytePut", byte_state, "p := @target; p^ := p^ + 1; Value := target",
                     kind="byte"),
        "byte_overflow": unit("BytePut", byte_state, "p := @target; p^ := 256; Value := target",
                              kind="byte"),
        "plain_target": unit("PtrPut", word_state, "target^ := 0; Value := target"),
        "wide": unit("PtrPut", word_state,
                     "p := @target; " + "; ".join(["p^ := 3"] * 7) + "; Value := target"),
    }

    def expect_unchanged(check):
        check("a nil pointer reports the error and preserves the target word", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_pointer_range
            lda near_vars
            +assert_a $fe
            lda near_vars+1
            +assert_a $ca
        """)

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("reachable stores select the one-page write ABI",
              "lda magic+2\n+assert_a object_pointer_write")
        run(0x1336, word=True)
        check("release before the stored alias is used again", "jsr park_library")
        run(0x1438, word=True)
        build("nested")
        run(0xcaff, word=True)
        for name in ("nil_target", "nil_rhs"):
            build(name)
            expect_unchanged(check)
        build("byte")
        check("set the unused high byte of the byte target", """
            ldx current_slot
            ldy variable_offsets,x
            lda #$a5
            sta near_vars+1,y
        """)
        run(4)
        check("a byte store leaves the adjacent byte intact", """
            ldx current_slot
            ldy variable_offsets,x
            lda near_vars+1,y
            +assert_a $a5
        """)
        build("byte_overflow", 3)
        build("plain_target", 2)
        build("wide")
        check("the wide object stores and restores with write version 62",
              "lda magic+2\n+assert_a object_pointer_write+1\njsr park_library")
        run(3, word=True)

    unit_workflow(tmp, "typed near scalar pointer writes", fixtures, scenario)


def typed_pointer_compare_workflow(tmp):
    word_state = "var a, b: word; var p, q: ^word; var score: word;"

    def unit(body, *, declarations=word_state, helper=""):
        return ("unit PtrCheck; interface function Value: word; implementation "
                f"{declarations} {helper} function Value: word; begin {body} end; end.")

    fixtures = {
        "demo": (ROOT / "examples/ptrcheck.pas").read_text(),
        "identity": unit("p := @a; q := @b; if p <> q then score := 1; "
                         "q := p; if p = q then score := score + 2; "
                         "if @a = @b then score := 99; if nil = nil then score := score + 4; "
                         "Value := score"),
        "guards": unit("if (p <> nil) and (p^ = 0) then score := 99; "
                       "if (nil = p) or (p^ = 0) then score := 7; Value := score"),
        "loop": unit("while p = nil do p := @a; repeat q := p until p = q; "
                     "if not (p = nil) then score := 8; Value := score"),
        "byte": unit("p := @a; if (p^ = 5) and (p = @a) then score := 9; Value := score",
                     declarations="var a: byte = 5; p: ^byte; score: word;"),
        "shadow": unit("Value := Check(6)",
                       helper="function Check(p: word): word; begin "
                              "if p = 6 then score := 10; Check := score end;"),
        "scalar_nil": unit("if nil = 5 then score := 11; Value := score",
                           declarations="var nil: word = 5; score: word;"),
        "constant_nil": unit("if nil = 6 then score := 12; Value := score",
                             declarations="const nil = 6; var score: word;"),
        "mismatch": unit("if p = q then score := 8; Value := score",
                         declarations="var p: ^word; q: ^byte; score: word;"),
        "address_type": unit("if p = @b then score := 8; Value := score",
                             declarations="var p: ^word; b: byte; score: word;"),
        "numeric": unit("if p = 0 then score := 8; Value := score"),
        "reverse_numeric": unit("if 0 = p then score := 8; Value := score"),
        "ordering": unit("if p < q then score := 8; Value := score"),
        "arithmetic": unit("if p + 1 = q then score := 8; Value := score"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        run(0x1235, word=True)
        check("release with a non-nil pointer still stored", "jsr park_library")
        run(0x1236, word=True)
        for name, result in (("identity", 7), ("guards", 7), ("loop", 8),
                             ("byte", 9), ("shadow", 10), ("scalar_nil", 11),
                             ("constant_nil", 12)):
            build(name)
            if name == "identity":
                check("equality uses existing word comparisons without a provider import", """
                    lda m_imports
                    +assert_a 0
                    lda magic+2
                    cmp #object_typed_pointer
                    bcc +
                    jmp done
                +
                """)
            run(result, word=True)
        for name in ("mismatch", "address_type", "numeric", "reverse_numeric", "ordering",
                     "arithmetic"):
            build(name, 2)
        run(12, word=True)

    unit_workflow(tmp, "typed pointer equality and nil guards", fixtures, scenario)


def pointer_alias_workflow(tmp):
    sample = (ROOT / "examples/ptralias.pas").read_text()
    fixtures = {
        "sample": sample,
        "inline": (sample.replace("type Count = integer;\n     CountPtr = ^Count;", "type Count = integer;")
                   .replace("type Link = CountPtr;\n", "").replace("first, other: Link", "first, other: ^Count")),
        "caller": unit("Caller", "PtrAlias.Value()").replace(": byte", ": word"),
        "wrong_width": sample.replace("CountPtr = ^Count", "CountPtr = ^char"),
        "reu_pointer": sample.replace("first, other: Link", "first, other: reu Link"),
        "public_pointer": sample.replace("function Value: word;\nimplementation",
                                         "var exposed: CountPtr;\nfunction Value: word;\nimplementation", 1),
        "numeric_constant": sample.replace("var target: Count = $1234;",
                                           "const wrong: Link = 1; var target: Count = $1234;"),
        "pointer_element": sample.replace("var target: Count = $1234;",
                                          "var wrong: array[2] of Link; var target: Count = $1234;"),
        "byte": ("unit BytePtr; interface function Value: byte; implementation "
                 "type Glyph = char; GlyphPtr = ^Glyph; var data: array[4..5] of Glyph = ('A','B'); "
                 "var p: GlyphPtr; function Value: byte; begin p := @data[5]; "
                 "if p^ = 'B' then p^ := 'C'; Value := p^ end; end."),
    }

    def scenario(check, build, run, select, *, compiler_bank=False):
        if compiler_bank:
            readyos_compiler_bank_fixture(check)
        check("initialize the session", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        if compiler_bank:
            check("ReadyOS allocated the extra bank", "lda parser_helpers_bank\n+assert_a 2")
        build("sample")
        run(0x1235, word=True)
        build("caller")
        check("release code with pointers still live", "jsr park_library")
        run(0x1236, word=True)
        for name in ("wrong_width", "reu_pointer", "public_pointer", "numeric_constant", "pointer_element"):
            build(name, 2)
        run(0x1237, word=True)
        build("inline")
        select(1)
        run(0x1235, word=True)
        build("byte")
        run(ord('C'))

    unit_workflow(tmp, "named pointer types", fixtures, scenario)
    hosted = ROOT / "build/runtimepascal-readyos.prg"
    unit_workflow(tmp, "ReadyOS fallback named pointer types", fixtures, scenario,
                  image=hosted, cycle_limit=9_000_000)
    unit_workflow(tmp, "ReadyOS backed named pointer types", fixtures,
                  lambda check, build, run, select: scenario(check, build, run, select, compiler_bank=True),
                  image=hosted, reu_kib=256, cycle_limit=9_000_000)


def array_element_pointer_workflow(tmp):
    def unit(declarations, statements, helpers="", *, kind="word"):
        name = "ByteArr" if kind == "byte" else "PtrArray"
        return (f"unit {name}; interface function Value: {kind}; implementation "
                f"{declarations} {helpers} function Value: {kind}; begin {statements} end; end.")

    words = "var a: array[4..6] of word = (10,20,30); var p, q: ^word;"
    fixtures = {
        "demo": (ROOT / "examples/ptrarray.pas").read_text(),
        "byte": unit("var a: array[2] of byte = (3,5); var p: ^byte;",
                     "p := @a[0]; p^ := 42; if p = @a[1] then p^ := 0; Value := a[0]", kind="byte"),
        "identity": unit(words + " var scalar, n, score: word;",
                         "n := 5; q := @scalar; p := @a[n]; n := 4; "
                         "if p <> q then if @a[5] = p then score := p^; Value := score"),
        "nested": unit(words + " var indices: array[1] of byte = (4);",
                       "p := @a[Pick(indices[0])]; Value := p^",
                       "function Pick(i: word): word; begin Pick := i + 1 end;"),
        "retarget": unit(words, "p := @a[4]; p^ := Retarget(); Value := a[4]",
                         "function Retarget: word; begin p := @a[6]; Retarget := 11 end;"),
        "upper": unit("var a: array[512] of byte; var p: ^byte;",
                      "p := @a[511]; p^ := 83; Value := p^", kind="byte"),
        "below": unit(words, "p := @a[3]; Value := p^"),
        "above": unit(words, "p := @a[7]; Value := p^"),
        "write_error": unit(words, "p := @a[4]; q := @a[5]; p^ := a[7]; Value := q^"),
        "mismatch": unit("var a: array[4..6] of byte; var p: ^word;",
                         "p := @a[4]; Value := 0"),
        "whole_array": unit(words, "p := @a; Value := 0"),
        "string": unit("var a: string[8] = 'A'; var p: ^byte;", "p := @a[1]; Value := 0"),
        "wide": unit(words, "p := @a[6]; " + "; ".join(["p^ := 41"] * 7) + "; Value := p^"),
        "dead": unit(words, "Value := 3",
                     "function Unused: word; begin p := @a[5]; Unused := p^ end;"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        check("small address-taking objects use version 63",
              "lda magic+2\n+assert_a object_array_pointer")
        run(0x1235, word=True)
        check("park the DLL with a stored cross-page pointer", "jsr park_library")
        run(0x1236, word=True)
        for name, result in (("byte", 42), ("identity", 20), ("nested", 20),
                             ("retarget", 11), ("upper", 83)):
            build(name)
            run(result, word=name not in ("byte", "upper"))
        for name in ("below", "above", "write_error"):
            build(name)
            check(f"{name} raises the array error", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
            """)
        check("a failed right operand leaves the target element intact", """
            ldy current_slot
            tya
            ora #>array_data_ram
            sta ptr+1
            lda #0
            sta ptr
            tay
            lda (ptr),y
            +assert_a 10
        """)
        for name in ("mismatch", "whole_array", "string"):
            build(name, 2)
        build("wide")
        check("two-page address-taking objects use version 64 after parking",
              "lda magic+2\n+assert_a object_array_pointer+1\njsr park_library")
        run(41, word=True)
        build("dead")
        check("unused address-taking routines add no Array dependency",
              "lda m_imports\n+assert_a 0")
        run(3, word=True)

    unit_workflow(tmp, "typed pointers to fixed array elements", fixtures, scenario)


def record_field_pointer_workflow(tmp):
    records = ("type Point = record key: word; shade: byte end; Alias = Point; "
               "var first, second: Alias; var p: ^word; var q: ^byte; var score: word;")

    def program(body, helpers=""):
        return ("unit PtrField; interface function Read: word; implementation "
                f"{records} {helpers} function Read: word; begin {body} end; end.")

    fixtures = {
        "demo": (ROOT / "examples/ptrfield.pas").read_text(),
        "other": (ROOT / "examples/a.pas").read_text(),
        "identity": program(
            "score := 0; if @first.key <> @second.key then score := 7; "
            "if @first.shade = @first.shade then score := score + 256; Read := score"),
        "byte_read": program(
            "q := @first.shade; q^ := 42; score := 0; if q^ = 42 then score := 1; Read := score"),
        "byte_as_word": program("p := @first.shade; Read := 0"),
        "word_as_byte": program("q := @first.key; Read := 0"),
        "mixed_comparison": program("if @first.key = @first.shade then score := 1; Read := score"),
        "missing_field": program("p := @first.absent; Read := 0"),
        "whole_record": program("p := @first; Read := 0"),
        "nonlocal": program("p := @A.Value; Read := 0"),
        "dead": program("Read := 8", "procedure Unused; begin p := @first.key end;"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("demo")
        run(0x100, word=True)
        check("word and byte writes use the same record across arena pages", """
            lda array_data_ram+$ff
            +assert_a 0
            lda array_upper_ram
            +assert_a 1
            lda array_upper_ram+1
            +assert_a 7
            jsr park_library
        """)
        build("other")
        select(0)
        run(0x200, word=True)
        build("identity")
        run(0x107, word=True)
        build("byte_read")
        run(1, word=True)
        for name in ("byte_as_word", "word_as_byte", "mixed_comparison", "missing_field",
                     "whole_record", "nonlocal"):
            build(name, 2)
        run(1, word=True)
        build("dead")
        check("unused field captures add no Array dependency", """
            lda m_imports
            ora module_providers
            +assert_a 0
        """)
        run(8, word=True)

    unit_workflow(tmp, "typed pointers to private record fields", fixtures, scenario)


def string_reference_workflow(tmp):
    def client(declarations, value, *, helpers=""):
        return ("unit UseStr; interface function Value: word; implementation "
                f"{declarations} {helpers} function Value: word; begin Value := {value} end; end.")

    provider = (ROOT / "examples/strops.pas").read_text()
    caller = (ROOT / "examples/usestr.pas").read_text()
    bounds = ("unit Bounds; interface function Probe(var text: string): word; "
              "function Write0(var text: string): word; implementation "
              "function Probe(var text: string): word; begin if text[1] = 'X' then text[1] := 'Y'; "
              "Probe := Length(text) end; "
              "function Write0(var text: string): word; begin text[0] := 'X'; "
              "Write0 := Length(text) end; end.")
    fixtures = {
        "provider": provider,
        "caller": caller,
        "replacement": provider.replace("'Z'", "'X'"),
        "incompatible": ("unit StrOps; interface function Paint(code: word; var text: array of byte): word; "
                         "implementation function Paint(code: word; var text: array of byte): word; "
                         "begin Paint := 9 end; end."),
        "relay": ("unit Relay; interface function Pass(var text: string): word; implementation "
                  "function Pass(var text: string): word; begin Pass := StrOps.Paint(1, text) end; end."),
        "forwarded": ("unit UseStr; interface function Value: word; implementation "
                      "var item: string[8] = 'AB'; var score: word; "
                      "function Value: word; begin score := Relay.Pass(item); "
                      "if item[2] = 'X' then score := score + 256; Value := score end; end."),
        "empty": client("var item: string[2];", "StrOps.Paint(1, item)"),
        "upper": client("var padding: array[256] of byte; var item: string[8] = 'AB';",
                        "StrOps.Paint(1, item)"),
        "local": client("var item: string[2] = 'AB';", "Inspect(item)", helpers=
                        "function Inspect(var text: string): word; begin Inspect := Length(text) end;"),
        "full": client(f"var item: string[255] = '{'A' * 255}';", "StrOps.Paint(1, item)"),
        "bounds": bounds,
        "past_length": client("var item: string[8];", "Bounds.Probe(item)"),
        "index_zero": client("var item: string[8] = 'AB';", "Bounds.Write0(item)"),
        "wrong_array": client("var item: array[8] of byte;", "StrOps.Paint(1, item)"),
        "wrong_literal": client("", "StrOps.Paint(1, 'AB')"),
        "wrong_forward": client("var item: array[8] of byte;", "Pass(item)", helpers=
                                "function Pass(var text: array of byte): word; "
                                "begin Pass := StrOps.Paint(1, text) end;"),
        "bad_length": client("var item: array[8] of byte;", "Pass(item)", helpers=
                             "function Pass(var text: array of byte): word; begin Pass := Length(text) end;"),
        "shadowed_assignment": client("var text: string[8];", "Pass(1)", helpers=
                                      "function Pass(text: word): word; "
                                      "begin text := 'AB'; Pass := 0 end;"),
        "assign_parameter": client("var text: string[8];", "Pass(text) + Length(text)", helpers=
                                      "function Pass(var text: string): word; "
                                      "begin text := 'AB'; Pass := 0 end;"),
    }
    # The failed identifier itself crosses a source page.
    incorrect_call = fixtures["wrong_array"]
    operand = incorrect_call.index("item)")
    fixtures["wrong_array"] = incorrect_call[:operand].ljust(0x1fe) + incorrect_call[operand:]

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        check("version and full signature distinguish strings from arrays", """
            lda magic+2
            cmp #object_string_reference
            bcs +
            jmp done
        +   lda exports+8
            +assert_a signature_array|signature_string|12|type_word
            ora #signature_array_word
            sta exports+8
            jsr validate_object
            bcs +
            jmp done
        +
        """)
        build("caller")
        run(258, word=True)
        check("release caller and provider after the write", "jsr park_library")
        run(2, word=True)
        build("incompatible", 4)
        export_source = fixtures["incompatible"].index("function Paint")
        check("signature change points to the public declaration", f"""
            lda link_error_reason
            +assert_a export_signature_changed
            lda error_at
            +assert_a <{export_source}
            lda error_at+1
            +assert_a >{export_source}
        """)
        run(2, word=True)
        build("replacement")
        select(1)
        run(2, word=True)
        build("relay")
        build("forwarded")
        run(258, word=True)
        check("restore a three-DLL reference chain", "jsr park_library")
        run(2, word=True)
        build("empty")
        run(0, word=True)
        build("upper")
        run(2, word=True)
        build("local")
        check("a reachable private reference also selects the new ABI", """
            lda magic+2
            +assert_a object_string_reference
        """)
        run(2, word=True)
        build("full")
        check("a full initialized string uses version 52", "lda magic+2\n+assert_a object_string_reference+1")
        run(255, word=True)
        build("assign_parameter")
        check("whole assignment through a reference selects version 53 or later", """
            lda magic+2
            cmp #object_string_reference_copy
            bcs +
            jmp done
        +
        """)
        run(2, word=True)
        build("bounds")
        for name in ("past_length", "index_zero"):
            build(name)
            check("reject an index outside the live string", """
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a err_array_range
            """)
        check("a rejected index-zero store leaves the caller's header and text intact", """
            lda #0
            sta ptr
            lda current_slot
            ora #>array_data_ram
            sta ptr+1
            ldy #0
            lda (ptr),y
            +assert_a 2
            iny
            lda (ptr),y
            +assert_a 'A'
            iny
            lda (ptr),y
            +assert_a 'B'
        """)
        for name, spelling in (("wrong_array", "item)"), ("wrong_literal", "'AB')"),
                               ("wrong_forward", "text)"), ("bad_length", "text)"),
                               ("shadowed_assignment", "text :=")):
            build(name, 2)
            operand = fixtures[name].index(spelling)
            check(f"{name} points to the start of the invalid operand", f"""
                lda error_at
                +assert_a <{operand}
                lda error_at+1
                +assert_a >{operand}
                lda source_error_offset
                +assert_a <{operand}
                lda source_error_offset+1
                +assert_a >{operand}
                lda source_diagnostic
                +assert_a 1
            """)

    unit_workflow(tmp, "cross-DLL string references", fixtures, scenario)


def string_reference_copy_workflow(tmp):
    provider = (
        "unit Mailbox; interface function Swap(outbox: word; var item: string): word; "
        "implementation var padding: array[253] of byte; var saved: string[12] = 'INIT'; "
        "function Swap(outbox: word; var item: string): word; begin "
        "if outbox = 0 then saved := (item) else item := saved; Swap := Length(saved) end; end."
    )

    def caller(capacity, initializer, statements):
        return (
            "unit Client; interface function Value: word; implementation "
            f"var padding: array[255] of byte; var item: string[{capacity}] = '{initializer}'; "
            f"var score: word; function Value: word; begin {statements} end; end."
        )

    fixtures = {
        "provider": provider,
        "store": caller(8, "ABCDE", "Value := Mailbox.Swap(0, item)"),
        "fetch": caller(8, "Q", "score := Mailbox.Swap(1, item); "
                        "if item[1] = 'A' then score := score + 256; "
                        "if item[5] = 'E' then score := score + 256; Value := score"),
        "overflow": caller(3, "XYZ", "Value := Mailbox.Swap(1, item)"),
        "empty": caller(8, "", "Value := Mailbox.Swap(0, item)"),
        "self": ("unit Client; interface function Value: word; implementation "
                 "var item: string[255] = '" + "X" * 255 + "'; "
                 "function Copy(var text: string): word; begin text := text; "
                 "Copy := Length(text) end; "
                 "function Value: word; begin Value := Copy(item) end; end."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        build("store")
        run(5, word=True)
        build("fetch")
        check("park both modules after storing into the provider", "jsr park_library")
        run(517, word=True)
        build("overflow")
        check("borrowed destination overflow preserves the original header and bytes", """
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_array_range
            lda current_slot
            ora #>array_data_ram
            sta .header+2
            lda current_slot
            ora #>array_upper_ram
            sta .first+2
            sta .last+2
            lda $01
            pha
            and #$fe
            sta $01
        .header:
            lda $ffff
            +assert_a 3
        .first:
            lda $ff00
            +assert_a 'X'
        .last:
            lda $ff02
            +assert_a 'Z'
            pla
            sta $01
        """)
        build("empty")
        run(0, word=True)
        build("overflow")
        run(0, word=True)
        build("self")
        run(255, word=True)

    unit_workflow(tmp, "owned and borrowed whole-string assignment", fixtures, scenario)


def compiler_cache_workflow(tmp):
    packed = PRG.read_bytes()
    symbols = {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", PRG.with_suffix(".sym").read_text())}
    origin = int.from_bytes(packed[:2], "little") - 2
    phase = symbols["phase_parse"]

    def descriptor(field):
        return (packed[symbols[f"overlay_{field}_lo"] + phase - origin] +
                256 * packed[symbols[f"overlay_{field}_hi"] + phase - origin])

    length = descriptor("sizes")
    assert descriptor("staging") + length == symbols["parse_packed_end"]
    last = packed[symbols["boot_stream"] - origin + descriptor("offsets") + length - 1]

    def scenario(check, build, run, select):
        check("cold expansion preserves zero page and caches both raw compiler images", f"""
            jsr runtime_init
            bcc +
            jmp done
        +   ldx #3
        -   txa
            sta ptr,x
            dex
            bpl -
            lda unpack_block
            +assert_a $a0
            lda #$5a
            sta parse_packed_end-1
            sta array_initial_upper
            lda #phase_parse
            jsr overlay_load
            lda parse_packed_end-1
            +assert_a {last}
            lda array_initial_upper
            +assert_a $5a
            lda parse_cached
            +assert_a 1
            lda active_overlay
            +assert_a phase_parse
            lda emit_cached
            +assert_a 0
            lda #phase_emit
            jsr overlay_load
            lda emit_cached
            +assert_a 1
            ldx #3
        -   txa
            cmp ptr,x
            beq +
            jmp done
        +   dex
            bpl -
        """)
        check("warm Edit, Parse, and Emit skip packed staging", """
            lda edit_cached
            +assert_a 1
            lda #phase_edit
            jsr overlay_load
            lda insert_byte
            +assert_a $4c
            lda insert_byte+1
            +assert_a <edit_insert_borrowed
            lda insert_byte+2
            +assert_a >edit_insert_borrowed
            lda delete_byte
            +assert_a $4c
            lda delete_byte+1
            +assert_a <edit_delete_borrowed
            lda delete_byte+2
            +assert_a >edit_delete_borrowed
            lda #phase_run
            jsr overlay_load
            lda #$5a
            sta edit_packed_end-1
            sta emit_packed_end-1
            lda #phase_edit
            jsr overlay_load
            lda edit_packed_end-1
            +assert_a $5a
            lda emit_packed_end-1
            +assert_a $5a
            lda dma_reu+1
            +assert_a >edit_cache_reu
            lda dma_len
            +assert_a <editor_cached_size
            lda dma_len+1
            +assert_a >editor_cached_size
            lda #$5a
            sta emit_packed_end-1
            sta parse_packed_end-1
            sta parse_scanner_ram
            sta parse_lookup_ram
            lda #phase_parse
            jsr overlay_load
            lda parse_packed_end-1
            +assert_a $5a
            lda parse_scanner_ram
            +assert_a $ac                 ; peek starts by loading the source index into Y
            lda parse_lookup_ram
            +assert_a $20
            lda active_overlay
            +assert_a phase_parse
            lda #$5a
            sta emit_packed_end-1
            lda #phase_emit
            jsr overlay_load
            lda emit_packed_end-1
            +assert_a $5a
            lda dma_reu
            +assert_a <emit_cache_reu
            lda dma_reu+1
            +assert_a >emit_cache_reu
            lda dma_len
            +assert_a <emitter_size
            lda dma_len+1
            +assert_a >emitter_size
        """)
        check("warm Disk fetches its raw image and skips packed staging", """
            lda #phase_disk
            jsr overlay_load
            lda disk_cached
            +assert_a 1
            lda #phase_edit
            jsr overlay_load
            lda #$5a
            sta emit_packed_end-1
            lda #phase_disk
            jsr overlay_load
            lda emit_packed_end-1
            +assert_a $5a
            lda dma_reu+1
            +assert_a >disk_cache_reu
            lda dma_len
            +assert_a <disk_size
            lda dma_len+1
            +assert_a >disk_size
        """)
        build("flow")
        run(12, word=True)
        check("standalone restart can retain the immutable cache", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda emit_cached
            +assert_a 1
            lda edit_cached
            +assert_a 1
            lda parse_cached
            +assert_a 1
            lda disk_cached
            +assert_a 1
        """)
        build("flow")
        run(12, word=True)

    fixtures = {"flow": (ROOT / "examples/flow.pas").read_text()}
    unit_workflow(tmp, "packed editor, compiler and disk phases with raw caches", fixtures, scenario)


def term_source_pages_workflow(tmp):
    declaration = "unit Diag; interface function Value: word; implementation "
    result = "function Value: word; begin Value := "
    prefix = {
        "constant": declaration + "const Invalid = 5 div ",
        "signature": declaration + "function Pick(n: word): word; begin Pick := n end; " + result,
        "import": declaration + result,
    }
    suffix = {
        "constant": "0; ",
        "signature": "Pick() end; end.",
        "import": "Missing.Read() end; end.",
    }
    locations = {"constant": 0x705, "signature": 0x601, "import": 0x6fe}
    fixtures = {name: prefix[name].ljust(offset) + suffix[name] for name, offset in locations.items()}

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name, error in (("constant", 16), ("signature", 2), ("import", 4)):
            build(name, error)
            offset = locations[name]
            check(f"{name} identifies its source text beyond the first page", f"""
                lda error_at
                +assert_a <{offset}
                lda error_at+1
                +assert_a >{offset}
            """)

    unit_workflow(tmp, "packed term source positions", fixtures, scenario)


def call_key_capacity_workflow(tmp):
    def caller(dead_calls):
        dead = " + ".join(f"DeadUnit.D_{index:02d}Xy11()" for index in range(dead_calls))
        return ("unit Caller; interface function Value: word; implementation "
                f"function Dead: word; begin Dead := {dead} end; "
                "function Value: word; begin Value := K_09MxZ7.Q_09Z7yX() end; end.")

    provider = ("unit K_09MxZ7; interface function Q_09Z7yX: word; implementation "
                "function Q_09Z7yX: word; begin Q_09Z7yX := 425 end; end.")
    fixtures = {
        "provider": provider,
        "replacement": provider.replace("425", "426"),
        "full": caller(79),
        "overflow": caller(137).replace("DeadUnit.", "D."),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("provider")
        build("full")
        check("all eighty packed keys fit and only the last is imported", """
            lda call_write+1
            +assert_a <compiler_key_ram
            lda call_write+2
            +assert_a >compiler_key_ram
            lda m_imports
            +assert_a 1
        """)
        run(425, word=True)
        build("overflow", 3)
        run(425, word=True)
        build("replacement")
        select(1)
        check("release both DLLs before rebinding the full-width name", "jsr park_library")
        run(426, word=True)

    unit_workflow(tmp, "packed call-key capacity", fixtures, scenario)


def statement_capacity_source(overflow=False):
    # Each loop has a predicate and a back edge in addition to its jumps.
    if overflow:
        return ("unit Bound; interface procedure Run; implementation procedure Run; begin "
                + "Exit;" * 161 + " end; end.")
    spare = "while 1 = 1 do begin " + "; ".join(["break"] * 41) + " end"
    first = "while 1 = 1 do begin " + "; ".join(["break"] * 56) + " end; "
    second = "while 1 = 1 do begin " + "; ".join(["break"] * 55) + "; continue end"
    return ("unit Bound; interface procedure Run; implementation var Hits: word = 3; "
            f"procedure Spare; begin {spare} end; procedure Run; begin "
            f"{first}Hits := 7; {second} end; end.")


def control_workflow(tmp):
    def program(body, *, variables="var n: word;", helpers="", name="Flow"):
        return (f"unit {name}; interface function Value: word; implementation "
                f"{variables} {helpers} function Value: word; begin {body} end; end.")

    long_body = "; ".join(["n := n + 1"] * 16 + ["n := n + 2"])
    fixtures = {
        "flow": (ROOT / "examples/flow.pas").read_text(),
        "caller": program("Value := Flow.Value()", variables="", name="Caller"),
        "repeat": program("n := 0; repeat n := n + 1 until n >= 3; Value := n"),
        "repeat_once": program("n := 9; repeat n := n + 1 until n > 0; Value := n"),
        "untaken": program("n := 7; while n < 7 do n := 99; Value := n"),
        "dense_branches": program("if 1 = 1 then n := 17; " * 12 + "Value := n"),
        "page_crossing": program("if 1 = 1 then n := 17; " * 10 +
                                 "n := n + 1; n := n + 1; "
                                 "if 1 = 2 then n := n + 1; Value := n"),
        "page_two_gt": program("if 1 = 1 then n := 17; " * 10 +
                               "n := n + 1; " * 3 +
                               "if 1 > 2 then n := n + 1; Value := n"),
        "long_branch": program(f"n := 6; if 1 > 2 then begin {long_body} end; Value := n"),
        "long_taken": program(f"n := 6; if 2 > 1 then begin {long_body} end; Value := n"),
        "long_back": program(f"n := 0; repeat {long_body} until n >= 36; Value := n"),
        "body_end": ("unit Flow; interface function Value: word; procedure Head; procedure Tail; "
                     "implementation var n: word; "
                     "procedure Head; begin if 1 = 2 then n := 99 end; "
                     "procedure Tail; begin if 1 = 2 then n := 98 end; "
                     "function Value: word; begin n := 5; Head; Tail; Value := n end; end."),
        "dangling_else": program("if 1 = 1 then if 1 = 2 then n := 9 else n := 6; Value := n"),
        "param_rhs": program("Value := Pick(256, 255)", helpers=
            "function Pick(a: word; b: word): word; begin "
            "if a > b + 0 then n := 31 else n := 32; Pick := n end;"),
        "invalid": program("if 1 = 1 then Value := 99; Value := 2"),
        "type": program("if b = 256 then n := 1; Value := n", variables="var n: word; var b: byte;"),
        "nest": program(("if 1 = 1 then " * 9) + "n := 2; Value := n"),
        "far_compare": program("n := 511; r := 512; if n < r then n := 80 else n := 81; Value := n",
                               variables="var n: word; var r: reu word;"),
    }
    cases = []
    for i, (op, left, right, truth) in enumerate([
        ("=", 256, 256, True), ("=", 256, 1, False),
        ("<>", 1, 257, True), ("<>", 257, 257, False),
        ("<", 255, 256, True), ("<", 256, 255, False),
        ("<=", 258, 257, False), ("<=", 65535, 65535, True),
        (">", 256, 255, True), (">", 0, 0, False),
        (">=", 0, 65535, False), (">=", 257, 256, True),
    ]):
        key = f"cmp{i}"
        fixtures[key] = program(f"if {left} {op} {right} then n := 17 else n := 23; Value := n")
        cases.append((key, 17 if truth else 23))

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("flow")
        build("caller")
        run(12, word=True)
        check("release DLL pages", "jsr park_library")
        run(24, word=True)
        for name, error in (("invalid", 2), ("type", 3), ("nest", 3)):
            build(name, error)
        run(36, word=True)
        for name, expected in [("untaken", 7), ("dangling_else", 6),
                               ("param_rhs", 31), ("far_compare", 80), ("long_branch", 6),
                               ("repeat", 3), ("repeat_once", 10), *cases]:
            build(name)
            run(expected, word=True)
        select(1)
        run(17, word=True)
        build("dense_branches")
        check("twelve branches require no relocation entries", """
            lda m_relocs
            +assert_a 26
            lda magic+2
            +assert_a object_extended
            lda m_size
            +assert_a 273-256
        """)
        run(17, word=True)
        build("long_branch")
        check("out-of-range false edge gets a jump relocation", """
            ldx #0
        -   lda relocs+1,x
            cmp #rel_jump
            beq +
            inx
            inx
            cpx #64
            bcc -
            jmp done
        +
        """)
        run(6, word=True)
        build("long_taken")
        run(24, word=True)
        build("long_back")
        run(36, word=True)
        build("body_end")
        run(5, word=True)
        check("restored branch object", "jsr park_library")
        run(5, word=True)
    unit_workflow(tmp, "native control flow", fixtures, scenario)

    sensor = unit("Sensor", "7", "Read")
    fixtures.update({
        "sensor": sensor,
        "sensor_update": sensor.replace(":= 7", ":= 8"),
        "alias_compare": program(
            "n := 0; total := 0; while (Read()) = 7 + n do n := n + 1; "
            "if n = 1 then total := 17; Value := total",
            variables="var n: byte; var total: word;",
            helpers="function Read: byte; external Sensor.Read;",
        ),
        "local_compare": (
            "unit Local; interface function Value: byte; implementation "
            "var n: byte; function Above(a: word): word; begin Above := a + 1 end; "
            "function Value: byte; begin if +((Above(255))) > 255 then n := 17 "
            "else n := 23; Value := n end; end."
        ),
        "qualified_compare": program("if Heap.Alloc(2) >= 256 then n := 17; Value := n"),
        "qualified_byte": program(
            "if +((Sensor.Read)) = 8 then n := 7; Value := n",
        ),
        "qualified_word": (
            "unit Width; interface function Value: byte; implementation var n: byte; "
            "function Value: byte; begin if State.Read() < 256 then n := 9; "
            "Value := n end; end."
        ),
        "missing_qualified": program("if Absent.Read() = 256 then n := 17; Value := n"),
        "dead_qualified": program(
            "Value := 12",
            helpers="procedure Ghost; begin if Absent.Read() = 256 then begin end end;",
        ),
        "literal_left_byte": program(
            "if +(($08)) = Sensor.Read then n := 1; "
            "while %1 = b do b := 2; "
            "repeat n := n + 1 until 2 <= (b); Value := n + 255",
            variables="var n: word; var b: byte = 1;",
        ),
        "literal_left_word": (
            "unit Width; interface function Value: byte; implementation var n: byte; "
            "function Value: byte; begin if 256 > State.Read() then n := 9; "
            "Value := n end; end."
        ),
        "compound_left": program(
            "if (1 + 255) > Sensor.Read then n := 1; Value := n",
        ),
        "literal_too_wide": program("if 256 = Sensor.Read then n := 1; Value := n"),
        "literal_missing": program("if 256 = Absent.Read then n := 1; Value := n"),
        "mixed_width": program(
            "if Read() = n then n := 17; Value := n",
            helpers="function Read: byte; external Sensor.Read;",
        ),
        "bare_calls": (
            "unit Bare; interface function Value: byte; implementation "
            "var n: byte; function Read: byte; external Sensor.Read; "
            "function Local: byte; begin Local := Read + Sensor.Read end; "
            "function Shadow(Read: word): word; begin Shadow := Read end; "
            "function Value: byte; begin if Read = 8 then n := Local; "
            "if Shadow(256) < 256 then n := 99; Value := n end; end."
        ),
        "bare_parameterized": program(
            "Value := Take", helpers="function Take(a: word): word; external Sensor.Take;",
        ),
    })
    fixtures["bare_alias_compare"] = fixtures["alias_compare"].replace("(Read())", "Read")

    def call_conditions(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("sensor")
        build("alias_compare")
        run(17, word=True)
        build("bare_alias_compare")
        run(17, word=True)
        build("sensor_update")
        check("release DLL pages", "jsr park_library")
        select(1)
        run(0, word=True)
        build("mixed_width", 2)
        build("local_compare")
        run(17)
        build("qualified_compare")
        run(17, word=True)
        build("qualified_byte")
        run(7, word=True)
        check("release the live DLL before inferring its type again", "jsr park_library")
        build("qualified_byte")
        run(7, word=True)
        build("qualified_word")
        check("comparison type lookup leaves the runtime provider inactive", """
            lda active_providers
            +assert_a 0
        """)
        run(9)
        build("missing_qualified", 4)
        check("unavailable qualified calls retain the link diagnostic", """
            lda link_error_reason
            +assert_a import_unit_missing
        """)
        build("dead_qualified")
        check("discard the absent import along with the private procedure", """
            lda m_imports
            +assert_a 0
        """)
        run(12, word=True)
        build("literal_left_byte")
        run(257, word=True)
        build("literal_left_word")
        run(9)
        build("compound_left", 4)
        build("literal_too_wide", 3)
        build("literal_missing", 4)
        check("unresolved right call keeps its import diagnostic", """
            lda link_error_reason
            +assert_a import_unit_missing
        """)
        build("bare_calls")
        run(16)
        build("bare_parameterized", 2)

    unit_workflow(tmp, "declared routine types in conditions", fixtures, call_conditions)

    def page_boundary(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("page_crossing")
        check("short branch crosses the code page boundary", """
            lda magic+2
            +assert_a object_extended
            lda object+246
            +assert_a $d0
            lda object+247
            +assert_a 8
        """)
        run(19, word=True)
        build("page_two_gt")
        check("a short greater-than branch ends on the second object page", """
            lda branch_mode+23
            +assert_a short_branch|short_branch_gt|1
        """)
        run(20, word=True)
        build("page_two_gt_true")
        run(21, word=True)

    unit_workflow(tmp, "relative branch across DLL pages",
                  {"page_crossing": fixtures["page_crossing"],
                   "page_two_gt": fixtures["page_two_gt"],
                   "page_two_gt_true": fixtures["page_two_gt"].replace("1 > 2", "3 > 2")},
                  page_boundary)

    def statement_capacity(check, build, run, select):
        check("initialize with previously expanded branches", """
            !ifdef parser_helpers_bank {
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }
            jsr runtime_init
            bcc +
            jmp done
        +
            !ifdef parser_helpers_bank {
                lda parser_helpers_bank
                +assert_a $ff
            }
            ldx #max_statements
            lda #$80
        -   sta branch_mode-1,x
            dex
            bne -
        """)
        build("maximum")
        check("160 statement records and a live initializer fit", """
            lda statement_count
            +assert_a max_statements
            lda term_count
            +assert_a max_terms
            lda statement_kind+max_statements-1
            +assert_a stmt_jump
            lda statement_target+max_statements-2
            +assert_a 102
            lda statement_target+103
            +assert_a max_statements
            lda branch_target+103
            +assert_a branch_return_tag
            lda near_vars
            +assert_a 3
        """)
        build("overflow", 3)
        check("release and run the earlier 160-record DLL", """
            jsr park_library
            jsr run_current
            bcc +
            jmp done
        +   lda run_type
            +assert_a type_procedure
            lda near_vars
            +assert_a 7
        """)

        build("high")
        check("a while loop starts and jumps above index 127", """
            lda body_stmts
            +assert_a 132
            lda statement_target+139
            +assert_a 133
        """)
        run(8, word=True)
        build("high_long")
        check("an absolute branch targets a live statement above index 127", """
            lda branch_mode+133
            +assert_a $80
            lda branch_target+133
            +assert_a 151
        """)
        run(7, word=True)

    dormant = "while 1 = 1 do begin " + "; ".join(["break"] * 42) + " end"
    high = (
        "unit High; interface function Value: word; implementation var n,i: word; "
        "procedure Dormant; begin " + "; ".join([dormant] * 3) + " end; "
        "function Value: word; begin n := 0; "
        "while n < 3 do begin n := n + 1; if n < 2 then continue; "
        "if n = 3 then break end; "
        "repeat n := n + 1; if n = 4 then continue until n >= 5; "
        "for i := 1 to 2 do n := n + 1; "
        "case n of 6,7: n := n + 1; else n := 0 end; "
        "Value := n end; end."
    )
    high_long = high.split("function Value: word; begin n := 0;", 1)[0] + (
        "function Value: word; begin n := 7; if n = 0 then begin "
        + "n := n + 1; " * 16 + "n := n + 2 end; Value := n end; end."
    )
    # Exercise both compiler tables at capacity in one unit.
    pad_terms = "while " + "+".join(["1"] * (TERM_CAPACITY - 6)) + " = 1"
    capacity_sources = {
        "maximum": statement_capacity_source().replace("while 1 = 1", pad_terms, 1),
        "overflow": statement_capacity_source(overflow=True),
        "high": high,
        "high_long": high_long,
    }
    unit_workflow(tmp, "statement record capacity", capacity_sources, statement_capacity)
    unit_workflow(tmp, "bankless ReadyOS statement record capacity", capacity_sources,
                  statement_capacity, image=PRG.with_name("runtimepascal-readyos.prg"),
                  cycle_limit=12_000_000)


def paged_buffer_workflow(tmp):
    def unit_with_buffer(name):
        return (
            f"unit {name}; interface function Value: word; function Put(x: word): word; "
            "function Pull(x: word): word; implementation var h, status: word; "
            "function Value: word; begin Value := Buf.Read(255) end; "
            "function Put(x: word): word; begin Put := Buf.Write(255, x) end; "
            "function Pull(x: word): word; begin h := Heap.Alloc(512); "
            "status := Heap.Write(h, 255, x); status := Heap.Fetch(h, 0, 512); "
            "status := Heap.Free(h); Pull := 0 end; end."
        )

    first = unit_with_buffer("BufA")
    fixtures = {
        "first": first,
        "second": unit_with_buffer("BufB"),
        "third": unit_with_buffer("BufC"),
        "broken": first.replace("Buf.Read(255)", "Missing.Read()"),
        "caller": (
            "unit CallBuf; interface function Value: word; implementation var status: word; "
            "function Value: word; begin status := BufA.Put($12a5); "
            "status := BufB.Put($3800); Value := BufA.Value() + BufB.Value() end; end."
        ),
        "fetch": unit("Fetch", "BufA.Pull($cafe) + BufB.Value()").replace(": byte", ": word"),
        "poke": unit("Fetch", "BufA.Put($3210)").replace(": byte", ": word"),
        "bad_offset": unit("Invalid", "Buf.Read(511)").replace(": byte", ": word"),
        "bad_handle": unit("Invalid", "Heap.Fetch(257,0,2)").replace(": byte", ": word"),
    }

    def scenario(check, build, run, select, *, mode):
        if mode == "banked":
            readyos_compiler_bank_fixture(check)
        check("initialize", f"""
            !ifdef parser_helpers_bank {{
                lda #1
                sta host_reu_bank
                lda #>readyos_tail
                sta host_reu_page
                lda #0
                sta readyos_control
            }}
            jsr runtime_init
            bcc +
            jmp done
        +
            !ifdef parser_helpers_bank {{
                lda parser_helpers_bank
                +assert_a {"2" if mode == "banked" else "$ff"}
            }}
        """)
        build("first")
        build("second")
        build("caller")
        check("mark an unused CPU page", "lda #$a5\nsta buffer_ram+2*buffer_bytes")
        run(0x4aa5, word=True)
        check("all four generated gate blocks retain the slot and branch ABI", """
            ldx #buffer_gate_size-1
        -   lda buffer_gates,x
            cmp expected_gates,x
            beq +
            jmp done
        +   dex
            bpl -
            jmp checked_gates
        expected_gates:
            !for operation, 0, 3 {
                !for slot, 0, max_modules-1 {
                    !byte $a0, (>buffer_ram)+slot*buffer_pages, $d0
                    !byte buffer_gate_size+3*operation-4*(operation*max_modules+slot+1)
                }
            }
        checked_gates:
        """)
        if mode != "bankless":
            check("dirty owners were written to separate REU backing", """
                lda buffer_owner
                +assert_a (>buffer_ram)+buffer_pages
                lda buffer_dirty
                +assert_a 0
                ldy #>buffer_ram
                jsr describe_buffer_backing
                lda #>cache_move_stage
                sta dma_c64+1
                lda #$91
                jsr dma
                lda cache_move_stage+255
                +assert_a $a5
                lda cache_move_stage+256
                +assert_a $12
                lda buffer_ram+255
                +assert_a $00
                lda buffer_ram+256
                +assert_a $38
                lda buffer_ram+2*buffer_bytes
                +assert_a $a5
            """)
        else:
            check("fallback keeps both fixed CPU buffers and its original gate ABI", """
                lda buffer_owner
                +assert_a $ff
                lda buffer_ram+255
                +assert_a $a5
                lda buffer_ram+buffer_bytes+256
                +assert_a $38
            """)
        for name, error in (("bad_offset", 15), ("bad_handle", 10)):
            build(name)
            check(f"{name} fails without switching the buffer owner", f"""
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a {error}
                lda buffer_owner
                +assert_a {"$ff" if mode == "bankless" else "(>buffer_ram)+buffer_pages"}
            """)
        check("release the failed-request fixture", "jsr unload_current\nbcc +\njmp done\n+")
        build("fetch")
        run(0x3800, word=True)
        select(0)
        run(0xcafe, word=True)
        build("poke")
        run(0x3210, word=True)
        build("broken", 4)
        check("release DLL code after the failed replacement", "jsr park_library")
        select(0)
        run(0x3210, word=True)
        build("first")
        run(0, word=True)
        select(1)
        run(0x3800, word=True)
        select(3)
        run(0x3210, word=True)
        check("unload the two callers and the last dirty owner", """
            ldx #3
        -   stx current_slot
            txa
            pha
            jsr unload_current
            bcc +
            jmp done
        +   pla
            tax
            dex
            cpx #1
            bne -
            lda #0
            sta current_slot
            jsr unload_current
            bcc +
            jmp done
        +
        """)
        build("third")
        run(0, word=True)
        select(1)
        run(0x3800, word=True)

    hosted = PRG.with_name("runtimepascal-readyos.prg")
    for mode, image in (("standalone", PRG), ("bankless", hosted), ("banked", hosted)):
        unit_workflow(tmp, f"{mode} bulk buffer ownership and reuse", fixtures,
                      lambda *args: scenario(*args, mode=mode), image=image,
                      reu_kib=512, cycle_limit=14_000_000)


def bulk_workflow(tmp):
    def program(name, body):
        return (f"unit {name}; interface function Value: word; implementation "
                f"var ignored: word; function Value: word; begin {body} end; end.")

    fixtures = {
        "bulk": (ROOT / "examples/bulk.pas").read_text(),
        "reader": program("Reader", "Value := Buf.Read(255)"),
        "caller": program("Caller", "Value := Bulk.Value()"),
        "writer": program("Reader", "Value := Buf.Write(510, 48879)"),
        "last": program("Reader", "Value := Buf.Read(510)"),
        "buffer_end": program("Reader", "Value := Buf.Read(511)"),
        "too_long": program("Bulk", "Value := Heap.Fetch(257, 0, 513)"),
        "zero_len": program("Bulk", "Value := Heap.Fetch(769, 0, 0)"),
        "stale": program("Bulk", "Value := Heap.Fetch(257, 0, 512)"),
        "short": program("Alloc", "Value := Heap.Alloc(511)"),
        "past_end": program("Bulk", "Value := Heap.Stash(769, 0, 512)"),
        "raw_set": program("Alloc", "Value := Heap.Write(769, 0, 51966)"),
        "raw_get": program("Alloc", "Value := Heap.Read(769, 0)"),
        "alloc_word": program("Alloc", "Value := Heap.Alloc(2)"),
        "transfer_only": program("DmaOnly", "Value := Heap.Stash(257, 0, 2)"),
        "independent": program("Counter", "Value := State.Next()"),
        "transfer_caller": program("DmaCall", "Value := DmaOnly.Value()"),
    }

    def scenario(check, build, run, select):
        def run_error(error):
            check(f"run fails with {error}", f"""
                jsr run_current
                bcs +
                jmp done
            +   lda last_error
                +assert_a {error}
            """)

        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("reader")
        check("mark both lazy buffer code slices", """
            lda #$02
            sta buffer_fetch
            sta buffer_read
        """)
        run(0, word=True)
        check("CPU-only buffer fetches only the word access slice", """
            lda active_providers
            +assert_a provider_buffer
            lda buffer_fetch
            +assert_a $02
        """)
        build("writer")
        run(48879, word=True)
        check("last word wrote the slot boundary", """
            lda buffer_ram+510
            +assert_a $ef
            lda buffer_ram+511
            +assert_a $be
        """)
        check("parser evicts buffer code and retains the live buffer bytes", """
            lda #phase_parse
            jsr overlay_load
            lda active_providers
            ora runnable_slots
            +assert_a 0
            lda buffer_ram+510
            +assert_a $ef
            lda buffer_ram+511
            +assert_a $be
        """)
        run(48879, word=True)
        build("last")
        run(0, word=True)  # successful replacement resets private buffer
        build("bulk")
        build("caller")
        check("mark CPU RAM beyond the shared buffer", "lda #$a5\nsta buffer_ram+2*buffer_bytes+255")
        run(4660, word=True)
        check("buffer belongs to callee slot and exercises a 512-byte DMA", """
            lda buffer_owner
            +assert_a (>buffer_ram)+buffer_pages
            lda buffer_ram+255
            +assert_a $34
            lda buffer_ram+256
            +assert_a $12
            lda buffer_ram+2*buffer_bytes+255
            +assert_a $a5
            lda dma_len
            +assert_a 0
            lda dma_len+1
            +assert_a 2
        """)
        check("park all code", "jsr park_library")
        run(4660, word=True)
        build("buffer_end")
        run_error(15)
        build("too_long")
        run_error(15)
        build("stale")
        run_error(10)
        build("short")
        run(769, word=True)
        build("raw_set")
        run(51966, word=True)
        build("past_end")
        run_error(11)
        build("zero_len")
        run_error(11)
        build("raw_get")
        run(51966, word=True)
        select(2)
        run_error(11)
        check("reset the session", """
            jsr runtime_init
            bcc +
            jmp done
        +
        """)
        build("alloc_word")
        run(257, word=True)
        check("fill the incoming slot's REU backing and mark adjacent CPU RAM", """
            lda #$a5
            sta buffer_ram-1
            sta buffer_ram+buffer_bytes
            lda #$ff
            ldx #0
        -   sta buffer_ram,x
            sta buffer_ram+$100,x
            inx
            bne -
            ldy #(>buffer_ram)+buffer_pages
            jsr describe_buffer_backing
            lda #$90
            jsr dma
        """)
        build("transfer_only")
        check("mark both word access slices after the compiler releases its window", """
            lda #$02
            sta buffer_read
            sta heap_read
        """)
        check("publication zeros both REU pages without using the CPU buffer", """
            lda buffer_owner
            +assert_a $ff
            lda buffer_ram
            +assert_a $ff
            ldy #(>buffer_ram)+buffer_pages
            jsr describe_buffer_backing
            lda #$91
            jsr dma
            ldx #0
        -   lda buffer_ram,x
            ora buffer_ram+$100,x
            beq +
            jmp done
        +   inx
            bne -
            lda buffer_ram-1
            +assert_a $a5
            lda buffer_ram+buffer_bytes
            +assert_a $a5
        """)
        run(2, word=True)
        check("transfer-only buffer is cleared and never loads word access", """
            lda active_providers
            +assert_a provider_buffer_transfer
            lda module_providers+1
            +assert_a provider_buffer_transfer
            lda active_heap_providers
            +assert_a heap_provider_transfer
            lda heap_read
            +assert_a $02
            lda buffer_read
            +assert_a $02
            lda buffer_ram
            +assert_a 0
            lda buffer_ram+buffer_bytes-1
            +assert_a 0
        """)
        build("independent")
        build("transfer_caller")
        run(2, word=True)
        select(2)
        run(1, word=True)
        check("editor eviction preserves unrelated runnable roots", """
            lda #phase_edit
            jsr overlay_load
            lda runnable_slots
            +assert_a 4
            lda active_providers
            +assert_a 2
        """)
        run(2, word=True)
        select(3)
        run(2, word=True)

    unit_workflow(tmp, "Pascal bulk buffers", fixtures, scenario)

    def gate_addresses(check, build, run, select):
        check("all native export gates match their three-byte JMP addresses", """
            ldx #0
        -   jsr export_gate_address
            cmp expected_lo,x
            beq +
            jmp done
        +   tya
            cmp expected_hi,x
            beq +
            jmp done
        +   inx
            cpx #max_modules*max_exports
            bne -
            jmp gate_test_done
        expected_lo:
            !for i, 0, max_modules*max_exports-1 {
                !byte <(gates+3*i)
            }
        expected_hi:
            !for i, 0, max_modules*max_exports-1 {
                !byte >(gates+3*i)
            }
        gate_test_done:
        """)
        check("all buffer imports resolve to their slot-specific gates", """
            ldx #0
        next_gate:
            txa
            and #7
            sta pending_slot
            txa
            lsr
            lsr
            lsr
            clc
            adc #8
            stx $0818
            tax
            jsr buffer_gate_address
            ldx $0818
            bcc +
            jmp done
        +   cmp expected_buffer_lo,x
            beq +
            jmp done
        +   tya
            cmp expected_buffer_hi,x
            beq +
            jmp done
        +   inx
            cpx #4*max_modules
            bne next_gate
            jmp buffer_test_done
        expected_buffer_lo:
            !for i, 0, 4*max_modules-1 {
                !byte <(buffer_gates+4*i)
            }
        expected_buffer_hi:
            !for i, 0, 4*max_modules-1 {
                !byte >(buffer_gates+4*i)
            }
        buffer_test_done:
        """)

    unit_workflow(tmp, "DLL gate address calculations", {}, gate_addresses)


def unload_workflow(tmp):
    fixtures = {
        "owner": ("unit Owner; interface function Value: word; implementation var n: reu word; "
                  "function Value: word; begin n := n + 1; Value := n end; end."),
        "owner_new": unit("Owner", "Heap.Alloc(2) + Hole.Value()").replace(": byte", ": word"),
        "owner_body": ("unit Owner; interface function Value: word; implementation var n: reu word; "
                       "function Value: word; begin n := n + 9; Value := n end; end."),
        "hole_provider": unit("Hole", "State.Next()").replace(": byte", ": word"),
        "hole": unit("Hole", "2"),
        "hole_word": unit("Hole", "2").replace(": byte", ": word"),
        "caller": unit("Caller", "Owner.Value()").replace(": byte", ": word"),
        "root": unit("Root", "Caller.Value()").replace(": byte", ": word"),
        "other": unit("Other", "5"),
        "reuse": unit("Reuse", "6"),
    }

    def scenario(check, build, run, select):
        def unload(error=0):
            check(f"unload returns {error}", f"""
                jsr unload_current
                {'bcs' if error else 'bcc'} +
                jmp done
            +   lda last_error
                +assert_a {error}
            """)

        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        unload(5)
        for name in ("owner", "hole", "caller", "other"):
            build(name)
        select(2)
        run(1, word=True)
        check("release only the owner while its caller stays resident", """
            lda runnable_slots
            +assert_a %0100
            lda module_pages+2
            sta $0818
            lda #0
            sta current_slot
            jsr park_current
            bcc +
            jmp done
        +   lda module_pages
            +assert_a 0
            lda runnable_slots
            +assert_a 0
            lda module_pages+2
            cmp $0818
            beq +
            jmp done
        +   lda gates+1
            +assert_a <inactive_gate
        """)
        select(2)
        run(2, word=True)
        check("the already-resident caller keeps its code page", """
            lda module_pages+2
            cmp $0818
            beq +
            jmp done
        +
        """)
        check("park caller before trying to unload its owner", "jsr park_library")
        select(0)
        unload(17)
        select(1)
        unload()
        check("unload leaves the higher slot selected", """
            lda current_slot
            +assert_a 2
            lda module_slots
            +assert_a %1101
            lda module_count
            +assert_a 3
            lda gates+13
            +assert_a <inactive_gate
            lda gates+14
            +assert_a >inactive_gate
        """)
        run(3, word=True)
        build("reuse")
        check("new unit takes the free slot", "lda current_slot\n+assert_a 1")
        run(6)
        check("selection cycles through stable slot numbers", "jsr select_next\n+assert_a 2")
        run(4, word=True)
        unload()
        select(0)
        unload()
        build("owner")
        run(1, word=True)
        check("an unloaded unit cannot be restored by its old slot", """
            ldx #2
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        select(3)
        run(5)
        check("cold restart clears former dependencies", "jsr runtime_init\nbcc +\njmp done\n+")
        build("owner")
        unload()
        check("unloading the last unit clears selection", """
            lda current_slot
            +assert_a $ff
            lda module_slots
            +assert_a 0
        """)
    unit_workflow(tmp, "sparse DLL unload and reuse", fixtures, scenario)

    def replacement(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name in ("owner", "hole_word", "caller", "other", "root"):
            build(name)
        run(1, word=True)
        select(0)
        run(2, word=True)
        select(3)
        run(5)
        check("three roots have completed their activation", """
            lda runnable_slots
            +assert_a %00011001
        """)
        build("reuse")
        build("owner_body")
        check("Parse parks the root on its workspace page and preserves the other roots", """
            lda runnable_slots
            +assert_a %00001001
            lda module_pages+4
            +assert_a 0
        """)
        select(4)
        run(9, word=True)
        select(3)
        check("unload of an unrelated root preserves the other roots", """
            jsr unload_current
            bcc +
            jmp done
        +   lda runnable_slots
            +assert_a %00010001
        """)
        select(5)
        run(6)
        select(1)
        check("park the DLL that the replacement will need", """
            jsr park_current
            bcc +
            jmp done
        +
        """)
        build("owner_new")
        check("replacement invalidates the old proof but defers new dependencies", """
            lda runnable_slots
            +assert_a %00100000
            lda module_pages+1
            +assert_a 0
            lda active_heap_providers
            +assert_a 0
        """)
        select(4)
        run(259, word=True)
        check("existing caller activated its new transitive dependencies", """
            lda runnable_slots
            +assert_a %00110000
            lda module_pages+1
            bne +
            jmp done
        +   lda active_heap_providers
            +assert_a heap_provider_alloc
        """)
        build("hole_provider")
        check("provider-only change invalidates the transitive caller", """
            lda runnable_slots
            +assert_a %00100000
            lda active_providers
            and #%0010
            +assert_a 0
        """)
        select(4)
        run(259, word=True)
        check("first run activates the new provider", """
            lda active_providers
            and #%0010
            +assert_a %0010
        """)
        select(1)
        check("park a dependency used by the transitive caller", "jsr park_current")
        check("parking preserves the unrelated activated root", """
            lda runnable_slots
            +assert_a %00100000
        """)
        select(4)
        run(261, word=True)

    unit_workflow(tmp, "warm roots after dependency replacement", fixtures, replacement)


def dependency_closure_workflow(tmp):
    graphs = {
        "empty and isolated slots": bytes(8),
        "chain in ascending slot order": bytes([2, 4, 8, 16, 32, 64, 128, 0]),
        "sparse diamond with a cycle": bytes([0, 0x24, 0x80, 0, 0, 0x80, 0, 2]),
        "dense graph": bytes([0xff ^ (1 << slot) for slot in range(8)]),
    }

    def scenario(check, build, run, select):
        for index, (label, edges) in enumerate(graphs.items()):
            expected = bytearray()
            for roots in range(256):
                reached = roots
                while True:
                    children = 0
                    for slot, dependencies in enumerate(edges):
                        if reached & (1 << slot):
                            children |= dependencies
                    if reached | children == reached:
                        break
                    reached |= children
                expected.append(reached)
            check(f"{label}, all starting masks", f"""
                ldx #7
            -   lda closure_edges_{index},x
                sta module_deps,x
                dex
                bpl -
                lda #0
            -   pha
                jsr dependency_closure
                sta $0812
                pla
                tay
                lda closure_expected_{index},y
                cmp $0812
                beq +
                jmp done
            +   iny
                tya
                bne -
                jmp closure_end_{index}
            closure_edges_{index}: !byte {",".join(map(str, edges))}
            closure_expected_{index}: !byte {",".join(map(str, expected))}
            closure_end_{index}:
            """)
    unit_workflow(tmp, "dependency closure", {}, scenario)


def checksum_workflow(tmp):
    def fingerprint(version, pages, code_size=256, *, sparse_byte=None):
        data = bytearray((index * 73 + (index >> 8) * 59 + 113) & 255
                         for index in range(pages * 256))
        if sparse_byte is not None:
            data[256:512] = bytes(256)
            data[256 + sparse_byte] = 0xfd
        data[258] = version
        code_end = 256 if pages == 2 else 768
        data[code_end - 256 + code_size:code_end] = bytes(256 - code_size)
        total = rolling = 0
        for byte in data:
            total = (total + byte) & 255
            rolling = (rolling + total) & 255
        return total, rolling

    def scenario(check, build, run, select):
        check("fill every physical page, including canonical padding", """
            ldx #0
            lda #113
        -   sta object,x
            clc
            adc #59
            sta meta,x
            clc
            adc #59
            sta object_extension,x
            sec
            sbc #45
            inx
            bne -
            lda #$a5
            sta ptr
        """)
        for version, pages in ((7, 2), (8, 3), (6, 2), (26, 3)):
            low, high = fingerprint(version, pages)
            check(f"v{version} fingerprint and caller pointer", f"""
                lda #{version}
                sta magic+2
                jsr object_checksum
                lda checksum
                +assert_a {low}
                lda checksum+1
                +assert_a {high}
                lda ptr
                +assert_a $a5
            """)
        for version, pages, last_byte, padding in (
            (7, 2, "object+255", 40),
            (8, 3, "object_extension+255", 158),
        ):
            for size in (1, 2, 7, 8, 33, 127, 128, 255):
                low, high = fingerprint(version, pages, size)
                check(f"v{version} fingerprint with {size} code bytes and an implicit zero tail", f"""
                    lda #{version}
                    sta magic+2
                    ldx #{size}
                    jsr object_checksum_short
                    lda checksum
                    +assert_a {low}
                    lda checksum+1
                    +assert_a {high}
                    lda {last_byte}
                    +assert_a {padding}
                    lda ptr
                    +assert_a $a5
                """)

        check("clear metadata for sparse fingerprint tests", """
            ldx #0
            txa
        -   sta meta,x
            inx
            bne -
            lda #8
            sta magic+2
        """)
        previous = 8
        for index in (8, 17, 26, 35, 44, 53, 62, 255):
            low, high = fingerprint(8, 3, 33, sparse_byte=index)
            check(f"metadata checksum includes a nonzero byte at offset {index}", f"""
                lda #0
                sta meta+{previous}
                lda #$fd
                sta meta+{index}
                ldx #33
                jsr object_checksum_short
                lda checksum
                +assert_a {low}
                lda checksum+1
                +assert_a {high}
                lda ptr
                +assert_a $a5
            """)
            previous = index

    unit_workflow(tmp, "canonical DLL fingerprints", {}, scenario)


def library_frame_workflow(tmp):
    def scenario(check, build, run, select, frame="library_stage_window"):
        check("install disk helpers and mark the parser page", """
            jsr runtime_init
            bcc +
            jmp done
        +   ldx #0
            lda #$34
        -   sta parse_helpers_ram,x
            inx
            bne -
        """)
        for version, prefix, code, extension in (
            ("object_version", 0, 256, 0),
            ("object_version", 33, 33, 0),
            ("object_extended", 0, 256, 256),
            ("object_extended", 128, 256, 128),
            ("object_extended", 255, 256, 0),
        ):
            for source, target in (("meta", frame), (frame, "meta")):
                source_tail = f"{source}+$200"
                target_tail = f"{target}+$200"
                check(f"copy {source} with {version} and prefix {prefix}", f"""
                    ldx #0
                -   txa
                    sta {source},x
                    eor #$55
                    sta {source}+$100,x
                    eor #$ff
                    sta {source_tail},x
                    lda #$34
                    sta {target},x
                    sta {target}+$100,x
                    sta {target_tail},x
                    inx
                    bne -
                    lda #{version}
                    sta {source}+2
                    lda #{prefix}
                    sta disk_compact_size
                    lda #>{source}
                    ldy #>{target}
                    jsr copy_library_object
                """)
                source_pages = (source, f"{source}+$100", source_tail)
                target_pages = (target, f"{target}+$100", target_tail)
                for page, used in enumerate((256, code, extension)):
                    read = source_pages[page]
                    copied = target_pages[page]
                    stop = f"cpx #{used}\nbeq ++" if 0 < used < 256 else ""
                    compare = f"""
                        ldx #0
                    -   lda {copied},x
                        cmp {read},x
                        beq +
                        jmp done
                    +   inx
                        {stop}
                        bne -
                    ++
                    """ if used else "ldx #0"
                    untouched = f"""
                    -   lda {copied},x
                        +assert_a $34
                        inx
                        bne -
                    """ if used < 256 else ""
                    check(f"page {page} copies exactly {used} bytes", compare + untouched)
        check("staging keeps the parser helper page intact", """
            ldx #0
        -   lda parse_helpers_ram,x
            +assert_a $34
            inx
            bne -
        """)

    unit_workflow(tmp, "disk library staging", {}, scenario)
    unit_workflow(tmp, "disk library frame in compiler term workspace", {},
                  lambda check, build, run, select: scenario(check, build, run, select, "library_stage_terms"))

    def leaf_placement(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        check("the deepest leaf leaves the staged parent's first upper page alone", """
            lda #1
            sta pending_extension
            lda #max_modules-1
            sta library_depth
            jsr find_execution_page
            bcc +
            jmp done
        +   txa
            +assert_a single_execution_pages+1
            dec library_depth
            jsr find_execution_page
            bcc +
            jmp done
        +   txa
            +assert_a single_execution_pages
        """)

    unit_workflow(tmp, "deep library frame execution aperture", {}, leaf_placement)

    def bankless_placement(check, build, run, select):
        check("initialize a ReadyOS session with no compiler bank", """
            lda #1
            sta host_reu_bank
            lda #>readyos_tail
            sta host_reu_page
            lda #0
            sta readyos_control
            jsr runtime_init
            bcc +
            jmp done
        +   lda parser_helpers_bank
            +assert_a $ff
        """)
        check("a wide replacement can use the idle statement pair", """
            lda #$ff
            ldx #fixed_execution_pages-2
        -   sta execution_page_flags,x
            dex
            bpl -
            lda #1
            sta pending_extension
            lda #publish_disk
            sta reload_slot
            jsr allocate_execution_page
            bcc +
            jmp done
        +   +assert_a >library_stage_upper
        """)
        check("the statement pair stays unavailable with a deepest parent staged", """
            lda #max_modules-1
            sta library_depth
            jsr allocate_execution_page
            bcs +
            jmp done
        +
        """)
        check("a narrow DLL can still use the first page of the companion pair", """
            lda #0
            sta pending_extension
            jsr allocate_execution_page
            bcc +
            jmp done
        +   +assert_a >parse_lookup_ram
        """)

    unit_workflow(tmp, "ReadyOS fallback declaration page and replacement aperture", {}, bankless_placement,
                  image=ROOT / "build/runtimepascal-readyos.prg")


def run_page_workflow(tmp):
    wide = (ROOT / "examples/wide.pas").read_text().replace("Tail := 16", "Tail := n")
    fixtures = {
        "wide": wide,
        "caller": unit("Use", "Wide.Tail()").replace(": byte", ": word"),
        "independent": unit("Other", "11"),
        "invalid": wide.replace("Tail := n", "Tail :="),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("wide")
        run(1548, word=True)
        build("caller")
        build("independent")
        run(11)
        check("park only Wide and note the permanent pages", """
            ldx #0
            jsr park_slot
            lda module_pages+1
            sta $0819
            lda module_pages+2
            sta $081a
        """)
        select(1)
        run(774, word=True)
        check("restore Wide into the Run window through its existing caller", """
            lda module_pages
            +assert_a (>run_dll_end)-2
            lda execution_page_flags+fixed_execution_pages
            +assert_a (>run_dll_end)-2
            lda runnable_slots
            +assert_a %00000110
        """)
        check("short Editor overlay keeps the highest borrowed pair warm", """
            lda #phase_edit
            jsr overlay_load
            lda module_pages
            +assert_a (>run_dll_end)-2
            lda runnable_slots
            +assert_a %00000110
        """)
        run(774, word=True)
        build("invalid", 2)
        check("failed build reclaims borrowed code and keeps state and independent roots", """
            lda module_pages
            ora execution_page_flags+fixed_execution_pages
            +assert_a 0
            lda gates+2
            +assert_a >inactive_gate
            lda runnable_slots
            +assert_a %00000100
            lda near_vars
            +assert_a <774
            lda near_vars+1
            +assert_a >774
            lda current_slot
            +assert_a 1
            lda module_pages+1
            cmp $0819
            beq +
            jmp done
        +   lda module_pages+2
            cmp $081a
            beq +
            jmp done
        +
        """)
        run(774, word=True)

    unit_workflow(tmp, "DLL execution pages in the Run overlay", fixtures, scenario)


def extended_workflow(tmp):
    wide = (ROOT / "examples/wide.pas").read_text()
    fixtures = {
        "wide": wide,
        "cross": unit("Cross", "State.Next()").replace(": byte", ": word"),
        "caller": unit("Caller", "Wide.Tail() + Wide.Sum(2, 256)").replace(": byte", ": word"),
        "replacement": wide.replace("Tail := 16", "Tail := 32"),
        "bad": wide.replace("Tail := 16", "Tail := Missing.Read()"),
        "small": wide.replace("a + b + a + b + a + b", "a + b"),
        "other": wide.replace("unit Wide;", "unit Other;"),
        "third": wide.replace("unit Wide;", "unit Third;"),
        "fourth": wide.replace("unit Wide;", "unit Fourth;"),
        "fifth": wide.replace("unit Wide;", "unit Fifth;"),
        "heap": unit("HeapTest", "Heap.Alloc(4096)").replace(": byte", ": word"),
        "counters": unit("Counters", "State.Next() + Far.Next()").replace(": byte", ": word"),
        "target": unit("Target", "11"),
        "neighbor": unit("Neighbor", "22"),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("wide")
        check("v8 object and third export on page two", """
            lda magic+2
            +assert_a 8
            lda m_entry_pages
            +assert_a 4
            lda module_pages
            +assert_a >extended_ram
            lda module_extensions
            +assert_a 1
            lda m_size
            bne +
            jmp done
        +   cmp module_compact_size
            beq +
            jmp done
        +
        """)
        run(790, word=True)
        check("validator reads both adjacent code pages without staging", """
            lda #$a5
            ldy m_size
            sta object_extension,y
            lda #$5a
            sta cache_move_stage
            jsr validate_object
            bcc +
            jmp done
        +   lda cache_move_stage
            +assert_a $5a
            ldy m_size
            lda object_extension,y
            +assert_a $a5
        """)
        build("caller")
        run(790, word=True)
        for name in ("other", "third", "fourth"):
            build(name)
        check("four small extensions occupy two REU pages", """
            lda module_extensions+4
            +assert_a 4
        """)
        run(790, word=True)
        build("bad", 4)
        select(0)
        run(790, word=True)
        build("replacement")
        check("replacement gets a separate execution pair and reuses its REU page", """
            lda module_pages
            +assert_a >statement_workspace
            lda module_extensions
            +assert_a 1
            lda execution_page_flags+single_execution_pages
            +assert_a 0
            lda execution_page_flags+single_execution_pages+1
            +assert_a >statement_workspace
        """)
        check("park before rebuilding the transitive closure", "jsr park_library")
        select(1)
        run(32, word=True)
        select(4)
        run(790, word=True)
        check("remember the execution pair before shrinking the DLL", """
            lda module_pages
            sta $0818
        """)
        build("small")
        check("small replacement gives back its extension page", """
            lda module_extensions
            +assert_a 0
            lda magic+2
            +assert_a 7
            lda #(>run_dll_end)-2
            sec
            sbc $0818
            lsr
            tax
            lda execution_page_flags+fixed_execution_pages,x
            +assert_a 0
        """)
        run(274, word=True)
        build("fifth")
        run(790, word=True)
        build("heap")
        run(257, word=True)
        check("heap and the third extension use disjoint pages", """
            lda heap_counts
            +assert_a 16
            lda module_extensions+3
            +assert_a 3
        """)
        build("counters")
        check("park before fetching counter code and restoring the second extension", "jsr park_library")
        run(2, word=True)
        select(2)
        check("Other owns the second extension while counters are active", """
            lda module_extensions+2
            +assert_a 2
            lda module_pages+2
            +assert_a 0
        """)
        run(790, word=True)
        select(3)
        check("park the DLL backed by the third extension page", "jsr park_library")
        run(790, word=True)
        select(5)
        check("the first extension page restores an extended DLL", """
            lda module_extensions+5
            +assert_a 1
        """)
        run(790, word=True)
        check("poison both staging pages and mark unused execution padding", """
            jsr park_library
            lda #$a5
            sta object
            sta object_extension
            lda #$5a
            sta run_dll_end-1
        """)
        run(790, word=True)
        check("restore uses spare execution pages and transfers only the live prefix", """
            lda object
            +assert_a $a5
            lda object_extension
            +assert_a $a5
            lda run_dll_end-1
            +assert_a $5a
        """)
        check("corrupt only the extension page and park", """
            lda #5
            sta pending_slot
            jsr fetch_cached_object
            bcc +
            jmp done
        +   inc object_extension
            ldy module_compact_size+5
            lda #$90
            jsr transfer_extension
            jsr park_library
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
            lda module_pages+5
            +assert_a 0
        """)

        check("new session for a split operand", "jsr runtime_init\nbcc +\njmp done\n+")
        build("cross")
        check("bind an import operand split across the execution pages", """
            ldy #0
            lda #$ea
        -   sta object,y
            iny
            bne -
            lda #$20
            sta object+$fe
            lda #0
            sta object+$ff
            tay
        -   sta object_extension,y
            iny
            bne -
            lda #$60
            sta object_extension+1
            lda #$ff
            sta relocs
            lda #object_extended
            sta magic+2
            lda #4
            sta m_size
            ldx #$ff
            jsr link_with_saved_zp
            bcc +
            lda last_error
            sta $0810
            jmp done
        +
        """)
        run(1, word=True)
        check("park before restoring the split relocation directly", "jsr park_library")
        run(2, word=True)
        check("stage the full canonical object for the next publication", """
            lda #0
            sta pending_slot
            jsr fetch_cached_object
            bcc +
            jmp done
        +
        """)
        check("ordered relocations may use an opcode at the end of the earlier page", """
            lda #$20
            sta object+$fc
            sta object+$ff
            lda #0
            sta object+$fd
            sta object+$fe
            sta object_extension
            sta object_extension+1
            sta object_extension+3
            sta object_extension+4
            lda #$60
            sta object_extension+2
            lda #5
            sta m_size
            lda #2
            sta m_relocs
            lda #$fd
            sta relocs
            lda #1
            sta relocs+1
            lda #0
            sta relocs+2
            lda #rel_second_page|1
            sta relocs+3
            jsr validate_object
            bcc +
            jmp done
        +
        """)
        check("the same operands are rejected when their records reverse page order", """
            lda #0
            sta relocs
            lda #rel_second_page|1
            sta relocs+1
            lda #$fd
            sta relocs+2
            lda #1
            sta relocs+3
            jsr validate_object
            bcs +
            jmp done
        +
        """)
        check("a second-page operand cannot include the final RTS", """
            lda #0
            sta relocs
            lda #rel_second_page|1
            sta relocs+1
            lda #1
            sta m_relocs
            lda #4
            sta m_size
            lda #$60
            sta object_extension+1
            lda #0
            sta object_extension+2
            jsr validate_object
            bcs +
            jmp done
        +   lda #0
            sta pending_slot
            jsr fetch_cached_object
            bcc +
            jmp done
        +
        """)
        check("an extended object with a zero tail size uses exactly one full code page", """
            ldy #0
            lda #$ea
        -   sta object,y
            iny
            bne -
            lda #$a9
            sta object
            lda #$34
            sta object+1
            lda #$a2
            sta object+2
            lda #$12
            sta object+3
            lda #$60
            sta object+$fd
            lda #0
            sta object+$fe
            sta object+$ff
            sta m_size
            sta m_imports
            sta m_relocs
            lda #$5a
            sta cache_move_stage
            ldx #$ff
            jsr link_with_saved_zp
            bcc +
            jmp done
        +   lda cache_move_stage
            +assert_a $5a
            jsr park_library
        """)
        run(4660, word=True)

        check("new session for a corrupt cached width", "jsr runtime_init\nbcc +\njmp done\n+")
        build("target")
        build("neighbor")
        select(0)
        check("reject a wide header before it can DMA over a neighboring DLL", """
            jsr park_current
            lda #0
            sta pending_slot
            jsr cache_descriptor
            lda #<(magic+2)
            sta dma_c64
            sta dma_reu
            lda #object_extended
            sta magic+2
            lda #0
            sta dma_len+1
            lda #1
            sta dma_len
            lda #$90
            jsr dma
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
            lda execution_page_flags
            +assert_a 0
            lda module_pages+1
            +assert_a (>module_ram)+1
        """)
        select(1)
        run(22)

    unit_workflow(tmp, "two-page DLLs and extension capacity", fixtures, scenario)


def wide_tail_units(full=False):
    wide = (ROOT / "examples/wide.pas").read_text()
    if full:
        wide = wide.replace("a + b + a + b + a + b", " + ".join(["a", "b"] * 6))
    fixtures = {f"w{i}": wide.replace("unit Wide;", f"unit W{i};").replace("Tail := 16", f"Tail := {16 + i}")
                for i in range(9)}
    for i in range(1, 8):
        fixtures[f"w{i}"] = fixtures[f"w{i}"].replace(f"Tail := {16 + i}", f"Tail := {16 + i} + W{i-1}.Tail()")
    return fixtures


def high_run_overlay_workflow(tmp):
    fixtures = wide_tail_units()
    fixtures["broken"] = fixtures["w0"].replace("Tail := 16", "Tail :=")
    reserve_earlier_pairs = """
        jsr park_library
        ldx #fixed_execution_pages
        lda #$ff
    -   sta execution_page_flags,x
        inx
        cpx #banked_run_flags_end-high_run_pairs
        bne -
    """

    def scenario(check, build, run, select):
        check("cold start", "jsr runtime_init\nbcc +\njmp done\n+")
        build("w0")
        build("w1")
        check("a normal build does not fetch the high parser pages", """
            lda #phase_parse
            jsr overlay_load
            lda dma_reu+1
            +assert_a >parse_helpers_reu
            lda app_high_ram
            sta $0819
            lda high_run_end-1
            sta $081a
            lda choose_extension
            sta $081b
        """ + reserve_earlier_pairs)
        run(807, word=True)
        check("both high pairs ran code and marked the parser image for reload", """
            lda module_pages
            +assert_a >app_high_ram
            lda module_pages+1
            +assert_a (>app_high_ram)+2
            lda flow_fetch_end
            +assert_a end_parser_cache_descriptors
            lda choose_extension
            cmp $081b
            beq +
            jmp done
        +   lda #phase_edit
            jsr overlay_load
            lda module_pages
            +assert_a >app_high_ram
            lda module_pages+1
            +assert_a (>app_high_ram)+2
            jsr park_library
            lda flow_fetch_end
            +assert_a end_parser_cache_descriptors
        """)
        build("broken", 2)
        check("Parse restores the whole borrowed range after its DLLs were released", """
            lda dma_c64+1
            +assert_a >app_high_ram
            lda dma_reu+1
            +assert_a >parse_flow_reu
            lda dma_len+1
            +assert_a >(high_run_end-app_high_ram)
            lda flow_fetch_end
            +assert_a flow_parser_cache_descriptor
            lda app_high_ram
            cmp $0819
            bne fail_overlay
            lda high_run_end-1
            cmp $081a
            beq +
        fail_overlay:
            jmp done
        +   lda near_vars+state_width
            +assert_a <774
            lda near_vars+state_width+1
            +assert_a >774
        """)
        run(807, word=True)
        check("another Parse reuses its high pages after an ordinary Run", """
            lda #phase_parse
            jsr overlay_load
            lda dma_reu+1
            +assert_a >parse_helpers_reu
        """)
        check("reserve the earlier pairs again", reserve_earlier_pairs)
        run(807, word=True)
        build("broken", 2)
        check("Parse parks still-linked high DLLs before overwriting their pages", """
            lda module_pages
            ora module_pages+1
            ora runnable_slots
            +assert_a 0
            lda flow_fetch_end
            +assert_a flow_parser_cache_descriptor
            jsr park_library
        """)
        run(807, word=True)

    unit_workflow(tmp, "app-high DLL pairs and lazy Parse reload", fixtures, scenario)


def shared_extension_workflow(tmp):
    wide = (ROOT / "examples/wide.pas").read_text()
    leaves = {f"w{i}": wide.replace("unit Wide;", f"unit W{i};").replace("Tail := 16", f"Tail := {16 + i}")
              for i in range(8)}
    fixtures = wide_tail_units()
    fixtures["replacement"] = fixtures["w0"].replace("Tail := 16", "Tail := 32")
    fixtures["small"] = fixtures["replacement"].replace("a + b + a + b + a + b", "a + b")
    fixtures["bad_syntax"] = fixtures["replacement"].replace("Tail := 32", "Tail :=")
    leaves["full"] = wide.replace("unit Wide;", "unit Full;").replace(
        "a + b + a + b + a + b", " + ".join(["a", "b"] * 6))
    leaves["bad_full"] = leaves["full"].replace("Tail := 16", "Tail := Missing.Read()")
    initialize = "jsr runtime_init\nbcc +\njmp done\n+"

    def closure(check, build, run, select):
        check("initialize", initialize)
        for i in range(8):
            build(f"w{i}")
        check("eight tails occupy distinct halves and restore into fixed execution RAM", """
            ldx #7
        eight_cached_halves:
            txa
            clc
            adc #1
            cmp module_extensions,x
            beq +
            jmp done
        +   lda module_pages,x
            bne +
            txa
            pha
            jsr link_with_saved_zp
            bcc ++
            jmp done
        ++  pla
            tax
        +   dex
            bpl eight_cached_halves
        """)
        run(930, word=True)
        build("w8", 3)
        build("replacement")
        check("the replacement uses the statement workspace after Emit", """
            lda module_pages
            +assert_a >statement_workspace
        """)
        check("restore into the lookup pair before the parser reclamation test", """
            lda #>parse_lookup_ram
            ldy #>extended_end
            jsr park_execution_range
            ldx #0
            jsr park_slot
            ldx #single_execution_pages
        -   lda execution_page_flags,x
            pha
            lda #$ff
            sta execution_page_flags,x
            inx
            cpx #fixed_execution_pages-1
            bne -
            ldx #0
            jsr link_with_saved_zp
            bcc +
            jmp done
        +   ldx #fixed_execution_pages-2
        -   pla
            sta execution_page_flags,x
            dex
            cpx #single_execution_pages-1
            bne -
            lda module_pages
            +assert_a >parse_lookup_ram
            lda execution_page_flags+fixed_execution_pages-1
            +assert_a >parse_lookup_ram
        """)
        select(7)
        run(946, word=True)
        build("bad_syntax", 2)
        check("Parse parks the DLL before reloading its lookup and declaration pages", """
            lda module_pages
            +assert_a 0
            lda execution_page_flags+fixed_execution_pages-1
            +assert_a 0
        """)
        run(946, word=True)
        build("small")
        check("a narrow replacement can reuse the former pair's first page", """
            lda module_pages
            +assert_a (>parse_metadata_ram)-1
            lda execution_page_flags+4
            +assert_a (>parse_metadata_ram)-1
            lda execution_page_flags+5
            +assert_a 0
        """)
        build("replacement")
        check("leave one extra Parse pair unavailable to exercise BASIC RAM", """
            jsr park_library
            lda #$ff
            sta execution_page_flags+banked_run_flags+parse_helpers_pairs-1
        """)
        select(7)
        check("restore and run the chain starting with BASIC ROM mapped in", """
            ; The fixture runs under BASIC, so switch the port from low RAM.
            ldx #shadow_test_end-shadow_test_seed-1
        -   lda shadow_test_seed,x
            sta $0801,x
            dex
            bpl -
            jsr $0801
            bcc +
            jmp done
        +   +assert_a <946
            lda run_high
            +assert_a >946
            lda $081b
            and #1
            +assert_a 1
            jmp shadow_test_end
        shadow_test_seed:
            lda $01
            ora #1
            sta $01
            jsr run_current
            pha
            lda $01
            sta $081b
            and #$fe
            sta $01
            pla
            rts
        shadow_test_end:
            !if shadow_test_end-shadow_test_seed > test_body_ram-$0801 {
                !error "BASIC-shadow test trampoline overlaps its caller"
            }
        """)
        check("all eight gates were restored across three borrowed regions", """
            lda runnable_closures+7
            +assert_a $ff
            !for borrowed_case, 0, run_execution_pairs-1 {
                lda module_pages+borrowed_case
                +assert_a (>run_dll_end)-2-2*borrowed_case
            }
            !for borrowed_case, run_execution_pairs, max_modules-2 {
                lda module_pages+borrowed_case
                +assert_a (>parse_helpers_ram)+2*(borrowed_case-run_execution_pairs)
            }
            lda module_pages+max_modules-1
            +assert_a >compiler_high_ram
            lda #0
            sta execution_page_flags+banked_run_flags+parse_helpers_pairs-1
            lda $01
            and #1
            +assert_a 0
        """)
        check("Editor parks just the two overlapping pairs in the closure", """
            lda #phase_edit
            jsr overlay_load
            lda module_pages
            +assert_a (>run_dll_end)-2
            lda module_pages+1
            ora module_pages+2
            +assert_a 0
            lda module_pages+3
            +assert_a >parse_helpers_ram
            lda module_pages+max_modules-1
            +assert_a >compiler_high_ram
            lda runnable_slots
            +assert_a 0
        """)
        run(946, word=True)
        build("bad_syntax", 2)
        check("failed parse parks the window and banked pairs and preserves the library", """
            lda module_pages
            ora module_pages+1
            ora module_pages+2
            ora module_pages+3
            ora module_pages+4
            ora module_pages+5
            ora module_pages+6
            ora module_pages+7
            +assert_a 0
            lda #0
            !for parser_case_flag, banked_run_flags, banked_run_flags_end-1 {
                ora execution_page_flags+parser_case_flag
            }
            +assert_a 0
        """)
        run(946, word=True)

    def fragmented(check, build, run, select):
        check("start a fresh session for fragmented cache space", initialize)
        for i in range(8):
            build(f"w{i}")
        for i in (1, 3, 5, 7):
            select(i)
            check("drop an upper half without moving its neighbor", "jsr unload_current\nbcc +\njmp done\n+")
        build("bad_full", 4)
        check("failed binding preserves the compact neighbor and its planned destination", """
            lda pending_move_to
            +assert_a 4
            lda module_extensions
            +assert_a 1
            lda module_extensions+1
            +assert_a 0
        """)
        build("full")
        check("full extension consumes a reclaimed pair and the neighbor moves", """
            lda module_extensions
            +assert_a 4
            lda module_extensions+1
            +assert_a 1
            lda module_compact_size+1
            +assert_a 0
            lda module_extensions+2
            +assert_a 3
            jsr park_library
        """)
        run(1564, word=True)
        select(0)
        run(790, word=True)
        select(2)
        run(792, word=True)

    unit_workflow(tmp, "eight wide DLLs with a live dependency chain", fixtures, closure)
    unit_workflow(tmp, "fragmented REU extensions", leaves, fragmented)

    full = wide_tail_units(full=True)
    full["bad_w7"] = full["w7"].replace("W6.Tail()", "Missing.Tail()")
    full["compact_w7"] = fixtures["w7"]
    # The root uses 21 terms and five statements. Add two private, dead bodies.
    spare_loops = "; ".join(
        "while 1 = 1 do begin " + "; ".join(["break"] * count) + " end"
        for count in (50, 49, 49)
    )
    full_source = full["w7"].replace(
        "var n: word;\n",
        "var n: word;\nfunction Ghost: word; begin Ghost := "
        + "+".join(["1"] * (TERM_CAPACITY - 27)) + " end;\n"
        + f"procedure Spare; begin {spare_loops} end;\n",
        1,
    )
    full["long_w7"] = full_source.rjust(5375)
    full["too_many_terms_w7"] = full_source.replace("Ghost := ", "Ghost := " + "1+" * 28, 1).rjust(5375)

    def overflow(check, build, run, select):
        def prepare_full_source():
            check("claim the full source buffer before loading it", """
                lda #phase_edit
                jsr overlay_load
                jsr park_source_pairs
                lda #<source_limit
                sta edit_length
                lda #>source_limit
                sta edit_length+1
            """)

        check("initialize", initialize)
        for slot in range(8):
            build(f"w{slot}")
            check(f"slot {slot} owns a full extension", f"""
                lda module_extensions+{slot}
                +assert_a {2*slot+1 if slot < 4 else 'overflow_extension'}
                lda module_compact_size+{slot}
                +assert_a 0
            """)
        build("w8", 3)
        check("park the full chain", "jsr park_library")
        run(1704, word=True)
        build("bad_w7", 4)
        check("park after rejected replacement", "jsr park_library")
        run(1704, word=True)
        build("compact_w7")
        check("reuse the private overflow page with a compact prefix", """
            lda module_extensions+7
            +assert_a overflow_extension
            lda module_compact_size+7
            bne +
            jmp done
        +   jsr park_library
        """)
        run(930, word=True)
        build("w7")
        check("park the restored full chain", "jsr park_library")
        run(1704, word=True)
        prepare_full_source()
        build("long_w7")
        check("a full source buffer fills the compiler tables with eight wide DLLs", """
            lda term_count
            +assert_a max_terms
            lda statement_count
            +assert_a max_statements
            lda source_parked
            +assert_a 1
            lda module_count
            +assert_a max_modules
            jsr park_library
        """)
        run(1704, word=True)
        prepare_full_source()
        build("too_many_terms_w7", 3)
        run(1704, word=True)

    unit_workflow(tmp, "eight full REU extensions and a 5,375-byte source", full, overflow,
                  cycle_limit=12_000_000)

    def bankless(check, build, run, select):
        check("initialize without an owned compiler bank", """
            lda #1
            sta host_reu_bank
            lda #>readyos_tail
            sta host_reu_page
            jsr runtime_init
            bcc +
            jmp done
        +   lda parser_helpers_bank
            +assert_a $ff
        """)
        for slot in range(4):
            build(f"w{slot}")
        build("w4", 3)
        check("park the existing full DLLs", "jsr park_library")
        run(1618, word=True)

    unit_workflow(tmp, "bankless ReadyOS full extension limit", full, bankless,
                  image=ROOT / "build/runtimepascal-readyos.prg", cycle_limit=8_000_000)


def packed_relocation_workflow(tmp):
    calls = (ROOT / "examples/callmany.pas").read_text()
    helpers = ("function A: byte; function B: byte; function C: byte; function D: byte; "
               "implementation function A: byte; begin A := 1 end; "
               "function B: byte; begin B := 2 end; function C: byte; begin C := 3 end; "
               "function D: byte; begin D := 4 end; end.")
    imports = [f"{unit}.{name}()" for unit in ("Bits", "Other") for name in "ABCD"]
    expr = " + ".join(imports + ["Bits.A()"] * 11)
    fixtures = {
        "calls": calls,
        "bits": "unit Bits; interface " + helpers,
        "other": "unit Other; interface " + helpers,
        "crowded": unit("Crowded", expr),
        "overflow": unit("Packed", " + ".join(["Bits.A()"] * 23)),
        "wide": unit("Packed", " + ".join(["Bits.A()"] * 22)),
    }

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        build("calls")
        check("33 relocations in a one-page object", """
            lda magic+2
            +assert_a object_packed
            lda m_relocs
            +assert_a 33
            lda m_size
            +assert_a 103
            lda imports
            +assert_a 1
            lda imports+1
            +assert_a rel_local_call
            jsr run_current
            bcc +
            jmp done
        +   lda run_type
            +assert_a type_procedure
        """)
        build("bits")
        build("other")
        build("crowded", 3)
        build("wide")
        check("64 relocations across two code pages", """
            lda magic+2
            +assert_a object_packed_extended
            lda m_relocs
            +assert_a 64
            lda m_imports
            +assert_a 1
        """)
        run(22)
        build("overflow", 3)
        run(22)
        check("park, then validate and link the packed object", "jsr park_library")
        run(22)
        check("reject a relocation table outside the metadata page", """
            lda #8
            sta m_imports
            lda #33
            sta m_relocs
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(22)

    unit_workflow(tmp, "packed relocation tables", fixtures, scenario)


def expanded_import_fixtures():
    def library(name, value):
        names = ("One", "Two", "Three")
        interface = " ".join(f"procedure {symbol};" for symbol in names)
        body = " ".join(f"procedure {symbol}; begin n := n + {value} end;"
                        for symbol in names)
        return (f"unit {name}; interface {interface} function Read: byte; implementation "
                f"var n: byte; {body} function Read: byte; begin Read := n end; end.")

    targets = [f"{library_name}.{symbol}" for library_name in ("First", "Second", "Third")
               for symbol in ("One", "Two", "Three")]
    aliases = " ".join(f"procedure Alias{i}; external {target};"
                       for i, target in enumerate(targets))
    calls = "; ".join(f"Alias{i}" for i in range(9))
    small = ("unit Client; interface function Value: byte; implementation "
             f"{aliases} function Read: byte; external Third.Read; "
             f"function Value: byte; begin {calls}; Value := Read() end; end.")
    wide = small.replace("interface function Value: byte;",
                         "interface function Value: byte; function Pad(n: word): word;")
    wide = wide.removesuffix("end.") + ("function Pad(n: word): word; begin Pad := " +
                                      " + ".join(["n"] * 13) + " end; end.")
    def with_initializers(source):
        return source.replace("implementation ", "implementation var Seed: byte = 8; "
                              "var Remote: reu byte = 2; " +
                              " ".join(f"var Idle{i}: word = 9;" for i in range(6)) + " ", 1).replace(
                                  "Value := Read()", "Alias0; " * 17 + "Value := Read() + Seed + Remote")

    return {
        "first": library("First", 1),
        "second": library("Second", 2),
        "third": library("Third", 3),
        "replacement": library("Third", 7),
        "client": small,
        "wide": wide,
        "too_many": small.replace("Value := Read()", "Value := Read() + First.Read()"),
        "full_page": small.replace("Value := Read()", "Alias0; " * 5 + "Value := Read()"),
        "compact": small.replace("Value := Read()", "Alias0; " * 6 + "Value := Read()"),
        "missing_compact": small.replace("Value := Read()", "Alias0; " * 6 + "Value := Read()")
                                .replace("Third.Read", "Third.Bad_Name"),
        "compact_wide": wide.replace("Value := Read()", "Alias0; " * 6 + "Value := Read()"),
        "sparse": with_initializers(small),
        "sparse_wide": with_initializers(wide),
        "compact_full": wide.replace("Value := Read()", "Alias0; " * 27 + "Value := Read()")
                            .replace(" + ".join(["n"] * 13), "n"),
        "overflow": small.replace("Value := Read()", "Alias0; " * 28 + "Value := Read()"),
    }

def expanded_import_workflow(tmp):
    fixtures = expanded_import_fixtures()

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name in ("first", "second", "third"):
            build(name)
        build("client")
        check("ten typed imports use the expanded format", """
            lda magic+2
            +assert_a object_more_imports
            lda m_imports
            +assert_a 10
            lda m_relocs
            +assert_a 10
            lda meta+$e3
            +assert_a 1
            lda meta+$f5
            +assert_a 10
        """)
        run(9)
        build("overflow", 3)
        run(18)
        build("full_page")
        check("relocation table ends exactly at the page boundary", """
            lda m_relocs
            +assert_a 15
            lda meta+$ff
            +assert_a 10
        """)
        run(27)
        build("replacement")
        select(3)
        run(21)
        build("compact")
        check("shared unit names leave room for the sixteenth relocation", """
            lda magic+2
            +assert_a object_unit_names
            lda m_imports
            +assert_a 10
            lda m_relocs
            +assert_a 16
            lda unit_name_count
            +assert_a 3
            lda imports+25
            +assert_a 0
            lda imports+115
            +assert_a 2
        """)
        run(42)
        build("missing_compact", 4)
        offset = fixtures["missing_compact"].index("Value := Read()") + len("Value := ")
        check("compact binding error records the expanded name and alias use", f"""
            lda magic+2
            +assert_a object_unit_names
            lda error_at
            +assert_a <{offset}
            lda error_at+1
            +assert_a >{offset}
            lda link_error_reason
            +assert_a import_export_missing
            ldx #0
        -   lda link_error_name,x
            cmp expected_import,x
            beq +
            jmp done
        +   inx
            cmp #0
            bne -
            jmp +
        expected_import: !text "THIRD.BAD_NAME",0
        +
        """)
        build("wide")
        check("expanded imports with two code pages", """
            lda magic+2
            +assert_a object_more_imports_extended
            lda m_imports
            +assert_a 10
            jsr park_library
        """)
        run(63)
        check("reject ten imports under an older object version", """
            lda #object_packed_extended
            sta magic+2
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(84)
        build("compact_wide")
        check("compact imports with two code pages", """
            lda magic+2
            +assert_a object_unit_names_extended
            jsr park_library
        """)
        run(105)
        check("invalid compact unit ID fails before publication", """
            lda #3
            sta imports+25
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(126)
        build("compact_full")
        check("37 relocations fit with ten imports across three units", """
            lda m_relocs
            +assert_a 37
            lda meta+$fe
            +assert_a 10
        """)
        run(147)
        build("overflow", 3)
        run(168)

    # This workflow includes cold editor cache construction.
    unit_workflow(tmp, "ten typed DLL imports", fixtures, scenario, cycle_limit=7_250_000)

    def sparse_scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name in ("first", "second", "third"):
            build(name)
        build("sparse")
        check("initializers fit beyond the full-image relocation boundary", """
            lda magic+2
            +assert_a object_sparse_initial
            lda initial_count
            +assert_a 2
            lda meta+$f9
            +assert_a 0
            lda meta+$fa
            +assert_a 8
            lda meta+$fc
            +assert_a state_width+2
            lda meta+$fd
            +assert_a 2
        """)
        run(19)
        check("canonical publication expands sparse initializers over stale scratch", """
            lda #$a5
            ldx #2*state_width-1
        -   sta initial_work,x
            dex
            bpl -
            ldx #$ff
            jsr link_with_saved_zp
            bcc +
            jmp done
        +   lda initial_work
            +assert_a 8
            lda initial_work+state_width+2
            +assert_a 2
            lda initial_work+2*state_width-1
            +assert_a 0
        """)
        check("reject invalid, repeated, and overlapping initializer records", """
            lda #2*state_width
            sta meta+$fc
            jsr relocation_layout
            bcs +
            jmp done
        +   lda #1
            sta meta+$fc
            jsr relocation_layout
            bcs +
            jmp done
        +   lda #0
            sta meta+$fc
            jsr relocation_layout
            bcs +
            jmp done
        +   lda #state_width+2
            sta meta+$fc
            lda #34
            sta m_relocs
            jsr relocation_layout
            bcc +
            jmp done
        +   inc m_relocs
            jsr relocation_layout
            bcs +
            jmp done
        +   lda #max_vars+1
            sta initial_count
            jsr relocation_layout
            bcs +
            jmp done
        +
        """)
        check("restore sparse object from its canonical cache", "jsr park_library")
        run(28)
        build("sparse_wide")
        check("sparse two-page object uses the adjacent version", """
            lda magic+2
            +assert_a object_sparse_initial+1
            jsr park_library
        """)
        run(37)


    unit_workflow(tmp, "sparse variable initializers", fixtures, sparse_scenario)


def many_import_fixtures():
    targets = [f"{unit_name}.{name}" for unit_name in ("First", "Second", "Third")
               for name in ("One", "Two", "Three", "Four")]
    aliases = " ".join(f"procedure Alias{i}; external {target};"
                       for i, target in enumerate(targets))
    calls = "; ".join(f"Alias{i}" for i in range(len(targets)))
    client = ("unit Client; interface function Value: byte; implementation "
              f"{aliases} function Read: byte; external Fourth.Read; "
              f"function Value: byte; begin {calls}; Value := Read() end; end.")
    libraries = {}
    for unit_name in ("First", "Second", "Third", "Fourth"):
        declarations = " ".join(f"procedure {name};" for name in ("One", "Two", "Three", "Four"))
        bodies = " ".join(f"procedure {name}; begin n := n + 1 end;"
                          for name in ("One", "Two", "Three", "Four"))
        if unit_name == "Fourth":
            declarations = "procedure One; function Read: byte; procedure Extra;"
            bodies = ("procedure One; begin n := n + 1 end; "
                      "function Read: byte; begin Read := n + 7 end; procedure Extra; begin end;")
        libraries[unit_name.lower()] = (f"unit {unit_name}; interface {declarations} "
                                        f"implementation var n: byte; {bodies} end.")
    extra_alias = ("procedure Alias12; external Fourth.One; "
                   "function Read: byte; external Fourth.Read;")
    pad = "function Pad(n: word): word;"
    wide = client.replace("interface function Value: byte;", f"interface function Value: byte; {pad}")
    wide = wide.removesuffix("end.") + f"{pad} begin Pad := " + " + ".join(["n"] * 13) + " end; end."
    return {
        **libraries,
        "client": client,
        "branched": client.replace("implementation ", "implementation var Flag: byte; ", 1).replace(
            "Value := Read()", "if 1 = 1 then Flag := 3 else Flag := 255; Value := Read() + Flag"
        ),
        "wide": wide,
        "full": client.replace("Value := Read()", "Alias11; " * 5 + "Value := Read()"),
        "overflow": client.replace("Value := Read()", "Alias11; " * 6 + "Value := Read()"),
        "extra_alias": client.replace("function Read: byte; external Fourth.Read;", extra_alias),
        "extra_import": client.replace("Value := Read()", "Fourth.Extra; Value := Read()"),
    }


def many_import_workflow(tmp):
    fixtures = many_import_fixtures()

    def scenario(check, build, run, select):
        check("initialize", "jsr runtime_init\nbcc +\njmp done\n+")
        for name in ("first", "second", "third", "fourth"):
            build(name)
        build("client")
        check("thirteen explicit aliases and matching typed imports", """
            lda magic+2
            +assert_a object_many_imports
            lda m_imports
            +assert_a 13
            lda unit_name_count
            +assert_a 4
            lda m_relocs
            +assert_a 13
            lda meta+$d1
            +assert_a 3
        """)
        run(7)
        build("branched")
        check("branch emission reuses the thirteen-alias workspace", """
            lda m_imports
            +assert_a 13
            jsr park_library
        """)
        run(10)
        build("full")
        check("18 relocations fill the available compact table", """
            lda m_relocs
            +assert_a 18
            lda meta+$fe
            +assert_a 13
        """)
        run(7)
        build("overflow", 3)
        build("extra_alias", 3)
        build("extra_import", 3)
        build("wide")
        check("two-page thirteen-import object", """
            lda magic+2
            +assert_a object_many_imports_extended
            jsr park_library
        """)
        run(7)
        check("v18 cannot advertise thirteen imports", """
            lda #object_unit_names_extended
            sta magic+2
            ldx #$ff
            jsr link_with_saved_zp
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
        """)
        run(7)

    unit_workflow(tmp, "thirteen typed DLL imports", fixtures, scenario)


def capacity_workflow(tmp):
    def word(name, expression):
        return unit(name, expression).replace(": byte", ": word")

    body = "n := 255; " + "n := n + 1; " * 18 + "Value := n"
    large = (f"unit Large; interface function Value: word; implementation var n: word; "
             f"function Value: word; begin {body} end; end.")
    exact = ("unit Exact; interface function Value: word; implementation var n: word; "
             "var flag: byte; function Value: word; begin n := 255; "
             + "n := n + 1; " * 29 + "flag := 1; Value := n end; end.")
    args_at_end = ("unit Args; interface function Value: word; implementation "
                   "function Pick(a: word; b: word; c: word): word; begin Pick := a + b + c end; "
                   "function Value: word; begin Value := " +
                   " + ".join(["1"] * 153 + ["0"] * (TERM_CAPACITY - 160) +
                              ["Pick(256, 512, 1024)"]) + " end; end.")
    high_call_keys = ("unit Keys; interface function Value: word; implementation "
                      "function Ghost: word; begin Ghost := " + "Far.Read() + " * 78 +
                      "Far.Read() end; function Value: word; begin Value := State.Read() end; end.")
    fixtures = {
        "large": large.rjust(2047),
        "exact": exact,
        "args": args_at_end,
        "keys": high_call_keys,
        "overflow": word("Large", "+".join(["1"] * (TERM_CAPACITY + 1))),
        "fold": word("Large", "65535 + 65535 + 7 + State.Next() + 255 + 2"),
    }

    def scenario(check, build, run, select):
        check("initialize with dirty compiler scratch", """
            jsr runtime_init
            bcc +
            jmp done
        +   ldx #parser_scratch_end-cursor-1
            lda #$ff
        -   sta cursor,x
            dex
            bpl -
            ldx #emitter_scratch_end-phase_scratch-1
        -   sta phase_scratch,x
            dex
            bpl -
        """)
        build("large")
        check("18 increments fit in one DLL page", "lda m_size\n+assert_a 163")
        run(273, word=True)
        check("park large DLL", "jsr park_library")
        run(273, word=True)
        build("overflow", 3)
        run(273, word=True)
        build("args")
        run(1945, word=True)
        build("keys")
        run(0, word=True)
        check("only the reachable key is interned", "lda m_imports\n+assert_a 1")
        build("fold")
        run(263, word=True)
        check("second standalone session reuses seeds", """
            jsr runtime_init
            bcc +
            jmp done
        +   lda module_count
            +assert_a 0
        """)
        build("large")
        run(273, word=True)
        for dirty in (0xA5, 0x5A):
            check(f"fill unused extension with {dirty:02X} before build", f"""
                ldy #0
                lda #{dirty}
            -   sta object_extension,y
                iny
                bne -
            """)
            build("exact")
            check("exactly 256 emitted bytes serialize with a zero extension", """
                lda magic+2
                +assert_a object_packed_extended
                lda m_size
                +assert_a 0
                ldy #0
            -   lda object_extension,y
                +assert_a 0
                iny
                bne -
            """)
            check("the empty extension owns neither REU nor execution pages", """
                ldx current_slot
                lda module_extensions,x
                +assert_a 0
                lda module_compact_size,x
                +assert_a implicit_extension
                lda module_pages,x
                cmp #>extended_ram
                bcc +
                jmp done
            +
            """)
            if dirty == 0xA5:
                check("preserve both fingerprint bytes", """
                    lda checksum
                    sta $0818
                    lda checksum+1
                    sta $0819
                """)
        check("the rebuilt exact-page object has the same fingerprint", """
            lda checksum
            cmp $0818
            bne +
            lda checksum+1
            cmp $0819
            beq ++
        +   jmp done
        ++  jsr park_library
            lda #$5a
            sta module_ram+$100
            sta module_ram+$1ff
        """)
        run(284, word=True)
        check("restoring only one page leaves the adjacent page untouched", """
            ldx current_slot
            lda module_pages,x
            +assert_a >module_ram
            lda execution_page_flags+1
            +assert_a 0
            lda module_ram+$100
            +assert_a $5a
            lda module_ram+$1ff
            +assert_a $5a
        """)
        check("a corrupt header cannot widen an implicit extension", """
            jsr park_current
            lda current_slot
            sta pending_slot
            jsr cache_descriptor
            lda #<m_size
            sta dma_c64
            sta dma_reu
            lda #0
            sta dma_len+1
            lda #1
            sta dma_len
            sta m_size
            lda #$90
            jsr dma
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
            ldx current_slot
            lda module_pages,x
            +assert_a 0
            lda module_ram+$100
            +assert_a $5a
        """)

    unit_workflow(tmp, "larger source and DLL bodies", fixtures, scenario)


def main():
    fixtures = {name: (ROOT / "examples" / f"{name}.pas").read_text()
                for name in ("a", "b", "c", "d", "d2")}
    fixtures |= {
        "caller": unit("E", "D.Value() + D.Value()"),
        "a2": unit("a", "34"),
        "a_cycle": unit("A", "C.Value() + E.Value()"),
        "a_self": unit("A", "A.Value()"),
        "d_absent": unit("d", "M.Value()"),
        "d_typo": unit("d", "A.Wrong()"),
        "d_changed_exports": unit("D", "200", "Other"),
        "d_oob": unit("D", "256"),
        "d_wrap": unit("F", "255 + 2"),
        "d_invalid": unit("D", "1").replace("implementation", "implementationX"),
        "d_trailing": unit("D", "1") + "oops",
        "edge": unit("D", "9").ljust(255),
        "g": unit("G", "4"),
        "h": unit("H", "5"),
        "too_many": unit("I", "6"),
        "after_full": unit("D", "42"),
        "overflow": unit("D", "+".join(["A.V()"] * 25), "V"),
    }
    steps, calls, offsets, payload = [], [], {}, bytearray()

    def check(label, asm):
        steps.append(label)
        calls.extend([f"test_check_{len(steps)}:", f"lda #{len(steps)}", "sta $0811", asm])

    check("REU init", "jsr runtime_init\nbcc +\njmp done\n+")
    check("empty runtime", "jsr run_current\nbcs +\njmp done\n+ lda last_error\n+assert_a 5")

    def build(name, error=0):
        status_check = "bcs" if error else "bcc"
        value = fixtures[name].encode("ascii") + b"\0"
        if name not in offsets:
            offsets[name] = FIXTURE_REU + len(payload)
            payload.extend(value)
        check(f"build {name}: expect {error}", f"""
            +fixture_dma source, {offsets[name]}, {len(value)}, $91
            jsr build_current
            {status_check} +
            lda last_error
            sta $0810
            lda error_at
            sta $0812
            jmp done
        +   lda last_error
            +assert_a {error}
        """)

    def run(value):
        check(f"run: {value}", f"jsr run_current\nbcc +\njmp done\n+\n+assert_a {value}")

    def run_slot(slot, value):
        check(f"run stable slot {slot}: {value}", f"""
            ldx #{slot}
            jsr ensure_resident
            bcc +
            jmp done
        +   jsr gates+3*max_exports*{slot}
            +assert_a {value}
        """)

    def cached(slot, expectations):
        checks = "\n".join(f"lda $5800+{(offset + 256) % 512}\n+assert_a {value}"
                           for offset, value in expectations.items())
        check(f"read canonical REU cache for slot {slot}", f"""
            lda #0
            sta dma_c64
            sta dma_reu
            sta dma_reu+2
            sta dma_len
            lda #$58
            sta dma_c64+1
            lda #cache_first_page+2*{slot}
            sta dma_reu+1
            lda #2
            sta dma_len+1
            lda #$91
            jsr dma
            {checks}
        """)

    # Replay ordinary PETSCII input through the resident shell and editor.
    keyboard = fixtures["a"].upper().replace("\n", "\r").encode("ascii")
    keyboard_offset = FIXTURE_REU + len(payload)
    payload.extend(keyboard + b"X\x14\0")
    check("edit A through KERNAL keyboard buffer", f"""
        keys = cache_move_stage
        +fixture_dma keys, {keyboard_offset}, {len(keyboard)+3}, $91
        lda #0
        sta $0818
    -   ldy $0818
        lda keys,y
        beq +
        sta $0277
        lda #$88
        sta $0278
        lda #2
        sta $c6
        jsr shell_poll
        inc $0818
        ldy $0818
        lda keys,y
        bne -
    +   lda edit_length
        +assert_a {len(keyboard)}
        lda #$85
        sta $0277
        lda #$86
        sta $0278
        lda #$88
        sta $0279
        lda #3
        sta $c6
        jsr shell_poll
        lda last_error
        +assert_a 0
        lda active_overlay
        +assert_a phase_run
    """)
    run(10)
    build("b")
    run(12)
    build("c")
    run(9)
    build("d")
    run(32)
    check("source builds omit unused code bytes from cache transfers", """
        lda module_compact_size+3
        +assert_a 33
        lda #3
        sta pending_slot
        jsr cache_descriptor
        inc dma_c64+1
        inc dma_reu+1
        lda #$ff
        sta dma_reu
        sta dma_c64
        lda #1
        sta dma_len
        lda #0
        sta dma_len+1
        lda #$a5
        sta object+255
        lda #$90
        jsr dma
        lda #$5a
        sta object+255
        jsr fetch_cached_object
        bcc +
        jmp done
    +   lda object+255
        +assert_a $5a
        lda checksum
        cmp module_sum+3
        beq +
        jmp done
    +   lda checksum+1
        cmp module_sum_hi+3
        beq +
        jmp done
    +
    """)
    check("one-page validation reads canonical bytes without restaging code", """
        lda #$02
        sta cache_move_stage
        jsr validate_object
        bcc +
        jmp done
    +   lda cache_move_stage
        +assert_a $02
    """)
    # Check zero import operands and an unpatched local relocation word.
    cached(3, {0: 0x20, 1: 0, 2: 0, 12: 0x6D, 13: 31, 14: 0,
                  256: ord("R"), 259: 33, 261: 3, 262: ord("d")})
    build("caller")
    run(64)
    build("d2")
    run(33)
    run_slot(4, 66)
    check("D moved to a free page", "lda module_pages+3\n+assert_a >var_names")
    check("the restored caller can take D's previous page", """
        lda module_pages+4
        +assert_a $63
        lda execution_page_flags+3
        +assert_a $63
        lda execution_page_flags+4
        +assert_a >var_names
    """)
    build("a2")
    run(34)
    run_slot(4, 162)
    build("a_self", 4)
    check("the replacement cannot bind to its own published gate", """
        lda link_error_reason
        +assert_a import_self_reference
    """)
    build("a_cycle", 4)
    cycle_offset = fixtures["a_cycle"].index("E.Value")
    check("cycle reports the transitive import after the unrelated one", f"""
        lda link_error_reason
        +assert_a import_dependency_cycle
        lda link_error_name
        +assert_a 'E'
        lda error_at
        +assert_a {cycle_offset}
        lda source_diagnostic
        +assert_a 1
    """)
    run(34)
    run_slot(4, 162)
    for name, error in [("d_absent", 4), ("d_typo", 4),
                        ("d_changed_exports", 4), ("d_oob", 3), ("d_invalid", 2),
                        ("d_trailing", 2), ("overflow", 3)]:
        build(name, error)
        run(34)                   # failed build leaves selection alone
        run_slot(4, 162)
    cached(3, {262: ord("d"), 272: ord("v"), 312: ord("c")})
    check("park library and overwrite old code pages", """
        jsr park_library
        ldx #execution_pages-1
    -   lda execution_page_flags,x
        +assert_a 0
        dex
        bpl -
        lda module_count
        +assert_a 5
        lda current_slot
        +assert_a 0
        ldy #0
        lda #$02
    -   !for page, 0, single_execution_pages-1 {
            sta module_ram+page*$100,y
        }
        iny
        bne -
        jsr gates+3*max_exports*4
        bcs +
        jmp done
    +   +assert_a err_cache
    """)
    # D is recompiled while A, B and C offer only their registered exports.
    build("d2")
    check("link reused a released page without activating imports", """
        lda module_pages+3
        +assert_a $60
        lda module_pages+0
        +assert_a 0
        lda module_pages+1
        +assert_a 0
        lda module_pages+2
        +assert_a 0
    """)
    run(81)
    check("unrelated E remains parked after running D", "lda module_pages+4\n+assert_a 0")
    check("run preexisting E through restored dependencies", "lda #4\nsta current_slot")
    run(162)
    check("cache restore rejects a changed dependency mask", """
        jsr park_library
        lda module_deps+3
        pha
        lda #0
        sta module_deps+3
        ldx #3
        jsr link_with_saved_zp
        bcs +
        jmp done
    +   lda last_error
        +assert_a err_cache
        lda module_pages+3
        +assert_a 0
        pla
        sta module_deps+3
    """)
    run(162)
    for field in ("module_providers", "module_heap_providers"):
        check(f"cache restore rejects a changed {field} mask", f"""
            jsr park_library
            lda {field}+3
            pha
            eor #1
            sta {field}+3
            jsr run_current
            bcs +
            jmp done
        +   lda last_error
            +assert_a err_cache
            lda module_pages+3
            +assert_a 0
            lda runnable_slots
            +assert_a 0
            pla
            sta {field}+3
        """)
    run(162)
    check("corrupt cached D, then park", """
        lda #3
        sta pending_slot
        jsr cache_descriptor
        inc dma_c64+1
        inc dma_reu+1
        lda #1
        sta dma_len
        lda #0
        sta dma_len+1
        lda #2
        sta object
        lda #$90
        jsr dma
        jsr park_library
        jsr run_current
        bcs +
        jmp done
    +   lda last_error
        +assert_a err_cache
        lda runnable_slots
        +assert_a 0
        lda module_pages+3
        +assert_a 0
        lda current_slot
        +assert_a 4
    """)
    build("d2")                   # repair the cache without recompiling E
    check("select same E after cache repair", "lda #4\nsta current_slot")
    run(162)
    build("d_wrap")
    run(1)
    build("edge")
    run(9)
    run_slot(4, 18)
    build("g")
    build("h")
    build("too_many", 3)
    run(5)
    build("after_full")
    run(42)
    run_slot(4, 84)
    body = f"""
        !cpu 6510
        !source "build/runtimepascal.sym"
        test_body_ram = ${LONG_TEST_BODY:04x}
        {fixture_dma_macro}
        !macro assert_a .wanted {{
            cmp #.wanted
            beq +
            jmp fixture_assert_failed
        +
        }}
        {standalone_harness}
        lda #$ff
        sta $0810
        lda #0
        sta $0811
        sta $0812
        {chr(10).join(calls)}
        lda #0
        sta $0810
        sta $0811
    done: jmp done
    """
    with tempfile.TemporaryDirectory(prefix="runtimepascal-") as folder:
        tmp = Path(folder)
        actual, stage, offset = execute(tmp, body, reu=True, entry=STANDALONE_TEST_ENTRY,
                                        fixtures=payload, split_workflow=True)
        if actual or stage:
            label = steps[stage-1] if 1 <= stage <= len(steps) else "unknown"
            raise AssertionError(f"stage {stage} ({label}), actual {actual:02x}, offset {offset}")
        print(f"VICE 128 KiB REU: {len(steps)} native workflow checks passed")
        absent = """
            !source "build/runtimepascal.sym"
            * = $c900
            cld
            jsr runtime_init
            bcs +
            lda #$ff
            bne ++
        +   lda last_error
        ++  sta $0810
            lda #0
            sta $0811
            sta $0812
        done: jmp done
        """
        assert execute(tmp, absent, reu=False) == bytes([1, 0, 0])
        print("VICE without REU: initialization rejects the missing device")
        packed_boot_workflow(tmp)
        packed_boot_workflow(tmp, hosted=True)
        hosted_workflow(tmp, fixtures["a"])
        readyos_workspace_workflow(tmp)
        parser_helper_workflow(tmp)
        parser_lookup_page_workflow(tmp)
        ninth_source_page_workflow(tmp)
        source_extension_workflow(tmp)
        expanded_terms_workflow(tmp)
        paged_terms_workflow(tmp)
        paged_statements_workflow(tmp)
        assembly_header_workflow(tmp)
        assembly_header_transfer_workflow(tmp)
        assembly_emit_transfer_workflow(tmp)
        assembly_instruction_workflow(tmp)
        assembly_call_reachability_workflow(tmp)
        assembly_routine_address_workflow(tmp)
        assembly_named_data_workflow(tmp)
        assembly_discarded_grammar_workflow(tmp)
        assembly_public_signature_workflow(tmp)
        assembly_opcode_workflow(tmp)
        assembly_symbol_workflow(tmp)
        assembly_relocation_workflow(tmp)
        assembly_near_workflow(tmp)
        assembly_relaxation_workflow(tmp)
        assembly_frames_workflow(tmp)
        assembly_macro_workflow(tmp)
        assembly_macro_control_workflow(tmp)
        assembly_calls_workflow(tmp)
        assembly_cross_language_replacement_workflow(tmp)
        assembly_owned_state_workflow(tmp)
        assembly_initializer_reachability_workflow(tmp)
        assembly_external_state_workflow(tmp)
        assembly_reference_forwarding_workflow(tmp)
        assembly_reference_access_workflow(tmp)
        assembly_owned_capture_workflow(tmp)
        assembly_stack_pointer_workflow(tmp)
        assembly_record_array_workflow(tmp)
        assembly_buffer_capture_workflow(tmp)
        assembly_record_capture_workflow(tmp)
        statement_handoff_workflow(tmp)
        emit_buffer_isolation_workflow(tmp)
        export_workflow(tmp)
        provider_workflow(tmp)
        heap_workflow(tmp)
        array_backing_workflow(tmp)
        strided_array_workflow(tmp)
        borrowed_pointer_workflow(tmp)
        record_array_layout_workflow(tmp)
        record_array_access_workflow(tmp)
        record_array_initializer_workflow(tmp)
        indexed_record_pointer_workflow(tmp)
        indexed_array_workflow(tmp)
        array_initializers_workflow(tmp)
        byte_subscripts_workflow(tmp)
        wide_arrays_workflow(tmp)
        array_slices_workflow(tmp)
        array_parameters_workflow(tmp)
        run_entry_workflow(tmp)
        heap_capacity_workflow(tmp)
        subtraction_workflow(tmp)
        comment_workflow(tmp)
        radix_workflow(tmp)
        char_workflow(tmp)
        named_constants_workflow(tmp)
        named_type_workflow(tmp)
        named_aggregate_type_workflow(tmp)
        record_workflow(tmp)
        record_initializer_workflow(tmp)
        grouped_expression_workflow(tmp)
        multiplication_workflow(tmp)
        division_workflow(tmp)
        forward_workflow(tmp)
        integer_type_workflow(tmp)
        argument_expression_workflow(tmp)
        procedure_workflow(tmp)
        uses_workflow(tmp)
        uses_provider_workflow(tmp)
        grouped_variables_workflow(tmp)
        exported_state_workflow(tmp)
        variable_workflow(tmp)
        initializer_workflow(tmp)
        control_workflow(tmp)
        loop_jump_workflow(tmp)
        early_exit_workflow(tmp)
        routine_locals_workflow(tmp)
        frame_pointer_workflow(tmp)
        counted_loop_workflow(tmp)
        case_workflow(tmp)
        boolean_condition_workflow(tmp)
        boolean_value_workflow(tmp)
        boolean_result_workflow(tmp)
        boolean_state_workflow(tmp)
        string_workflow(tmp)
        string_copy_workflow(tmp)
        string_compare_workflow(tmp)
        string_reference_compare_workflow(tmp)
        string_concat_workflow(tmp)
        string_character_workflow(tmp)
        nested_string_workspace_workflow(tmp)
        string_reference_concat_workflow(tmp)
        typed_pointer_workflow(tmp)
        pointer_argument_workflow(tmp)
        typed_pointer_write_workflow(tmp)
        typed_pointer_compare_workflow(tmp)
        pointer_alias_workflow(tmp)
        array_element_pointer_workflow(tmp)
        record_field_pointer_workflow(tmp)
        string_reference_workflow(tmp)
        string_reference_copy_workflow(tmp)
        compiler_cache_workflow(tmp)
        term_source_pages_workflow(tmp)
        call_key_capacity_workflow(tmp)
        bulk_workflow(tmp)
        paged_buffer_workflow(tmp)
        capacity_workflow(tmp)
        packed_relocation_workflow(tmp)
        expanded_import_workflow(tmp)
        many_import_workflow(tmp)
        extended_workflow(tmp)
        run_page_workflow(tmp)
        high_run_overlay_workflow(tmp)
        shared_extension_workflow(tmp)
        dependency_closure_workflow(tmp)
        checksum_workflow(tmp)
        library_frame_workflow(tmp)
        unload_workflow(tmp)


if __name__ == "__main__":
    main()
