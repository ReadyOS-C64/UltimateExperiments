"""Assemble and seal the catalog-aware DLL validator."""

from os import environ
from pathlib import Path
from re import findall, search
from shutil import copyfile
from struct import pack
from subprocess import run as command

from pack_boot import check_in_place, checked_header, pack_block, rolling_sum


HERE = Path(__file__).resolve().parent
LINK_STAGE = 0x4900
LINK_STAGE_BYTES = 0x700
CATALOG_STAGE = 0x4A00
CATALOG_END = 0x5000
PACKED_START = 0x4AA8
ORDINAL_PACKED_START = PACKED_START - 0x10


def build_validator(stage, folder):
    source = folder / "src"
    source.mkdir()
    for name in ("validate.asm", "validatestate.asm"):
        copyfile(stage / "src" / name, source / name)
    command(["patch", "-f", "-F0", "-s", "-p1", "-i", HERE / "link-catalog.patch"],
            cwd=folder, check=True)
    native = "".join(file.read_text() for file in source.glob("*.asm"))
    defined = set(findall(r"(?m)^(\w+)(?::|\s*=)", native))
    layout = folder / "layout.asm"
    layout.write_text("\n".join(
        line for line in (stage / "app.sym").read_text().splitlines()
        if line.partition("=")[0].strip() not in defined
    ) + "\n")
    main_source = (stage / "src" / "main.asm").read_text()
    extended = search(r"!macro extended_object \{[^}]+\}", main_source)
    assert extended is not None
    build = folder / "link.asm"
    build.write_text(f"""!source "layout.asm"
{extended[0]}
pointer_catalog_validator_only = 1
pointer_catalog_source = ptr
* = ${LINK_STAGE:04x}
!source "src/validate.asm"
!source "src/validatestate.asm"
!source "{HERE / 'catalog.asm'}"
!source "{HERE / 'link_catalog.asm'}"
!source "{HERE / 'prefix.asm'}"
!if *+3 > ${LINK_STAGE + LINK_STAGE_BYTES:04x} {{ !error "validator and return sentinel exceed the test loan" }}
""")
    image = folder / "link.prg"
    command([environ.get("ACME", "acme"), "-f", "cbm", "--strict-segments", "-l",
             image.with_suffix(".sym"), "-o", image, build], cwd=folder, check=True)
    symbols = {name: int(value, 16) for name, value in findall(
        r"\b(\w+)\s*=\s*\$(\w+)", image.with_suffix(".sym").read_text())}
    return image.read_bytes()[2:], symbols


def make_stock(image, *, packed_start=PACKED_START):
    wire = pack("<H", LINK_STAGE) + pack_block(image)
    if check_in_place(wire, packed_start, LINK_STAGE) != image:
        raise ValueError("Catalog stock does not round-trip in place")
    packet = checked_header(bytes(packed_start - CATALOG_STAGE) + wire,
                            CATALOG_END - CATALOG_STAGE, 0)
    assert rolling_sum(packet) == (0, 0)
    return packet
