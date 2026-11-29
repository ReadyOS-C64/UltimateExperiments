"""Build a tokenized BASIC V2 console and its pre-expanded C64PROGINFO REU image."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "models/C64PROGINFO.BIN"
BASIC = Path(__file__).resolve().parent
IMAGE_SIZE = 4 << 20
SIGNATURE = b"PBAS01\r\n"
HEADER = 0x080000
EMBEDDING = 0x081000
POSITION = 0x090000
GAINS = 0x0B0000
LAYERS = 0x100000
LAYER_STRIDE = 0x80000
STANDARD_ROW = 512
WIDE_ROW = 2048


def basic_float(value):
    """Encode the five-byte Commodore BASIC ROM floating-point format."""
    if not value:
        return bytes(5)
    fraction, exponent = math.frexp(abs(value))
    mantissa = round((2 * fraction - 1) * (1 << 31))
    if mantissa == 1 << 31:
        mantissa = 0
        exponent += 1
    sign = (1 << 31) if value < 0 else 0
    return struct.pack(">BI", exponent + 128, mantissa | sign)


def unpack_row(row, layout):
    if layout == "raw":
        return struct.unpack(f"{len(row)}b", row)
    if layout == "group8":
        groups = len(row) // 8
        return tuple(sum(((row[plane * groups + group] >> lane) & 1)
                         * (-128 if plane == 0 else 1 << (7 - plane))
                         for plane in range(8))
                     for group in range(groups) for lane in range(8))
    if layout != "group4":
        raise ValueError(f"unknown weight layout {layout}")
    groups = len(row) // 4
    return tuple(sum(((row[plane * groups + group] >> lane) & 1)
                     * (1 << (6 - 2 * plane)) +
                     ((row[plane * groups + group] >> (lane + 4)) & 1)
                     * (-128 if plane == 0 else 1 << (7 - 2 * plane))
                     for plane in range(4))
                 for group in range(groups) for lane in range(4))


def transfer_matrix(source, target, offset, rows, width, destination, stride, layout="raw"):
    """Copy tiled, row-scale quantized weights into BASIC float rows."""
    for first in range(0, rows, 16):
        count = min(16, rows - first)
        scales = offset + count * width
        for index in range(count):
            row_start = offset + index * width
            raw = unpack_row(source[row_start:row_start + width], layout)
            scale_start = scales + index * 3
            scale = int.from_bytes(source[scale_start:scale_start + 3], "little") / (1 << 24)
            encoded = b"".join(basic_float(value * scale) for value in raw)
            start = destination + (first + index) * stride
            target[start:start + len(encoded)] = encoded
        offset = scales + count * 3


def reu_image(source, manifest):
    identity = hashlib.sha256(source).hexdigest()
    if (identity != manifest["image_sha256"] or source[:8] != b"T64M\x04\x60\x04\x04"
            or source[52:64] != bytes([224]) + b"C64PROGINFO"):
        raise ValueError("expected the released 224-position C64PROGINFO image")
    target = bytearray(IMAGE_SIZE)
    target[:len(source)] = source
    target[HEADER:HEADER + len(SIGNATURE)] = SIGNATURE
    for number, (destination, stride, layout) in enumerate((
        (EMBEDDING, STANDARD_ROW, "raw"),
        (POSITION, STANDARD_ROW, "raw"),
        *((LAYERS + layer * LAYER_STRIDE + offset, stride, kind)
          for layer in range(4)
          for offset, stride, kind in (
              (0, STANDARD_ROW, "group8"),
              (96 * STANDARD_ROW, STANDARD_ROW, "group8"),
              (192 * STANDARD_ROW, STANDARD_ROW, "group8"),
              (288 * STANDARD_ROW, STANDARD_ROW, "group4"),
              (384 * STANDARD_ROW, STANDARD_ROW, "group8"),
              (640 * STANDARD_ROW, WIDE_ROW, "raw"),
          )),
    )):
        offset, rows, width = struct.unpack_from("<IHH", source, 64 + 8 * number)
        transfer_matrix(source, target, offset, rows, width, destination, stride, layout)
    gain_base, = struct.unpack_from("<I", source, 16)
    for index in range(9):
        gains = struct.unpack_from("<96h", source, gain_base + 192 * index)
        start = GAINS + index * STANDARD_ROW
        encoded = b"".join(basic_float(gain / 4096) for gain in gains)
        target[start:start + len(encoded)] = encoded
    transfer_matrix(source, target, gain_base + 9 * 192, 96, 96,
                    POSITION + 128 * STANDARD_ROW, STANDARD_ROW)
    return target


def build(output, archive):
    output.mkdir(parents=True, exist_ok=True)
    source = MODEL.read_bytes()
    model = json.loads(MODEL.with_suffix(".json").read_text())
    reu = output / "PROGINFO-BASIC.REU"
    reu.write_bytes(reu_image(source, model))
    program = output / "PROGINFO-BASIC.PRG"
    subprocess.run(["petcat", "-w2", "-f", "-o", str(program), "--",
                    str(BASIC / "proginfo.bas")], check=True)
    receipt = {"model_sha256": model["image_sha256"],
               "files": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in (program, reu)}}
    (output / "bundle.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if archive:
        entries = {
            program.name: program,
            reu.name: reu,
            "PROGINFO.BAS": BASIC / "proginfo.bas",
            "README.md": BASIC / "README.md",
            "LICENSE": ROOT / "LICENSE",
            "LICENSE-TINY21.txt": ROOT / "training/LICENSE.tiny21-language",
            "LICENSE-C64-DUNGEON.txt": ROOT / "training/LICENSE.c64-dungeon",
        }
        archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive, "w") as package:
            for name, path in entries.items():
                package.writestr(zipfile.ZipInfo(name), path.read_bytes(), zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--zip", type=Path, help="also create the ready-to-run download")
    args = parser.parse_args()
    build(args.out, args.zip)
