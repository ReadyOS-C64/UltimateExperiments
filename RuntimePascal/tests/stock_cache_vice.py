"""Check native stock admission and paging on disposable VICE disks."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from shutil import copyfile
from struct import pack
import subprocess
from tempfile import TemporaryDirectory

from pack_boot import rolling_sum
from readyos_vice import ROOT, disk_command, run_monitor
from stock_cache import (ARCHIVES, ARCHIVE_START, NAMED_ORDINAL_PRODUCTS, NESTED_MIRROR_PAGE,
                         ORDINAL_GATEWAY_PACKET, ORDINAL_PROFILES, PROFILES, RECORD_INSTALLER_PAGES,
                         assemble_loader, build_archive, packet_layout)


HARNESS_RAM = 0xc100
RESULT_RAM = 0xc200
CACHE_BANK = 2


def assemble(source, output, *, cwd=ROOT):
    subprocess.run([os.environ.get("ACME", "acme"), "-f", "cbm", "--strict-segments",
                    "-o", output, source], cwd=cwd, check=True)
    return output.read_bytes()


def install(monitor, prg):
    address = int.from_bytes(prg[:2], "little")
    monitor.write_memory(address, prg[2:])
    return address


def launch(monitor, code):
    monitor.write_memory(HARNESS_RAM, code)
    monitor.write_memory(RESULT_RAM, b"\xff")
    monitor.command(0x32, pack("<BHBBH", 0, 1, 3, 3, HARNESS_RAM), response=0x31)
    monitor.resume()


def call_for_carry(monitor, entry, bank, x, y):
    code = bytes((0xa9, bank, 0xa2, x, 0xa0, y, 0x20, entry & 255, entry >> 8, 0xa9, 0, 0x2a,
                  0x8d, RESULT_RAM & 255, RESULT_RAM >> 8, 0x4c, 15, 0xc1))
    launch(monitor, code)


def verify_loader(directory, base, loader, archive, profile, *, defect=None, reu_kib=256,
                  mirror=None, mirror_packet="RPVALH", destination_bank=CACHE_BANK, read_packet=None):
    directory.mkdir()
    disk = directory / "cache.d81"
    copyfile(base, disk)
    host, filename, _ = ARCHIVES[profile]
    payload = archive.read_bytes()
    source = directory / filename
    if defect == "truncated":
        payload = payload[:800]
    elif defect == "checksum":
        payload = payload[:-1] + bytes((payload[-1] ^ 1,))
    elif defect in ("linked", "nested-linked"):
        payload = bytearray(payload)
        packet = "RPVALH" if defect == "linked" else "RPNEST2"
        _, start, _ = next(row for row in packet_layout(profile) if row[0] == packet)
        installer_pages = RECORD_INSTALLER_PAGES if defect == "linked" else 0
        payload[(start + installer_pages) * 256] ^= 1
        payload[8:10] = bytes(2)
        payload[8:10] = bytes(rolling_sum(payload))
    source.write_bytes(payload)
    disk_command(disk, "-write", source, filename + ",s")

    def workflow(monitor, _symbols):
        monitor.wait_for("READY.")
        monitor.write_memory(0xcc, b"\x01")
        entry = install(monitor, loader)
        # JSR into the cold loader and store carry as a one-byte result.
        call_for_carry(monitor, entry, destination_bank, 8, host)
        unsupported_bank = destination_bank >= reu_kib // 64
        archive_defect = defect in ("truncated", "checksum", "host")
        monitor.wait_state(RESULT_RAM, bytes([int(archive_defect or unsupported_bank)]), timeout=150)
        if archive_defect:
            print(f"Stock admission rejected an archive with a {defect} defect.", flush=True)
            return
        if unsupported_bank:
            print("Stock admission refused an aliased REU bank.", flush=True)
            return

        if profile == "readyos":
            probe = entry + 6
            code = bytes((0x20, probe & 255, probe >> 8, 0x8d, RESULT_RAM & 255, RESULT_RAM >> 8,
                          0x4c, 6, 0xc1))
            launch(monitor, code)
            monitor.wait_state(RESULT_RAM, bytes([reu_kib // 64]))

        if mirror is None:
            packet = read_packet or {"standalone": "RPCATS", "readyos": "RPERAW", "readyos_assembly": "RPAMCT",
                                     "standalone_ordinal": "RPOLNK", "readyos_ordinal": "RPORPT"}[profile]
            # RPERAW ends on page $ff in a full ReadyOS archive.
            layout = packet_layout(profile, named_ordinals=read_packet in NAMED_ORDINAL_PRODUCTS,
                                   ordinal_gateway=read_packet == ORDINAL_GATEWAY_PACKET[0])
            _, first, count = next(row for row in layout if row[0] == packet)
            bank = destination_bank
        else:
            call_for_carry(monitor, entry + 3, CACHE_BANK, mirror, 255)
            wrong_payload = defect in ("linked", "nested-linked")
            monitor.wait_state(RESULT_RAM, bytes([int(wrong_payload)]))
            if wrong_payload:
                print(f"Mirror admission rejected {defect} corruption with a valid archive checksum.", flush=True)
                return
            _, first, count = next(row for row in packet_layout(profile) if row[0] == mirror_packet)
            if mirror_packet == "RPVALH":
                first += RECORD_INSTALLER_PAGES
                count -= RECORD_INSTALLER_PAGES
            bank = mirror
        read_page = first + ARCHIVE_START.get(profile, 0)
        if mirror is not None and mirror_packet == "RPNEST2":
            read_page = NESTED_MIRROR_PAGE
        reader_test = directory / "reader.asm"
        reader_test.write_text(READER_TEST.format(first=read_page, count=count, end=0x60 + count, bank=bank))
        reader = assemble(reader_test, directory / "reader.prg")
        launch(monitor, reader[2:])
        monitor.wait_state(RESULT_RAM, b"\0")
        expected = payload[first * 256:(first + count) * 256]
        assert monitor.memory(0x6000, len(expected)) == expected
        if mirror is None:
            spans = "one DMA span" if count == 1 else "two DMA spans"
            print(f"{profile} admitted {len(payload):,} bytes and read {packet} in {spans}.", flush=True)
        else:
            print(f"ReadyOS mirrored {count} {mirror_packet} pages into the second bank.", flush=True)

    # Exercise the checked loader's data path with VICE's IEC trap. The
    # packaged timing test separately exercises the real serial routines.
    run_monitor(disk, None, {}, workflow, reu_kib=reu_kib,
                vice_args=("-pal", "+drive8truedrive", "-trapdevice8"), log_directory=directory)


READER_TEST = """
* = $c100
dma_c64 = $20
dma_reu = $22
dma_len = $25
    lda #{first}
    ldx #{count}
    jsr open_cached_stock
    bcs failed
    lda #$60
    ldx #$61
    jsr read_cached_stock_pages
    bcs failed
!if {count} > 1 {{
    cpy #0
    bne failed
    lda #$61
    ldx #{end}
    jsr read_cached_stock_pages
    bcs failed
}}
    cpy #$40
    bne failed
    cpx #{end}
    bne failed
    lda #$60
    ldx #$61
    jsr read_cached_stock_pages
    bcc failed
    jsr close_cached_stock
    bcc failed
    lda #0
    beq finish
failed:
    lda #1
finish:
    sta $c200
    jmp *
stock_cache_bank: !byte {bank}
source_reu_setup:
    sta dma_reu+1
    lda #0
    sta dma_reu
    sta dma_c64
    sta dma_len
    rts
dma:
    pha
    txa
    pha
    ldx #6
-   lda dma_c64,x
    sta $df02,x
    dex
    bpl -
    pla
    tax
    pla
    sta $df01
    rts
!source "src/stockarchive-reader.asm"
"""


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("disk", nargs="?", type=Path, default=ROOT / "releases/runtimepascal.d81")
    args = cli.parse_args()
    with TemporaryDirectory(prefix="rp-stock-vice-") as temp:
        folder = Path(temp)
        loader = assemble_loader(ROOT / "src/stockarchive-loader.asm", folder / "loader.prg")
        archives = {}
        record_stock = nested_stock = None
        for profile, (_, name, _) in ARCHIVES.items():
            path = folder / name
            # Admission tests use exact-size deterministic packets without
            # depending on a prior release's compiler wire format.
            packets = {name: bytes((start,)) * (pages * 256)
                       for name, start, pages in packet_layout(profile)}
            if profile == "readyos":
                record_stock = packets["RPVALH"]
                nested_stock = packets["RPNEST2"]
            path.write_bytes(build_archive(profile, packets))
            archives[profile] = path
        mirror_loader = assemble_loader(ROOT / "src/stockarchive-loader.asm", folder / "mirror.prg",
                                        record_stock=record_stock, nested_stock=nested_stock)
        ordinal_loader = assemble_loader(ROOT / "src/stockarchive-loader.asm", folder / "ordinal.prg",
                                         ordinal_archives=True)
        named_loader = assemble_loader(ROOT / "src/stockarchive-loader.asm", folder / "ordinal-named.prg",
                                       ordinal_archives=True, named_ordinals=True)
        gateway_loader = assemble_loader(ROOT / "src/stockarchive-loader.asm", folder / "ordinal-gateway.prg",
                                          ordinal_archives=True, ordinal_gateway=True)
        gateway_archive = folder / "readyos-ordinal-gateway.bin"
        packets = {name: bytes((start,)) * (pages * 256)
                   for name, start, pages in packet_layout("readyos_ordinal", ordinal_gateway=True)}
        gateway_archive.write_bytes(build_archive("readyos_ordinal", packets, ordinal_gateway=True))
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(verify_loader, folder / profile, args.disk.resolve(), loader,
                                archives[profile], profile) for profile in PROFILES]
            for profile in ORDINAL_PROFILES:
                jobs.append(pool.submit(verify_loader, folder / profile, args.disk.resolve(), ordinal_loader,
                                        archives[profile], profile, destination_bank=3))
                named_archive = folder / (profile + "-named.bin")
                packets = {name: bytes((start,)) * (pages * 256)
                           for name, start, pages in packet_layout(profile, named_ordinals=True)}
                named_archive.write_bytes(build_archive(profile, packets, named_ordinals=True))
                jobs.append(pool.submit(verify_loader, folder / (profile + "-named"), args.disk.resolve(),
                                        named_loader, named_archive, profile, destination_bank=3,
                                        read_packet="RPOQLN" if profile == "standalone_ordinal" else "RPOPAR"))
            jobs.append(pool.submit(verify_loader, folder / "readyos-ordinal-gateway", args.disk.resolve(),
                                    gateway_loader, gateway_archive, "readyos_ordinal", destination_bank=3,
                                    read_packet=ORDINAL_GATEWAY_PACKET[0]))
            jobs.append(pool.submit(verify_loader, folder / "ordinal-mismatched-host", args.disk.resolve(),
                                    ordinal_loader, archives["standalone_ordinal"], "readyos_ordinal",
                                    destination_bank=3, defect="host"))
            jobs.append(pool.submit(verify_loader, folder / "ordinal-aliased", args.disk.resolve(),
                                    ordinal_loader, archives["readyos_ordinal"], "readyos_ordinal",
                                    destination_bank=4))
            jobs.append(pool.submit(verify_loader, folder / "truncated", args.disk.resolve(), loader,
                                    archives["standalone"], "standalone", defect="truncated"))
            jobs.append(pool.submit(verify_loader, folder / "checksum", args.disk.resolve(), loader,
                                    archives["standalone"], "standalone", defect="checksum"))
            jobs.append(pool.submit(verify_loader, folder / "full-bank-checksum", args.disk.resolve(),
                                    loader, archives["readyos"], "readyos", defect="checksum"))
            jobs.append(pool.submit(verify_loader, folder / "assembly-checksum", args.disk.resolve(),
                                    loader, archives["readyos_assembly"], "readyos_assembly", defect="checksum"))
            jobs.append(pool.submit(verify_loader, folder / "aliased", args.disk.resolve(), loader,
                                    archives["standalone"], "standalone", reu_kib=128))
            for name, packet, defect in (("mirror", "RPVALH", None), ("mirror-linked", "RPVALH", "linked"),
                                         ("mirror-nested", "RPNEST2", None),
                                         ("mirror-nested-linked", "RPNEST2", "nested-linked")):
                jobs.append(pool.submit(verify_loader, folder / name, args.disk.resolve(), mirror_loader,
                                        archives["readyos"], "readyos", reu_kib=512, mirror=4,
                                        mirror_packet=packet, defect=defect))
            for job in jobs:
                job.result()


if __name__ == "__main__":
    main()
