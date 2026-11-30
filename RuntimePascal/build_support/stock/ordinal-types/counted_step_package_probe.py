"""Replay the packaged ordinal compiler stock with native readers and a SEQ fixture."""

from argparse import ArgumentParser
from binascii import crc_hqx
from ctypes import CDLL, c_uint8, c_uint32, c_void_p
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from counted_step_stock_probe import build_banked_peddle
from counted_step_probe import read_symbols
from schema_probe import Machine, ROOT


FILE_RAM = 0x7000
READYOS_FILE_RAM = 0xA800


def checkout_fixture(folder, stage, layout, acme, *, hosted):
    dma = ""
    reader = ""
    if hosted:
        disk = (stage / "src/recordstockio.asm").read_text()
        entry = disk.index("!zone read_record_pages_at\n")
        end = disk.index("\nnote_public_record_bound:", entry)
        reader = f"""* = ${layout['read_record_pages_at']:04x}
{disk[entry:end]}
* = ${layout['check_record_packet']:04x}
    jsr checksum_through_page
    cmp #1
    rts
* = $2e00
!source "{stage / 'src/checkstagedseed.asm'}"
!source "{stage / 'src/checksumseedloop.asm'}"
"""
    else:
        resident = (stage / "src/resident.asm").read_text()
        start = resident.index("\ndma:\n")
        end = resident.index("\n; Fill an advancing REU range", start)
        dma = f"* = ${layout['dma']:04x}\n" + resident[start:end]
        source = (stage / "src/sourceswap.asm").read_text()
        start = source.index("source_reu_setup:\n")
        end = source.index("\nsource_parked:", start)
        dma += f"\nhosted = 0\n* = ${layout['source_reu_setup']:04x}\n" + source[start:end]
    aliases = {name: value for name, value in layout.items()
               if name in ("dma_c64", "dma_reu", "dma_len", "load_stage", "declaration_names",
                           "nested_record_ram", "record_arena_mount_ram", "record_loader_ram",
                           "ptr", "aux")}
    unpacker = stage / "src/unpack.asm"
    decoder_source = (stage / "src/compilerunpack.asm").read_text()
    decoding = decoder_source.split("\nunpack_two_staged_blocks:\n", 1)[1]
    glue = folder / "checkout.asm"
    glue.write_text("!cpu 6510\n" + "".join(f"{key} = ${value:x}\n" for key, value in aliases.items())
                    + f"""
input_ptr = $22
input_end = $24
* = $3000
set_port:
    ldx #$3f
    stx $00
    sta $01
    rts
read_port:
    lda $01
    ldx #0
    rts

fixture_input:
    ldy #0
    lda (input_ptr),y
    inc input_ptr
    bne +
    inc input_ptr+1
+   rts

fixture_status:
    lda input_ptr
    cmp input_end
    bne .more
    lda input_ptr+1
    cmp input_end+1
    bne .more
    lda #$40
    rts
.more:
    lda #0
    rts

fixture_acquire:
    clc
    rts

fixture_arena_checkout:
!if {int(not hosted)} {{
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    jsr record_arena_mount_ram
    pla
    sta $01
    plp
}}
    rts

* = ${layout['host_source_drive']:04x}
    ldx #8
    rts
* = $ffb7
    jmp fixture_status
* = $ffba
    rts
* = $ffbd
    rts
* = $ffc0
    jmp fixture_acquire
* = $ffc3
    rts
* = $ffc6
    jmp fixture_acquire
* = $ffcc
    rts
* = $ffcf
    jmp fixture_input

{dma}
{reader}

* = ${layout['unpack_block']:04x}
!source "{unpacker}"
!zone compiler_unpack
* = ${layout['unpack_two_staged_blocks']:04x}
unpack_two_staged_blocks:
{decoding}
""")
    image = glue.with_suffix(".prg")
    sym = glue.with_suffix(".sym")
    run([acme, "--strict-segments", "-f", "cbm", "-l", sym, "-o", image, glue], check=True)
    return image.read_bytes(), read_symbols(sym)


def load_source(machine, source, address=FILE_RAM):
    machine.load(address, source)
    machine.put("input_ptr", pack("<H", address))
    machine.put("input_end", pack("<H", address + len(source)))


def call_mapped(machine, entry, budget=1_500_000):
    machine.call("set_port", 0x36)
    before = machine.call("read_port", 0)[0]
    result, carry, cycles = machine.call(entry, 0, budget=budget)
    assert machine.api["regs"](machine.machine).p & 4 == 0
    assert machine.call("read_port", 0)[0] == before
    return result, carry, cycles


def standalone_mount(machine, library, stage, products, layout, stock, worker, disk_page):
    image = (products / "probe.prg").read_bytes()
    loader = bytearray((stage / "record-value-loader.bin").read_bytes())
    target = layout["record_loader_ram"]
    seal = crc_hqx(stock, 0xffff)
    loader[layout["record_stock_crc_lo"] - target] = seal & 255
    loader[layout["record_stock_crc_hi"] - target] = seal >> 8
    assert loader in image and len(loader) == layout["record_stock_loader_bytes"]
    machine.load(target, bytes(loader))
    arena_page = layout["record_file_pages"] - layout["ordinal_arena_pages"]
    offset = (arena_page - 1) * 256
    assert stock[offset:offset + 256] == disk_page
    assert len(stock) == layout["record_file_pages"] * 256

    damage = bytearray(stock)
    damage[offset + 12] ^= 1
    load_source(machine, bytes(damage))
    assert call_mapped(machine, "record_loader_ram", 10_000_000)[1]
    assert machine.read(layout["record_stock_loaded"], 1) == b"\0"

    load_source(machine, stock)
    result, carry, cycles = call_mapped(machine, "record_loader_ram", 10_000_000)
    assert not carry, (result, cycles)
    assert machine.read(layout["record_stock_loaded"], 1) == b"\1"
    read_reu = CDLL(str(library)).zeropage_peddle_read_reu
    read_reu.argtypes = c_void_p, c_uint32
    read_reu.restype = c_uint8
    address = 0x10000 + layout["record_arena_stock_reu"]
    reu = bytes(read_reu(machine.machine, address + index) for index in range(0x500))
    assert reu == stock[offset:offset + 0x500]
    field = (stage / "record-field-copy-compiler.bin").read_bytes()
    assert bytes(read_reu(machine.machine, 0x10000 + layout["record_publisher_backup_reu"] + index)
                 for index in range(len(field))) == field

    low = (stage / "ordinal-loop-low.bin").read_bytes()
    machine.load(layout["for_parser_ram"], low)
    taint = b"\xa7" * len(worker)
    for _ in range(2):
        machine.load(layout["ordinal_loop_ram"], taint)
        machine.load(layout["record_arena_packet_ram"], b"\xa7" * 0x500)
        assert not call_mapped(machine, "fixture_arena_checkout")[1]
        assert machine.read(layout["ordinal_loop_ram"], len(worker)) == worker
        arena = (stage / "record-arena-compiler.bin").read_bytes()
        assert machine.read(layout["record_arena_packet_ram"], len(arena)) == arena
    print("Standalone cold checksum rejected damage. Verified five backed pages and two warm restorations.")


def readyos_mount(machine, stage, layout, stock, worker, disk_page):
    start = layout["record_value_parse_prelude_end"] - layout["record_value_packet_ram"]
    extent = layout["record_value_packet_end"] - layout["record_value_packet_ram"]
    stream = stock[start:]
    prefix = len(stream) - extent - 256
    assert stream[prefix:prefix + 256] == disk_page
    reader = (stage / "record-value-bounded-stock-read.bin").read_bytes()
    machine.put("read_bounded_compiler_extension", reader)
    install = (stage / "record-value-string-signature-install.bin").read_bytes()
    machine.put("mount_bounded_signatures", install)
    marker = b"\xa7" * len(worker)
    gateway = (stage / "ordinal-gateway.bin").read_bytes()

    damage = bytearray(stream)
    damage[prefix + 12] ^= 1
    load_source(machine, bytes(damage), READYOS_FILE_RAM)
    machine.put("ordinal_loop_ram", marker)
    assert call_mapped(machine, "read_bounded_compiler_extension")[1]
    assert machine.read(layout["ordinal_loop_ram"], len(worker)) == marker

    for backing in (0xff, 1, 0xff):
        machine.put("parser_helpers_bank", bytes([backing]))
        machine.put("ordinal_loop_ram", marker)
        machine.put("ordinal_gateway_ram", b"\xa7" * len(gateway))
        load_source(machine, stream, READYOS_FILE_RAM)
        assert not call_mapped(machine, "read_bounded_compiler_extension")[1]
        assert machine.read(layout["ordinal_loop_ram"], len(worker)) == worker
        assert machine.read(layout["ordinal_gateway_ram"], len(gateway)) == gateway
        assert machine.read(machine.symbols["input_ptr"], 2) == pack("<H", READYOS_FILE_RAM + len(stream) - extent)
    print("ReadyOS rejected a damaged ordinal page and remounted after backing changes and a poisoned shadow.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    parser.add_argument("--host", choices=("all", "standalone", "readyos"), default="all")
    args = parser.parse_args()
    products = args.products.resolve()
    with TemporaryDirectory(prefix="rp-step-package-probe-") as temporary:
        folder = Path(temporary)
        library = build_banked_peddle(folder, args.peddle, kernal_fixture=True)
        for host, hosted in (("standalone", False), ("readyos", True)):
            if args.host != "all" and args.host != host:
                continue
            stage = products / "stage" / host
            output = products / host
            layout = read_symbols(stage / ("record-stock.sym" if hosted else "app.sym"))
            payload = (output / ("probe.record-value" if hosted else "probe.record")).read_bytes()
            worker = (stage / "ordinal-loop-worker.bin").read_bytes()
            disk_page = (stage / "ordinal-loop-stock.bin").read_bytes()
            fixture = folder / host
            fixture.mkdir()
            image, bindings = checkout_fixture(fixture, stage, layout, args.acme, hosted=hosted)
            machine = Machine(library, image, layout | bindings)
            try:
                if hosted:
                    readyos_mount(machine, stage, layout, payload, worker, disk_page)
                else:
                    standalone_mount(machine, library, stage, output, layout, payload, worker, disk_page)
            finally:
                machine.close()


if __name__ == "__main__":
    main()
