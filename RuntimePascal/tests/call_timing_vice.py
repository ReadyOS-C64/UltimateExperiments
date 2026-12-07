"""Measure steady-state DLL calls on a rebuilt release disk."""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

import readyos_vice
from acceptance_vice import build, enter, run


BLOCKS = 16
ITERATIONS = BLOCKS * 255
BYTE_VALUE = 42
WORD_RESULT = ITERATIONS * BYTE_VALUE & 0xffff
TIMING_RAM = 0xc600
CPU_HZ = {"pal": 985_248, "ntsc": 1_022_730}
PROFILES = {"standalone": ("standalone", 128), "bankless": ("readyos", 128),
            "backed": ("readyos", 1024)}

ASM_TICK = f"""function Tick: byte;
    lda #{BYTE_VALUE}
    rts
.endroutine
"""
PASCAL_TICK = f"""function Tick: byte;
begin Exit({BYTE_VALUE}) end;
"""


def assembly_source(name, instruction, local=False):
    return f"""assembly unit {name};
interface function Value: byte;
implementation
function Value: byte;
    ldy #{BLOCKS}
Block:
    ldx #255
Loop:
    {instruction}
    dex
    bne Loop
    dey
    bne Block
    rts
.endroutine
{ASM_TICK if local else ""}end.
"""


def pascal_source(name, expression, local=False):
    return f"""unit {name};
interface function Value: word;
implementation
var i, total: word;
{PASCAL_TICK if local else ""}function Value: word;
begin
  total := 0;
  for i := 1 to {ITERATIONS} do
    total := total + {expression};
  Exit(total)
end;
end.
"""


def install_sources(disk, folder):
    fixtures = {
        "anative": ("assembly unit ANative;\ninterface function Tick: byte;\n"
                    "implementation\n" + ASM_TICK + "end.\n", None),
        "ainline": (assembly_source("AInline", f"lda #{BYTE_VALUE}"), BYTE_VALUE),
        "alocal": (assembly_source("ALocal", ".call Tick", local=True), BYTE_VALUE),
        "across": (assembly_source("ACross", ".call ANative.Tick"), BYTE_VALUE),
        "pnative": ("unit PNative;\ninterface function Tick: byte;\n"
                    "implementation\n" + PASCAL_TICK + "end.\n", None),
        "pinline": (pascal_source("PInline", str(BYTE_VALUE)), WORD_RESULT),
        "plocal": (pascal_source("PLocal", "Tick()", local=True), WORD_RESULT),
        "pcross": (pascal_source("PCross", "PNative.Tick()"), WORD_RESULT),
    }
    for name, (source, _) in fixtures.items():
        path = folder / (name + ".pas")
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        readyos_vice.disk_command(disk, "-write", path, path.name + ",s")
    return fixtures


# Timer B counts Timer A underflows, extending the PHI2 measurement to 32 bits.
# Clear video and mask interrupts to measure CPU cycles without video bus steals.
# The empty RTS calibrates the fixed cost of the instrumentation and entry call.
HARNESS = """
    sei
    cld
    lda $01
    ora #6
    and #$fe
    sta $01
    lda #$0b
    sta $d011
    lda #0
    sta $d015
    lda #$7f
    sta $dd0d
    lda $dd0d
    ldx #0
    stx test_index
    stx result_index
next:
    ldx test_index
    lda targets,x
    sta invoke+1
    lda targets+1,x
    sta invoke+2
    lda #0
    sta $dd0e
    sta $dd0f
    lda #$ff
    sta $dd04
    sta $dd05
    sta $dd06
    sta $dd07
    lda #$51
    sta $dd0f
    lda #$11
    sta $dd0e
invoke:
    jsr $ffff
    sta saved_a
    stx saved_x
    lda #0
    sta $dd0e
    sta $dd0f
    ldy result_index
    lda saved_a
    sta results,y
    lda saved_x
    sta results+1,y
    lda $dd04
    sta results+2,y
    lda $dd05
    sta results+3,y
    lda $dd06
    sta results+4,y
    lda $dd07
    sta results+5,y
    tya
    clc
    adc #6
    sta result_index
    inc test_index
    inc test_index
    lda test_index
    cmp #targets_end-targets
    bcc next
    lda #$a5
    sta finished
halt:
    jmp halt
empty:
    rts
test_index: !byte 0
result_index: !byte 0
saved_a: !byte 0
saved_x: !byte 0
finished: !byte 0
"""


def time_calls(monitor, folder, entries):
    targets = ["empty", *(f"${address:04x}" for address in entries)]
    sequence = targets * 3
    asm = folder / "timing.asm"
    prg = asm.with_suffix(".prg")
    labels = asm.with_suffix(".sym")
    asm.write_text(
        f"* = ${TIMING_RAM:04x}\n" + HARNESS
        + "targets: !word " + ",".join(sequence) + "\n"
        + f"targets_end:\nresults: !fill {6 * len(sequence)},0\n"
    )
    subprocess.run([os.environ.get("ACME", "acme"), "-f", "cbm", "-o", str(prg),
                    "-l", str(labels), str(asm)], check=True)
    symbols = readyos_vice.symbols_for(prg)
    monitor.write_memory(TIMING_RAM, prg.read_bytes()[2:])
    # Register 3 is the 6510 program counter. VICE replies with register data.
    monitor.command(0x32, struct.pack("<BHBBH", 0, 1, 3, 3, TIMING_RAM), response=0x31)
    monitor.resume()
    monitor.wait_state(symbols["finished"], b"\xa5")
    samples = list(struct.iter_unpack("<BBI", monitor.memory(symbols["results"], 6 * len(sequence))))
    rounds = [samples[i:i + len(targets)] for i in range(0, len(samples), len(targets))]
    calibration, *variants = zip(*rounds)
    empty = 0xffffffff - calibration[0][2]
    assert {0xffffffff - counter for _, _, counter in calibration} == {empty}
    return empty, [[(0xffffffff - counter - empty, a, x) for a, x, counter in runs]
                   for runs in variants]


def replay(monitor, symbols, folder, fixtures):
    enter(monitor, symbols)
    for name in fixtures:
        build(monitor, symbols, name.upper().encode() + b".PAS")
    for slot, (name, (_, expected)) in enumerate(fixtures.items()):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        if expected is not None:
            run(monitor, f"{expected:02X}" if name.startswith("a") else f"{expected:04X}")
    pages = monitor.memory(symbols["module_pages"], len(fixtures))
    assert all(pages), pages.hex()
    gates = symbols["gates"]
    entries = []
    for slot, page in enumerate(pages):
        entry = monitor.memory(gates + 12 * slot, 3)
        assert entry[0] == 0x4c and entry[2] == page, (slot, entry.hex())
        entries.append(int.from_bytes(entry[1:], "little"))
    for provider_slot, caller_slot in ((0, 3), (4, 7)):
        gate = gates + 12 * provider_slot
        import_jsr = b"\x20" + gate.to_bytes(2, "little")
        assert import_jsr in monitor.memory(entries[caller_slot], 128), caller_slot

    cases = [(i, name, expected) for i, (name, (_, expected)) in enumerate(fixtures.items())
             if expected is not None]
    empty, runs = time_calls(monitor, folder, [entries[i] for i, _, _ in cases])
    cycles = {}
    for (_, name, expected), series in zip(cases, runs):
        mask = 0xff if name.startswith("a") else 0xffff
        assert {((x * 256 + a) & mask) for _, a, x in series} == {expected}, (name, series)
        assert len({time for time, _, _ in series}) == 1, (name, series)
        cycles[name] = series[0][0]
    for prefix in ("a", "p"):
        assert cycles[prefix + "cross"] - cycles[prefix + "local"] == 3 * ITERATIONS, cycles
    assert cycles["alocal"] - cycles["ainline"] == 12 * ITERATIONS, cycles
    return empty, cycles


def measure(products, profile, standard, reu_kib=None):
    host, kib = PROFILES[profile]
    kib = reu_kib or kib
    with TemporaryDirectory(prefix="rp-call-timing-") as directory:
        folder = Path(directory)
        disk = folder / "timing.d81"
        shutil.copyfile(products / "runtimepascal.d81", disk)
        layout = readyos_vice.symbols_for(products / host / "probe.prg")
        fixtures = install_sources(disk, folder)
        result = {}

        def timing_fixture(monitor, symbols):
            empty, cycles = replay(monitor, symbols, folder, fixtures)
            result.update(empty_cycles=empty, cycles=cycles)

        readyos_vice.run_monitor(disk, None, layout, timing_fixture, reu_kib=kib,
                                 vice_args=(f"-{standard}",), log_directory=folder)
    hz = CPU_HZ[standard]
    cycles = result["cycles"]
    result.update(profile=profile, standard=standard, reu_kib=kib, cpu_hz=hz, iterations=ITERATIONS,
                  cycles_per_iteration={k: v / ITERATIONS for k, v in cycles.items()},
                  milliseconds={k: v * 1000 / hz for k, v in cycles.items()},
                  calls_per_second={k: ITERATIONS * hz / cycles[k]
                                    for k in ("alocal", "across", "plocal", "pcross")},
                  cross_extra_per_call={"assembly": (cycles["across"] - cycles["alocal"]) / ITERATIONS,
                                        "pascal": (cycles["pcross"] - cycles["plocal"]) / ITERATIONS})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, help="release build directory containing runtimepascal.d81 and its symbols")
    parser.add_argument("--profile", choices=PROFILES, default="standalone")
    parser.add_argument("--reu-kib", type=int)
    parser.add_argument("--standard", choices=(*CPU_HZ, "both"), default="both")
    args = parser.parse_args()
    standards = CPU_HZ if args.standard == "both" else (args.standard,)
    for standard in standards:
        print(json.dumps(measure(args.products.resolve(), args.profile, standard, args.reu_kib),
                         indent=2), flush=True)


if __name__ == "__main__":
    main()
