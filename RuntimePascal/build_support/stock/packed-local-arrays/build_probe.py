"""Rebuild the packed-local-array prototypes."""
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import argparse
import os
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
PATCHES = Path(__file__).parent
sys.path.insert(0, str(ROOT / "tools"))

import build_combined


def assemble(tree, readyos=False):
    acme = os.environ.get("ACME", "acme")
    features = build_combined.FEATURES
    if readyos:
        features += build_combined.READYOS_FEATURES
    definitions = [f"-D{option}=1" for option in features]
    subprocess.run([acme, *definitions, "-f", "cbm", "--strict-segments", "-l", "app.sym",
                    "-o", "app.raw.prg", "src/main.asm"], cwd=tree, check=True)
    layout = (tree / "app.sym").read_bytes()
    (tree / "frame-arena.sym").write_bytes(layout)
    for seed in ("framearenaseed", "framepackedseed"):
        subprocess.run([acme, "-f", "plain", "--strict-segments", "-o", seed + ".bin",
                        "src/" + seed + ".asm"], cwd=tree, check=True)
    if readyos:
        (tree / "app-layout.sym").write_bytes(layout)
        subprocess.run([acme, "-f", "plain", "--strict-segments", "-o", "record-stock.bin",
                        "-l", "record-stock.sym", "src/recordstockseed.asm"], cwd=tree, check=True)


def pack(tree, output, reduced):
    sys.path.insert(0, str(tree / "tools"))
    import pack_boot

    layout = (tree / "app.sym").read_bytes()
    symbols = {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", layout.decode("ascii"))}
    inputs = (tree / "app.raw.prg").read_bytes(), symbols
    runtime_seeds = {
        "frame_arena_seed": (tree / "framearenaseed.bin").read_bytes(),
        "frame_packed_seed": (tree / "framepackedseed.bin").read_bytes(),
    }
    if reduced:
        base_pack = pack_boot.pack_main_seed
        macro_seed = symbols["boot_typed_seed"] - 1

        def omit_native_macro_seed(*args, **kwargs):
            seeds, *metadata = base_pack(*args, **kwargs)
            # A zero DMA length denotes 64 KiB.
            return ((*seeds[:macro_seed], b"\0", *seeds[macro_seed + 1:]), *metadata)

        pack_boot.pack_main_seed = omit_native_macro_seed

    image = pack_boot.pack_boot(*inputs, **runtime_seeds)
    output.mkdir(parents=True, exist_ok=True)
    (output / "probe.prg").write_bytes(image)
    (output / "probe.sym").write_bytes(layout)
    print(f"Standalone image is {len(image):,} bytes.", flush=True)


def pack_readyos(tree, output, *, record_schema_seed=None, schema_publisher=None, schema_qualifier=None):
    output.mkdir(parents=True, exist_ok=True)
    schema_args = [] if record_schema_seed is None else ["--record-schema-seed", record_schema_seed]
    if schema_publisher is not None:
        schema_args.extend(["--schema-publisher", schema_publisher])
    if schema_qualifier is not None:
        schema_args.extend(["--schema-qualifier", schema_qualifier])
    subprocess.run([sys.executable, "tools/pack_boot.py", "app.raw.prg", "app.sym",
                    output / "probe.prg", "--seed-output", output / "probe.seed",
                    "--comparison-output", output / "probe.compare",
                    "--frame-arena-seed", "framearenaseed.bin",
                    "--frame-packed-seed", "framepackedseed.bin",
                    "--record-stock", "record-stock.bin", "--record-symbols", "record-stock.sym",
                    *schema_args],
                   cwd=tree, check=True)
    (output / "probe.sym").write_bytes((tree / "app.sym").read_bytes())
    print(f"ReadyOS image is {(output / 'probe.prg').stat().st_size:,} bytes.", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--reduced", action="store_true", help="replay the initial VICE-only image")
    mode.add_argument("--readyos", action="store_true", help="build the ReadyOS candidate")
    mode.add_argument("--readyos-workspace", action="store_true",
                      help="include the separate ReadyOS record backup")
    mode.add_argument("--readyos-owned-frame", action="store_true",
                      help="keep ReadyOS Run frame code in the owned compiler bank when available")
    mode.add_argument("--readyos-bankless-stock", action="store_true",
                      help="move the bankless frame and record stock out of the heap")
    mode.add_argument("--readyos-fileless-resume", action="store_true",
                      help="restore Run helpers after launcher resume without the compiler file")
    mode.add_argument("--readyos-macro-compact", action="store_true",
                      help="isolate bankless Run and record stock from the native macro map")
    args = cli.parse_args()
    fileless = args.readyos_fileless_resume or args.readyos_macro_compact
    bankless = args.readyos_bankless_stock or fileless
    owned = args.readyos_owned_frame or bankless
    workspace = args.readyos_workspace or owned
    readyos = args.readyos or workspace
    with TemporaryDirectory(prefix="rp-packed-frame-probe-") as temporary:
        stage = Path(temporary) / "app"
        flavor = "runtimepascal-readyos" if readyos else "runtimepascal"

        def stage_app(tree, products, name, features, *, seed=False, desktop=False):
            if name == flavor:
                copytree(tree, stage)

        build_combined.compile_app = stage_app
        build_combined.build(disk=False, base=build_combined.BASE, packed_arrays=False)
        patches = ["readyos.patch"] if readyos else ["standalone.patch"]
        if workspace:
            patches.append("readyos-record-workspace.patch")
        if owned:
            patches.append("readyos-owned-frame.patch")
        if bankless:
            patches.append("readyos-bankless-stock.patch")
        if fileless:
            patches.append("readyos-fileless-resume.patch")
        if args.readyos_macro_compact:
            patches.append("readyos-macro-compact.patch")
        if not args.reduced and not readyos:
            patches.append("cold-linker.patch")
        for patch in patches:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i", PATCHES / patch],
                           cwd=stage, check=True)
        assemble(stage, readyos)
        if readyos:
            pack_readyos(stage, args.output.resolve())
        else:
            pack(stage, args.output, args.reduced)


if __name__ == "__main__":
    main()
