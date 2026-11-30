"""Measure native assembly build, DMA, and Run costs in VICE."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
HARNESS = """
!macro run_sample {
    jsr run_current
    bcs failed
    cmp #<expected
    bne failed
    !if >expected {
        lda run_high
        cmp #>expected
        bne failed
    }
}
* = $c600
start:
    sei
    cld
    lda #$0b
    sta $d011
    lda $01
    and #$fe
    sta $01
    !ifdef parser_helpers_bank {
        lda #1
        sta host_reu_bank
        lda #>readyos_tail
        sta host_reu_page
        lda #0
        sta readyos_control
        !if backed {
            ldx #6
        -   lda descriptor,x
            sta dma_c64,x
            dex
            bpl -
            lda #$90
            jsr dma
            lda #<type_data
            sta dma_c64
            lda #>type_data
            sta dma_c64+1
            lda #$40
            sta dma_reu
            lda #7
            sta dma_len
            lda #$90
            jsr dma
            lda #<record_data
            sta dma_c64
            lda #>record_data
            sta dma_c64+1
            lda #$40
            sta dma_reu
            lda #$c2
            sta dma_reu+1
            lda #1
            sta dma_len
            lda #$90
            jsr dma
            lda #1
            sta readyos_token
        }
    }
    jsr runtime_init
    bcs failed
    !ifdef parser_helpers_bank {
        lda parser_helpers_bank
        cmp #255-253*backed
        bne failed
    }
provider_ready:
    lda source
    beq ready
    jsr build_current
    bcs failed
ready:
    jsr build_current
    bcs failed
first:
    jsr build_current
    bcs failed
second:
    +run_sample
third:
    +run_sample
fourth:
    jsr park_library
fifth:
    +run_sample
sixth:
    jmp sixth
failed:
    jmp failed
descriptor: !word magic_data, $b600
    !byte 0
    !word 4
magic_data: !text "RCB5"
type_data: !byte 1,1,0,1,1,1,1
record_data: !byte $ff
"""


STEPS = ("build", "rebuild", "first_run", "resident_run", "release", "restored_run")
BUILD_PHASES = (("parse", "compile_parse"), ("emit", "overlay_call"), ("publish", "link_with_saved_zp"))
TRACE_POINT = re.compile(r"#\d+ \(Trace +exec ([0-9a-f]+)\)", re.I)
REGISTER_STORE = re.compile(
    r"\b(STA|STX|STY) \$DF(01|07|08)\s+- A:([0-9a-f]{2}) X:([0-9a-f]{2}) Y:([0-9a-f]{2})", re.I
)


def source_bytes(source):
    return source.replace(b"\n", b"\r") + b"\0"


def read_measurements(report, phase_addresses):
    descriptor = [None, None]
    steps = {}
    commands = byte_count = 0
    totals = {}
    phase = None
    for line in report.splitlines():
        if line.startswith("Stopwatch:"):
            name = STEPS[len(steps)]
            steps[name] = {"cycles": int(line.split()[-1]), "dma_commands": commands,
                           "dma_bytes": byte_count}
            if name in ("build", "rebuild"):
                assert tuple(totals) == tuple(phase for phase, _ in BUILD_PHASES)
                steps[name]["phases"] = totals
            commands = byte_count = 0
            totals = {}
            phase = None
            continue
        if len(steps) < 2 and (point := TRACE_POINT.search(line)):
            phase = phase_addresses[int(point[1], 16)]
            totals.setdefault(phase, {"dma_commands": 0, "dma_bytes": 0})
            continue
        write = REGISTER_STORE.search(line)
        if not write:
            continue
        opcode, register = (item.lower() for item in write.groups()[:2])
        value = int(write[{"sta": 3, "stx": 4, "sty": 5}[opcode]], 16)
        if register == "07":
            descriptor[0] = value
        elif register == "08":
            descriptor[1] = value
        elif value & 0x80:
            assert None not in descriptor
            extent = descriptor[0] + 256 * descriptor[1] or 65536
            commands += 1
            byte_count += extent
            if phase is not None:
                totals[phase]["dma_commands"] += 1
                totals[phase]["dma_bytes"] += extent
            if not value & 0x20:
                descriptor = [1, 0]
    assert tuple(steps) == STEPS
    return steps


def measure(folder, sample, provider, image, backed, expected):
    asm, prg, sym, command, raw, preload, log, object_file = [
        folder / name for name in ("test.asm", "test.prg", "test.sym", "test.mon",
                                   "source.bin", "provider.bin", "monitor.log", "object.bin")
    ]
    log.unlink(missing_ok=True)
    object_file.unlink(missing_ok=True)
    asm.write_text(f'!source "{image.with_suffix(".sym")}"\n' + HARNESS)
    subprocess.run([os.environ.get("ACME", "acme"), f"-Dbacked={int(backed)}", f"-Dexpected={expected}", "-f", "cbm",
                    "-l", str(sym), "-o", str(prg), str(asm)], check=True, capture_output=True)
    addresses = {name: int(value, 16) for name, value in
                 re.findall(r'\b(\w+)\s*=\s*\$(\w+)', sym.read_text())}
    raw.write_bytes(source_bytes(sample))
    preload.write_bytes(source_bytes(provider))
    stops = ("provider_ready", "ready", "first", "second", "third", "fourth", "fifth", "sixth")
    source_address = addresses["source"]
    meta = addresses["meta"]
    phase_addresses = {addresses[label]: phase for phase, label in BUILD_PHASES}
    command.write_text(
        f'logname "{log}"\nlog on\nload "{image}" 0\nload "{prg}" 0\n'
        + "".join(f"break {addresses[stop]:04x}\n" for stop in stops)
        + f'g {addresses["start"]:04x}\nbload "{preload}" 0 {source_address:04x}\nx\n'
        + f'bload "{raw}" 0 {source_address:04x}\ntrace store df01 df0a\n'
        + "".join(f"trace exec {address:04x}\n" for address in phase_addresses)
        + "stopwatch reset\nx\nstopwatch\n" * 2
        + f'bsave "{object_file}" 0 {meta:04x} {meta+0x2ff:04x}\n'
        + "stopwatch reset\nx\nstopwatch\n" * 4
        + "quit\n"
    )
    result = subprocess.run(
        [os.environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound", "-reu",
         "-reusize", "256" if backed else "128", "-initbreak", "ready", "-moncommands", str(command),
         "-limitcycles", "16000000"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=25,
    )
    if result.returncode or not object_file.exists():
        raise RuntimeError(log.read_text() + result.stdout)
    obj = object_file.read_bytes()
    return {
        "steps": read_measurements(log.read_text(), phase_addresses),
        "version": obj[2],
        "payload_bytes": obj[3] + (256 if obj[2] % 2 == 0 else 0),
        "relocations": obj[4],
        "imports": obj[5],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    fixtures = (
        ("small", "native", 42, None),
        ("branch", "asmbranch", 42, None),
        ("macro", "asmctl", 42, None),
        ("mixed", "asmcall", 0xffec, "abimath"),
    )
    with TemporaryDirectory(prefix="rp-asm-profile-") as name:
        folder = Path(name)
        for target, stem, backed in (
            ("standalone", "runtimepascal", False),
            ("backed", "runtimepascal-readyos", True),
            ("bankless", "runtimepascal-readyos", False),
        ):
            image = args.build.resolve() / f"{stem}.prg"
            for family, fixture, expected, provider in fixtures:
                sample = (ROOT / "examples" / f"{fixture}.pas").read_bytes()
                prerequisite = (ROOT / "examples" / f"{provider}.pas").read_bytes() if provider else b""
                result = measure(folder, sample, prerequisite, image, backed, expected)
                print(json.dumps({"configuration": target, "sample": family,
                                  "source_bytes": len(sample), **result}), flush=True)


if __name__ == "__main__":
    main()
