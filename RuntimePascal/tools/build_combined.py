"""Build the current Pascal and assembly compiler for standalone and ReadyOS."""
import argparse
import os
from pathlib import Path
import re
from shutil import copytree, ignore_patterns
import subprocess
import sys
from tempfile import TemporaryDirectory

from build_editor_overlay import build_editor_overlay
from build_project_reu import build_reu_payload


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
DESKTOP_COMPANIONS = (("rpmenu", "rpedit", "rpexps", "rpprjs", "rpworks", "rppascs"),
                      ("rpmenh", "rpedith", "rpexph", "rpprjh", "rpworkh", "rppasch"))
DESKTOP_INSTALLERS = ("rpinsh", "rpinph")
DESKTOP_REU = (("rpreubs", "rpreuhs"), ("rpreubh", "rpreuhh"))
DESKTOP_EXAMPLES = (
    "large.rpa", "largem.asm", "largeh.asm",
    "reudemo.rpa", "reudemo.asm", "reucode.pas",
    "starloom.rpa", "starloom.pas", "loombar.asm", "loomart.asm", "loomhud.asm",
)


def patch_source(tree, patches):
    for name in patches:
        subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                        PATCHES / (name + ".patch")], cwd=tree, check=True)


def stage_desktop(tree):
    def substitute(path, before, after):
        content = path.read_text()
        if content.count(before) != 1:
            raise ValueError(f"Desktop integration expected one anchor in {path.name}")
        path.write_text(content.replace(before, after))

    for source, destination in (("gateway.asm", "desktopgateway.asm"),
                                ("editor_mount.asm", "desktopeditmount.asm"),
                                ("companion.inc", "desktop_companion.inc")):
        (tree / "src" / destination).write_bytes((ROOT / "ui" / source).read_bytes())
    main = tree / "src/main.asm"
    content = main.read_text()
    start = content.index("\nshell_help:\n")
    end = content.index("\nend_shell_help:", start)
    main.write_text(content[:start] + """
!if name_length <> $5eb8 | disk_name <> $5eb9 { !error "Desktop filename fields moved" }
!if call_names <> $5900 | compiler_key_ram < $5d00 { !error "Desktop menu overlaps the compiler's call helpers" }
shell_help:
!pseudopc $033c {
    !source "src/desktopgateway.asm"
    !if * > $0400 { !error "Desktop input crosses the tape work area" }
}
""" + content[end:])
    substitute(main, '    !source "src/editor.asm"', '    !source "src/desktopeditmount.asm"')
    substitute(main, "edit_packed_end = run_dll_ram+((window+editor_size-run_dll_ram+$1ff)/$200)*$200",
               "edit_packed_end = run_dll_end")
    # Edit is mounted from disk in this build. Use part of its unused
    # packed capacity for the gateway without moving the DLL cache.
    substitute(main, "shell_help_token_bytes = $9b", "shell_help_token_bytes = $9b+$30")
    budget, = re.findall(r"^phase_token_budget = [^\n]+", content, re.MULTILINE)
    substitute(main, budget, budget + "-$30")
    # The desktop admits its complete editor from disk. Keep the cold upload
    # for the Parse arena, which shares the classic editor's bootstrap code.
    substitute(main, "!word editor_boot_stage+editor_size, seed_edit_extension, end_edit_extension-seed_edit_extension\n",
               "")
    cache = tree / "src/editcache.asm"
    cache_code = cache.read_text()
    arena_upload = cache_code.index("    lda #>edit_arena_reu")
    cache.write_text("seed_editor_cache:\n" + cache_code[arena_upload:])
    (tree / "src/editmodal.asm").write_text("")
    (tree / "src/editreu.asm").write_text("")
    arena = tree / "src/editarena.asm"
    arena_code = arena.read_text()
    arena.write_text(arena_code[arena_code.index("swap_parse_arena:"):])
    shell = tree / "src/standalone.asm"
    substitute(shell, "    ldx #<load_stage\n    ldy #>load_stage\n    jsr say\n",
               "    ldx #<desktop_ready\n    ldy #>desktop_ready\n    jsr say\n")
    substitute(shell, ".dispatch:\n    jsr find_shell_command",
               ".dispatch:\n    jsr desktop_command")
    substitute(shell, "\n.edit:\n", "\n.edit:\ndesktop_edit_again = .edit\n")
    substitute(shell, "    jsr window\n    cmp #$85",
               "    jsr desktop_editor_window\n    cmp #$85")
    substitute(tree / "tools/pack_boot.py", 'symbols["load_stage"], data[help_start:help_end]',
               'symbols["desktop_entry"], data[help_start:help_end]')


def descriptor_options(prefix, data):
    return [f"-D{prefix}_size={len(data)}", f"-D{prefix}_sum={sum(data) & 255}"]


def build_desktop_companions(tree, products, symbols, hosted, acme):
    menu, editor, exporter, project, worker, pascal = (products / name for name in DESKTOP_COMPANIONS[hosted])
    build_editor_overlay(symbols, editor, source_root=tree)
    wrapper = tree / "desktop-app.asm"
    command = [acme, "-f", "plain", "--strict-segments"]

    def overlay(target, parent_symbols, source, options=()):
        wrapper.write_text(f'!source "{parent_symbols}"\n!source "ui/{source}"\n')
        subprocess.run([*command, *options, "-l", target.with_suffix(".sym"), "-o", target, wrapper],
                       cwd=ROOT, check=True)

    def installable(target, parent_symbols, source, installer, options=None):
        options = [] if options is None else options
        if hosted:
            overlay(target, parent_symbols, source, options + descriptor_options("desktop_install", b""))
            installer = products / installer
            overlay(installer, target.with_suffix(".sym"), "install_companion.asm")
            options += descriptor_options("desktop_install", installer.read_bytes())
        overlay(target, parent_symbols, source, options)

    installable(exporter, symbols, "app_export.asm", DESKTOP_INSTALLERS[0])
    overlay(worker, symbols, "project_worker.asm")
    worker_symbols = worker.with_suffix(".sym")
    reu_options = []
    for host_runtime, name in enumerate(DESKTOP_REU[hosted]):
        payload = build_reu_payload(ROOT, tree, acme, host_runtime)
        target = products / name
        wrapper.write_text(f'!source "{worker_symbols}"\n!source "ui/project_reu.asm"\n' + payload)
        subprocess.run([*command, "-o", target, wrapper], cwd=ROOT, check=True)
        reu_options += descriptor_options("desktop_reu_host" if host_runtime else "desktop_reu_basic",
                                          target.read_bytes())
    layout = dict(re.findall(r"^\s*(\w+)\s*=\s*(\$[0-9a-fA-F]+)", worker_symbols.read_text(), re.MULTILINE))
    overlay(pascal, symbols, "project_pascal.asm", (
        f'-Ddesktop_main_link={layout["rp_wide_length"]}',
        f'-Ddesktop_main_names={layout["rp_wide_reference_count"]}',
    ))
    installable(project, worker_symbols, "project_control.asm", DESKTOP_INSTALLERS[1],
                descriptor_options("desktop_worker", worker.read_bytes())
                + descriptor_options("desktop_pascal", pascal.read_bytes()) + reu_options)
    export_options = descriptor_options("desktop_app", exporter.read_bytes())
    project_options = descriptor_options("desktop_project", project.read_bytes())
    subprocess.run([*command, *export_options, *project_options, f"-Ddesktop_hosted={int(hosted)}",
                    "-o", menu, "ui/menu.asm"], cwd=ROOT, check=True)
    return (descriptor_options("desktop_overlay", menu.read_bytes())
            + descriptor_options("desktop_editor", editor.read_bytes()))


def compile_app(tree, products, name, features, *, seed=False, desktop=False):
    raw = tree / "app.raw.prg"
    symbols = products / (name + ".sym")
    image = products / (name + ".prg")
    acme = os.environ.get("ACME", "acme")
    options = [f"-D{feature}=1" for feature in features]
    compile_command = [acme, *options, "-f", "cbm", "--strict-segments", "-l", symbols,
                       "-o", raw]
    main = "src/main.asm"
    if desktop:
        stage_desktop(tree)
        # Placeholder byte operands expose the host's final symbol addresses.
        placeholders = (descriptor_options("desktop_overlay", b"")
                        + descriptor_options("desktop_editor", b""))
        subprocess.run([*compile_command, *placeholders, main], cwd=tree, check=True)
        compile_command.extend(build_desktop_companions(tree, products, symbols, seed, acme))
    subprocess.run([*compile_command, main], cwd=tree, check=True)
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


def build(*, disk, base, output=None, packed_arrays=True, desktop=False):
    output = output if output is not None else ROOT / ("build/desktop" if desktop else "build/combined")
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
        compile_app(standalone, products, "runtimepascal", FEATURES, desktop=desktop)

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
                    (*FEATURES, *READYOS_FEATURES), seed=True, desktop=desktop)
        if disk:
            package_disk(common, products, base)
            if desktop:
                files = [products / name for group in DESKTOP_COMPANIONS for name in group]
                files += [products / name for name in DESKTOP_INSTALLERS]
                files += [products / name for group in DESKTOP_REU for name in group]
                for name in DESKTOP_EXAMPLES:
                    source = common / name
                    source.write_bytes((ROOT / "examples/apps" / name).read_bytes().replace(b"\n", b"\r"))
                    files.append(source)
                for source in files:
                    subprocess.run([os.environ.get("C1541", "c1541"), products / "runtimepascal.d81",
                                    "-write", source, source.name + ",s"], check=True,
                                   stdout=subprocess.DEVNULL)

        for product in sorted(products.iterdir()):
            destination = output / product.name
            product.replace(destination)
            print(destination.relative_to(ROOT) if destination.is_relative_to(ROOT) else destination)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--disk", action="store_true", help="package both boot paths on one D81")
    cli.add_argument("--desktop", action="store_true", help="build the native desktop preview")
    cli.add_argument("--readyos-base", type=Path, default=BASE)
    cli.add_argument("--output", type=Path, help="stage products in a separate directory")
    args = cli.parse_args()
    build(disk=args.disk, base=args.readyos_base.resolve(),
          output=args.output.resolve() if args.output else None, desktop=args.desktop)
