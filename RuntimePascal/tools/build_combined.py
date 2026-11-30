"""Build the current Pascal and assembly compiler for standalone and ReadyOS."""
import argparse
import os
from pathlib import Path
from shutil import copytree, ignore_patterns
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "local" / "readyos-v0.5-d81.d81"
PATCHES = ROOT / "build_support/patches"
COMPARISON_FILE = "rpcmpd,s"
SHARED_PATCHES = (
    "typed-abi-publication",
    "typed-pascal-calls",
    "typed-pascal-declarations",
    "typed-pascal-scalar-var",
    "typed-pascal-frame-var",
    "typed-pascal-indexed-var",
    "typed-pascal-open-element-var",
    "typed-pascal-pointer-var",
    "typed-pascal-reu-var",
    "typed-pascal-qualified-var",
    "typed-native-assembly-prototype",
    "typed-native-assembly-readyos",
    "typed-native-assembly-prepared",
    "typed-native-assembly-frame-var",
    "typed-native-assembly-indexed-var",
    "typed-pascal-record-var-disambiguation",
    "typed-native-assembly-pointer-var",
    "typed-native-assembly-open-element-var",
    "typed-native-assembly-qualified-var",
    "typed-cold-boot-room",
    "typed-readyos-full-banked-snapshot",
    "typed-boolean-expression-values",
    "typed-compact-boolean-operands",
    "typed-mixed-string-runtime",
    "typed-mixed-string-standalone-parser",
    "typed-mixed-string-readyos",
)
STANDALONE_PATCHES = (
    "typed-public-array-wire",
    "typed-public-array-owner",
    "typed-public-array-caller",
    "typed-public-array-index",
    "standalone-array-pointer-results",
)
READYOS_PATCHES = (
    "readyos-cold-seed-file",
    "readyos-resident-tool-snapshot",
    "readyos-public-array-wire",
    "readyos-public-array-owner",
    "readyos-public-array-callers",
    "typed-private-pointer-results",
)
FRONTEND_PATCHES = (
    "pointer-postfix", "public-pointer", "public-pointer-uses",
    "public-pointer-var-calls", "typed-import-interning", "bare-pointer-calls",
    "string-literal-length", "grouped-string-length", "byte-string-length",
)
FEATURES = (
    "public_array_wire", "pointer_results", "pointer_postfix", "public_pointer",
    "public_pointer_use", "public_pointer_var_calls", "intern_typed_imports",
    "bare_pointer_calls",
)
READYOS_FEATURES = (
    "hosted", "host_seed_file", "host_resident_snapshot", "public_array_native",
    "public_array_callers",
)
EXAMPLES = ("grid", "grid2", "gridbad", "rowread", "viewgrid", "lenlit",
            "grouplen", "strcount", "strcnt2", "countuse", "byteseq", "bytelen", "catcmp",
            "recptr", "recrowp", "recframe", "locrec", "recasgn", "unitcopy",
            "rowcopy", "mixcopy", "ptrcopy", "frmcopy", "bigframe")


def patch_source(tree, patches):
    for name in patches:
        subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                        PATCHES / (name + ".patch")], cwd=tree, check=True)


def compile_app(tree, products, name, features, *, seed=False):
    raw = tree / "app.raw.prg"
    symbols = products / (name + ".sym")
    image = products / (name + ".prg")
    acme = os.environ.get("ACME", "acme")
    options = [f"-D{feature}=1" for feature in features]
    subprocess.run([acme, *options, "-f", "cbm",
                    "--strict-segments", "-l", symbols, "-o", raw, "src/main.asm"],
                   cwd=tree, check=True)
    app_layout = symbols.read_bytes()
    (tree / "frame-arena.sym").write_bytes(app_layout)
    frame_seed = tree / "frame-arena.bin"
    subprocess.run([acme, "-f", "plain", "--strict-segments", "-o", frame_seed,
                    "src/framearenaseed.asm"], cwd=tree, check=True)
    frame_packet = ["--frame-arena-seed", frame_seed]
    if (tree / "src/framepackedseed.asm").is_file():
        packed_layout = tree / "framepackedseed.bin"
        subprocess.run([acme, "-f", "plain", "--strict-segments", "-o", packed_layout,
                        "src/framepackedseed.asm"], cwd=tree, check=True)
        frame_packet.extend(("--frame-packed-seed", packed_layout))
    packet = ["--seed-output", products / (name + ".seed"),
              "--comparison-output", products / (name + ".compare")] if seed else []
    if seed:
        (tree / "app-layout.sym").write_bytes(app_layout)
        record_stock = tree / "record-stock.bin"
        record_symbols = tree / "record-stock.sym"
        subprocess.run([acme, "-f", "plain", "--strict-segments", "-o", record_stock,
                        "-l", record_symbols, "src/recordstockseed.asm"], cwd=tree, check=True)
        packet.extend(("--record-stock", record_stock, "--record-symbols", record_symbols))
    subprocess.run([sys.executable, "tools/pack_boot.py", raw, symbols, image, *packet, *frame_packet],
                   cwd=tree, check=True)
    if seed:
        known = {line.partition(b"=")[0].strip() for line in app_layout.splitlines()}
        with symbols.open("ab") as combined:
            for line in record_symbols.read_bytes().splitlines(keepends=True):
                if line.partition(b"=")[0].strip() not in known:
                    combined.write(line)


def package_disk(tree, products, base):
    disk = products / "runtimepascal.d81"
    subprocess.run([sys.executable, "tools/readyos_disk.py", "--base", base,
                    "--app", products / "runtimepascal-readyos.prg",
                    "--seed-file", products / "runtimepascal-readyos.seed",
                    "--standalone", products / "runtimepascal.prg", "--output", disk],
                   cwd=tree, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([os.environ.get("C1541", "c1541"), disk, "-write",
                    products / "runtimepascal-readyos.compare", COMPARISON_FILE],
                   check=True, stdout=subprocess.DEVNULL)
    for name in EXAMPLES:
        filename = name + ".pas"
        source = tree / filename
        text = (tree / "examples" / filename).read_bytes()
        source.write_bytes(text.replace(b"\n", b"\r"))
        subprocess.run([os.environ.get("C1541", "c1541"), disk, "-write", source,
                        filename + ",s"], check=True, stdout=subprocess.DEVNULL)


def build(*, disk, base, output=None, packed_arrays=True):
    output = output if output is not None else ROOT / "build/combined"
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="compile-", dir=output) as temporary:
        work = Path(temporary)
        common = work / "common"
        products = work / "products"
        products.mkdir()
        for directory in ("src", "tools", "examples"):
            copytree(ROOT / directory, common / directory,
                     ignore=ignore_patterns("__pycache__", "*.orig"))
        patch_source(common, SHARED_PATCHES)

        standalone = work / "standalone"
        copytree(common, standalone)
        patch_source(standalone, (*STANDALONE_PATCHES,
                                  *(f"standalone-{name}" for name in FRONTEND_PATCHES),
                                  "string-comparison-lookahead",
                                  "string-comparison-runtime",
                                  "string-comparison-frontend",
                                  "standalone-cold-bootstrap-prefix",
                                  "standalone-string-expression-comparison",
                                  "standalone-record-pointer",
                                  "standalone-frame-record-pointer",
                                  "standalone-local-record-value",
                                  "standalone-local-record-copy",
                                  "local-record-copy-frontend",
                                  "standalone-unit-record-copy",
                                  "unit-record-copy-frontend",
                                  "standalone-row-record-copy",
                                  "row-record-copy-frontend",
                                  "mixed-record-copy-frontend",
                                  "standalone-pointer-record-copy",
                                  "pointer-record-copy-frontend",
                                  "standalone-frame-arena-copy",
                                  "frame-arena-copy"))
        if packed_arrays:
            patch_source(standalone, ("runtimepascal-packed-arrays",))
        compile_app(standalone, products, "runtimepascal", FEATURES)

        patch_source(common, (*READYOS_PATCHES,
                              *(f"readyos-{name}" for name in FRONTEND_PATCHES),
                              "string-comparison-lookahead",
                              "string-comparison-runtime",
                              "string-comparison-frontend",
                              "readyos-backed-comparison-runtime",
                              "readyos-backed-comparison-frontend",
                              "readyos-bankless-comparison",
                              "readyos-record-pointer",
                              "readyos-frame-record-pointer",
                              "readyos-local-record-value",
                              "readyos-local-record-copy",
                              "local-record-copy-frontend",
                              "readyos-unit-record-copy",
                              "unit-record-copy-frontend",
                              "readyos-row-record-copy",
                              "row-record-copy-frontend",
                              "mixed-record-copy-frontend",
                              "readyos-pointer-record-copy",
                              "pointer-record-copy-frontend",
                              "readyos-frame-arena-copy",
                              "frame-arena-copy",
                              "readyos-cold-compiler-stock"))
        if packed_arrays:
            patch_source(common, ("runtimepascal-readyos-packed-arrays",))
        compile_app(common, products, "runtimepascal-readyos",
                    (*FEATURES, *READYOS_FEATURES), seed=True)
        if disk:
            package_disk(common, products, base)

        for product in sorted(products.iterdir()):
            destination = output / product.name
            product.replace(destination)
            print(destination.relative_to(ROOT) if destination.is_relative_to(ROOT) else destination)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--disk", action="store_true", help="package both boot paths on one D81")
    cli.add_argument("--readyos-base", type=Path, default=BASE)
    cli.add_argument("--output", type=Path, help="stage products in a separate directory")
    args = cli.parse_args()
    build(disk=args.disk, base=args.readyos_base.resolve(),
          output=args.output.resolve() if args.output else None)
