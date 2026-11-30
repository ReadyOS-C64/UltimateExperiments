#!/usr/bin/env python3
"""Build and time the modular-doubling programs in PAL VICE at 100% speed."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VARIANTS = {
    "basic": ("inline", "gosub", "goto"),
    "pas": ("inline", "local", "cross"),
    "asm": ("inline", "local", "cross"),
    "cc65": ("inline", "local", "cross"),
    "oscar": ("inline", "local", "cross"),
    "trse": ("inline", "local", "cross"),
}
ITERATIONS = 5_000
PAL_HZ = 985_248
EXPECTED = 12345 * pow(2, ITERATIONS, 16381) % 16381
BASIC_RUN = 0xA871
BASIC_PRINT = 0xAAA0


def command(*args, cwd, timeout=30):
    result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{args[0]} exited with {result.returncode}\n{result.stdout}")
    return result.stdout


def symbols(path):
    return {name: int(value, 16) for name, value in
            re.findall(r"\b(\w+)\s*=\s*\$(\w+)", path.read_text())}


def save(path, first, last):
    return f'bsave "{path}" 0 {first:04x} {last:04x}'


def launch_program(prg):
    # Monitor LOAD writes bytes directly. Set VARTAB as KERNAL LOAD would
    # before handing the program to the ROM's RUN command.
    payload = prg.read_bytes()
    assert payload[:2] == b"\x01\x08"
    end = 0x0801 + len(payload) - 2
    return [
        f'load "{prg}" 0',
        f"> 002d {end & 255:02x} {end >> 8:02x}",
        "> 0277 52 55 4e 0d",  # PETSCII RUN and Return
        "> 00c6 04",
    ]


def play(args, work, sample, steps, *, reu=False, limit=25_000_000):
    monitor = work / f"run-{sample}.mon"
    logfile = work / f"run-{sample}.monitor.log"
    logfile.unlink(missing_ok=True)
    monitor.write_text("\n".join([f'logname "{logfile}"', "log on", *steps, "quit"]) + "\n")
    switches = ["-reu", "-reusize", "128"] if reu else ["+reu"]
    started = time.perf_counter()
    try:
        output = command(args.vice, "-default", "-console", "-pal", "+warp", "-speed", "100",
                         "+sound", "-seed", "1", *switches, "-initbreak", "ready",
                         "-moncommands", monitor, "-limitcycles", str(limit), cwd=work,
                         timeout=limit / PAL_HZ + 20)
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        details = logfile.read_text(errors="replace") if logfile.exists() else ""
        raise RuntimeError(f"{work.name}\n{details}\n{error}") from error
    wall = time.perf_counter() - started
    (work / f"run-{sample}.vice.log").write_text(output)
    log = logfile.read_text(errors="replace")
    match = re.findall(r"Stopwatch:\s+(\d+)\b", log)
    if len(match) != 1:
        raise RuntimeError(f"{work.name}: expected one stopwatch reading\n{log}")
    cycles = int(match[0])
    return log, cycles, round(wall, 3)


def validate_result(value, variant, log):
    if value != EXPECTED:
        raise RuntimeError(f"{variant}: checksum {value}, expected {EXPECTED}\n{log}")


def basic_variable(data):
    start = int.from_bytes(data[0x2d:0x2f], "little")
    end = int.from_bytes(data[0x2f:0x31], "little")
    for offset in range(start, end, 7):
        if data[offset:offset+2] == b"\xd8\x80":  # X% in the scalar table
            return int.from_bytes(data[offset+2:offset+4], "big", signed=True)
    raise ValueError("X% is absent from BASIC's scalar variable table")


def build_basic(work, name):
    prg = work / f"{name}.prg"
    prg.unlink(missing_ok=True)
    command("petcat", "-w2", "-o", prg, "--", HERE / f"{name}.bas", cwd=work)
    return prg


def run_basic(args, work, name, prg, sample):
    result = work / f"run-{sample}.ram"
    steps = [
        *launch_program(prg), f"break {BASIC_RUN:04x}", f"break {BASIC_PRINT:04x}", "x",
        "stopwatch reset", "x", "stopwatch", save(result, 0, 0x0fff),
    ]
    log, cycles, wall = play(args, work, sample, steps, limit=200_000_000)
    if "#2 (Stop on  exec aaa0)" not in log:
        raise RuntimeError(log)
    validate_result(basic_variable(result.read_bytes()), name, log)
    return cycles, wall


def build_c(args, work, name, tool, mode):
    prg = work / f"{name}.prg"
    define = {"inline": "INLINE_STEP", "local": "LOCAL_CALL"}.get(mode)
    sources = ["benchmark.c", "step.c"] if mode == "cross" else ["benchmark.c"]
    if tool == "cc65":
        assemblies = []
        for source in sources:
            assembly = work / Path(source).with_suffix(".s")
            flags = ["-D", define] if define else []
            storage = [] if args.cc65_stack_locals else ["-Cl"]
            command("cc65", "-t", "c64", "-Oirs", *storage, *flags, "-o", assembly, HERE / source, cwd=work)
            assemblies.append(assembly)
        cc_source = assemblies[0].read_text()
        if bool(re.search(r"\bjsr\s+_step\b", cc_source, re.I)) != (mode != "inline"):
            raise RuntimeError(f"unexpected cc65 call structure in {name}")
        labels = prg.with_suffix(".lbl")
        command("cl65", "-t", "c64", "-Ln", labels, "-m", prg.with_suffix(".map"),
                "-o", prg, *assemblies, cwd=work)
        entry = re.search(r"^al ([\da-fA-F]+) \._main$", labels.read_text(), re.M)
    else:
        flags = [f"-D{define}"] if define else []
        if args.oscar_include:
            flags.append(f"-ii={args.oscar_include}")
        version = command(args.oscar, "-v", "-O2", "-n", "-tm=c64", "-tf=prg", *flags,
                          f"-o={prg.name}", *(HERE / src for src in sources), cwd=work)
        (work / "compiler.log").write_text(version)
        listing = prg.with_suffix(".asm").read_text()
        if bool(re.search(r"\bJSR [^\n]*\(step\.", listing)) != (mode != "inline"):
            raise RuntimeError(f"unexpected Oscar64 call structure in {name}")
        entry = re.search(r"^([\da-fA-F]+) - [\da-fA-F]+ : main, NATIVE_CODE:code$",
                          prg.with_suffix(".map").read_text(), re.M)
    if not entry:
        raise RuntimeError(f"main entry missing in {name}")
    return prg, int(entry[1], 16)



def build_trse(args, work, name, mode):
    for filename in (f"{name}.ras", "modstep.tru", "bench.trse", "trse.ini"):
        shutil.copyfile(HERE / filename, work / filename)
    prg = work / f"{name}.prg"
    prg.unlink(missing_ok=True)
    output = command(args.trse, "-cli", "op=project", "project=bench.trse",
                     "settings=trse.ini", f"input_file={name}.ras", cwd=work)
    (work / "compiler.log").write_text(output)
    if not prg.exists():
        raise RuntimeError(f"TRSE did not produce {prg.name}\n{output}")
    listing = prg.with_suffix(".asm").read_text()
    if bool(re.search(r"\bjsr\s+(?:ModStep_)?DoubleStep\b", listing, re.I)) != (mode != "inline"):
        raise RuntimeError(f"unexpected TRSE call structure in {name}")
    entry = re.search(r"^al\s+\$([\da-fA-F]+) \.main_block_begin_$",
                      prg.with_suffix(".sym").read_text(), re.M)
    if not entry:
        raise RuntimeError(f"main entry missing in {name}")
    return prg, int(entry[1], 16)

def run_machine_prg(args, work, name, prg, entry, sample):
    result = work / f"run-{sample}.ram"
    steps = [
        *launch_program(prg), f"break {entry:04x}", "break store c001", "x",
        "stopwatch reset", "x", "stopwatch", save(result, 0xc000, 0xc001),
    ]
    log, cycles, wall = play(args, work, sample, steps)
    validate_result(int.from_bytes(result.read_bytes(), "little"), name, log)
    return cycles, wall


def build_rp(args, work, tool, mode):
    # This launcher lives in the cassette buffer, outside the packed app
    # and the runtime's overlays. All workload code comes from build_current.
    launcher = work / "launcher.asm"
    launcher.write_text(f'!source "{args.runtime.with_suffix(".sym")}"\n' +
                        (HERE / "runtime-harness.asm").read_text())
    prg = launcher.with_suffix(".prg")
    command("acme", "-f", "cbm", "-l", launcher.with_suffix(".sym"),
            "-o", prg, launcher, cwd=work)
    units = []
    source_modes = ("step", mode) if mode == "cross" else (mode,)
    for source in source_modes:
        raw = work / f"{tool}-{source}.source"
        raw.write_bytes((HERE / f"{tool}-{source}.pas").read_bytes().replace(b"\n", b"\r") + b"\0")
        units.append(raw)
    return prg, symbols(launcher.with_suffix(".sym")), units


def write_rpd(path, raw, expected_checksum):
    metadata, code = raw[:256], raw[256:]
    if len(raw) != 768 or metadata[:2] != b"RP":
        raise RuntimeError(f"malformed canonical object {path}")
    version = metadata[2]
    extended = version % 2 == 0
    payload = metadata[3] + (256 if extended else 0)
    code = code[:512 if extended else 256]
    stream = code[:256] + metadata + code[256:]
    total = rolling = 0
    for byte in stream:
        total = (total + byte) & 255
        rolling = (rolling + total) & 255
    checksum = bytes((total, rolling))
    if checksum != expected_checksum:
        raise RuntimeError(f"disk checksum mismatch for {path}")
    if not extended and 0 < payload <= 128 and not any(code[payload:]):
        stream = metadata + b"\xff" + code[:payload]
    path.write_bytes(stream + checksum)
    return {"file": str(path.name), "bytes": path.stat().st_size, "payload_bytes": payload,
            "object_version": version, "relocations": metadata[4], "imports": metadata[5]}


def run_rp(args, work, name, prg, s, units, sample):
    def address(label):
        return s[f"benchmark_{label}"]

    steps = [
        f'load "{args.runtime}" 0', f'load "{prg}" 0',
        *(f"break {address(label):04x}" for label in
          ("load_source", "built", "measure", "finished", "failed")),
        f"g {address('start'):04x}",
    ]
    captures = []
    for index, unit in enumerate(units):
        raw = work / f"run-{sample}-{unit.stem}.object"
        checksum = raw.with_suffix(".checksum")
        captures.append((unit, raw, checksum))
        steps.extend([
            f'bload "{unit}" 0 {s["source"]:04x}', "x",
            save(raw, s["meta"], s["meta"] + 0x2ff),
            save(checksum, s["checksum"], s["checksum"] + 1),
        ])
        if index + 1 < len(units):
            steps.extend([f"> {address('more_sources'):04x} 01", "x",
                          f"> {address('more_sources'):04x} 00"])
    result = work / f"run-{sample}.ram"
    steps.extend([
        "x", "stopwatch reset", "x", "stopwatch", save(result, address("result"), address("result")+1),
        f'm {s["last_error"]:04x} {s["error_at"]+1:04x}',
    ])
    log, cycles, wall = play(args, work, sample, steps, reu=True)
    if f"#4 (Stop on  exec {address('finished'):04x})" not in log or "#5 (Stop on  exec" in log:
        raise RuntimeError(f"{name}: Runtime Pascal build or run failed\n{log}")
    validate_result(int.from_bytes(result.read_bytes(), "little"), name, log)
    objects = [write_rpd(unit.with_suffix(".rpd"), raw.read_bytes(), checksum.read_bytes())
               for unit, raw, checksum in captures]
    return cycles, wall, objects


def benchmark(args, name):
    tool, mode = name.split("-")
    work = args.output / name
    work.mkdir(parents=True, exist_ok=True)
    prg = None
    if tool == "basic":
        prg = build_basic(work, name)
        samples = [run_basic(args, work, name, prg, sample) for sample in range(args.samples)]
    elif tool in ("cc65", "oscar", "trse"):
        if tool == "trse":
            prg, entry = build_trse(args, work, name, mode)
        else:
            prg, entry = build_c(args, work, name, tool, mode)
        samples = [run_machine_prg(args, work, name, prg, entry, sample)
                   for sample in range(args.samples)]
    else:
        prepared = build_rp(args, work, tool, mode)
        samples = [run_rp(args, work, name, *prepared, sample) for sample in range(args.samples)]

    cycles = [sample[0] for sample in samples]
    row = {"variant": name, "cycles": cycles, "pal_seconds": statistics.median(cycles) / PAL_HZ,
           "vice_process_wall_seconds": [sample[1] for sample in samples], "checksum": EXPECTED}
    if prg:
        row["prg_bytes"] = prg.stat().st_size
        row["prg_sha256"] = hashlib.sha256(prg.read_bytes()).hexdigest()
    else:
        row["objects"] = samples[0][2]
        row["rpd_bytes"] = sum(obj["bytes"] for obj in row["objects"])
        row["dll_payload_bytes"] = sum(obj["payload_bytes"] for obj in row["objects"])
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    variants = [f"{tool}-{mode}" for tool, modes in VARIANTS.items() for mode in modes]
    parser.add_argument("variants", nargs="*", metavar="VARIANT", help=", ".join(variants))
    parser.add_argument("--output", type=Path, default=ROOT / "build/moddouble")
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/combined/runtimepascal.prg")
    parser.add_argument("--vice", default=os.environ.get("VICE", "x64sc"))
    parser.add_argument("--oscar", default=os.environ.get("OSCAR64", "oscar64"))
    parser.add_argument("--oscar-include", type=Path)
    parser.add_argument("--trse", default=os.environ.get("TRSE", "trse"))
    parser.add_argument("--report", default="results.json", help="JSON filename under --output")
    parser.add_argument("--cc65-stack-locals", action="store_true",
                        help="use cc65 automatic locals instead of -Cl")
    parser.add_argument("--samples", type=int, default=1)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.runtime = args.runtime.resolve()
    if args.oscar_include:
        args.oscar_include = args.oscar_include.resolve()
    selected = args.variants or variants
    if set(selected) - set(variants) or len(set(selected)) != len(selected):
        parser.error("use unique benchmark variant names listed in --help")
    if min(args.samples, args.jobs) < 1:
        parser.error("--samples and --jobs must be positive")
    rows = {}
    errors = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = {executor.submit(benchmark, args, variant): variant for variant in selected}
        for future in as_completed(futures):
            variant = futures[future]
            try:
                row = future.result()
            except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as error:
                errors[variant] = str(error)
                print(f"{variant} FAILED\n{error}", flush=True)
            else:
                rows[variant] = row
                print(f"{variant:14} {row['pal_seconds']:10.6f} s {row['cycles']}", flush=True)

    report = {"iterations": ITERATIONS, "pal_hz": PAL_HZ, "warp": False, "speed_percent": 100,
              "runtime_prg_bytes": args.runtime.stat().st_size if args.runtime.exists() else None,
              "runtime_prg_sha256": hashlib.sha256(args.runtime.read_bytes()).hexdigest()
              if args.runtime.exists() else None,
              "results": [rows[variant] for variant in selected if variant in rows], "errors": errors}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / args.report).write_text(json.dumps(report, indent=2) + "\n")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
