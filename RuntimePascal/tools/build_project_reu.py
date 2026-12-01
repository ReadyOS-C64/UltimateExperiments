"""Build the bundled REU library and verify its page relocations."""

import re
import subprocess


# A typed export has one result nibble and up to three word argument nibbles.
# Zero leaves a raw Assembly symbol untyped.
EXPORTS = (
    ("init", "init", 0x1000),
    ("claim", "claim", 0),
    ("bank", "bank", 0),
    ("release", "release", 0),
    ("fetch", "fetch", 0),
    ("stash", "stash", 0),
    ("tailget", "tail_fetch", 0),
    ("tailput", "tail_stash", 0),
    ("addr", "addr", 0),
    ("offset", "offset", 0),
    ("length", "length", 0),
    ("acquire", "acquire", 0x2001),
    ("drop", "drop", 0x2001),
    ("getbyte", "get_byte", 0x2011),
    ("putbyte", "put_byte", 0x2111),
)
BASE = 0x2000


def byte_lines(data):
    return "".join("!byte " + ",".join(f"${byte:02x}" for byte in data[start:start+16]) + "\n"
                   for start in range(0, len(data), 16))


def build_reu_payload(root, work, acme, hosted):
    source = work / "project-reu-source.asm"
    binary = work / "project-reu.bin"
    symbols = work / "project-reu.sym"

    def assemble(origin):
        source.write_text(f'* = ${origin:04x}\n!source "applib/rp_reu_pascal.asm"\n')
        subprocess.run([acme, "-f", "plain", "--strict-segments", f"-Drp_app_hosted={int(hosted)}",
                        "-l", symbols, "-o", binary, source], cwd=root, check=True)
        layout = {name: int(value, 16) for name, value in re.findall(
            r"\b(rp_reu_\w+)\s*=\s*\$(\w+)", symbols.read_text())}
        return binary.read_bytes(), layout

    image, layout = assemble(BASE)
    if len(image) > 0x500:
        raise ValueError("REU library leaves less than 44 KiB for project modules")
    shifted, _ = assemble(BASE + 0x100)
    if len(image) != len(shifted):
        raise ValueError("REU library layout changes when it moves a page")
    fixups = [index for index, (original, moved) in enumerate(zip(image, shifted)) if original != moved]
    if any(shifted[index] != image[index] + 1 for index in fixups):
        raise ValueError("REU library contains an unsupported relocation")
    for origin in (0x1200, 0xA000):
        expected, labels = assemble(origin)
        relocated = bytearray(image)
        for index in fixups:
            relocated[index] = (image[index] + ((origin - BASE) >> 8)) & 255
        if relocated != expected or any(labels[f"rp_reu_{label}"] - origin != layout[f"rp_reu_{label}"] - BASE
                                       for _, label, _ in EXPORTS):
            raise ValueError("REU library relocation does not match a native link")

    table = bytearray()
    for name, label, signature in EXPORTS:
        table.extend(name.encode("ascii").ljust(8, b"\0"))
        table.extend((layout[f"rp_reu_{label}"] - BASE).to_bytes(2, "little"))
        table.extend(signature.to_bytes(2, "little"))
    fixup_bytes = b"".join(offset.to_bytes(2, "little") for offset in fixups) + b"\xff\xff"
    return (f"rp_project_reu_base = ${BASE:04x}\n"
            f"rp_project_reu_size = {len(image)}\n"
            f"rp_project_reu_export_bytes = {len(table)}\n"
            "rp_project_reu_exports:\n" + byte_lines(table)
            + "rp_project_reu_fixups:\n" + byte_lines(fixup_bytes)
            + "!align $ff,0\nrp_project_reu_image:\n" + byte_lines(image)
            + '!if * > desktop_project_pascal_end { !error "REU project library exceeds its RAM under KERNAL" }\n')
