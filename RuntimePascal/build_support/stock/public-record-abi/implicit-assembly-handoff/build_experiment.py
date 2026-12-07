"""Build the signed Assembly call experiments from the current record profiles."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
import re
from runpy import run_path
from shutil import copyfile, copytree, ignore_patterns
from struct import pack
from subprocess import run
from sys import argv
from tempfile import TemporaryDirectory


experiment = Path(__file__).resolve().parent
saved_results = experiment.parent.parent / "saved-function-result"
scalar_promotions = experiment.parent.parent / "scalar-promotions"
named_strings = experiment.parent.parent / "named-string-constants"
string_value_stock = experiment.parent.parent / "bounded-string-values" / "build_stock.py"
cli = ArgumentParser(description=__doc__)
cli.add_argument("output", type=Path)
mode = cli.add_mutually_exclusive_group()
mode.add_argument("--discovery", action="store_true", help="instrument the native body graph")
mode.add_argument("--graph-stock", action="store_true", help="load the native graph from checked disk stock")
cli.add_argument("--standalone", action="store_true", help="build the standalone checked graph stock")
cli.add_argument("--graph-cache", action="store_true", help="retain checked graph stock in REU between Builds")
cli.add_argument("--graph-qualify", action="store_true", help="qualify discovered signed gates during Build")
macro_recovery_mode = cli.add_mutually_exclusive_group()
macro_recovery_mode.add_argument("--readyos-macro-stock", action="store_true",
                                 help="try native recovery of the app-bank stock borrowed by long macros")
macro_recovery_mode.add_argument("--readyos-macro-graph-spill", action="store_true",
                                 help="use compiler-bank archives or recover app stock at compiler return")
cli.add_argument("--transient-run-providers", action="store_true",
                 help="stage provider packets in idle string scratch before Run")
cli.add_argument("--indexed-run-checkout", action="store_true",
                 help="package indexed Run stock and clear its activation on phase exit")
cli.add_argument("--string-value-run-loan", action="store_true",
                 help="mount the string value loader in the existing indexed Run loan")
cli.add_argument("--string-signature-preview", "--readyos-string-signature-preview", action="store_true",
                 help="exercise the bounded-string signature storage experiment")
cli.add_argument("--indexed-native-binding", action="store_true",
                 help="resolve indexed Array imports in the native registry and linker")
cli.add_argument("--indexed-boot-mount", action="store_true",
                 help="install the indexed standalone Run gateway and seed its checked stock at boot")
cli.add_argument("--indexed-parse-mount", action="store_true",
                 help="install the standalone indexed pointer Parse helper at boot")
cli.add_argument("--indexed-catalog-mount", action="store_true",
                 help="validate indexed pointer catalogs from the standalone Link path")
cli.add_argument("--indexed-emit-mount", action="store_true",
                 help="emit indexed pointer catalogs from the standalone compiler")
cli.add_argument("--indexed-owned-mount", action="store_true",
                 help="install the ReadyOS indexed Run gateway in the owned compiler bank")
cli.add_argument("--indexed-bankless-mount", action="store_true",
                 help="try the bankless Run gateway restored from the ReadyOS compiler companion")
cli.add_argument("--indexed-bankless-build", action="store_true",
                 help="package the gateway loan around native ReadyOS Build")
cli.add_argument("--indexed-readyos-catalog", action="store_true",
                 help="load the catalog-aware validator from the ReadyOS Link path")
cli.add_argument("--indexed-readyos-emit", action="store_true",
                 help="emit the pointer catalog from the ReadyOS compiler")
cli.add_argument("--indexed-readyos-shared-parse", action="store_true",
                 help="build the shared scalar lowerer for the ReadyOS Parse placement probe")
cli.add_argument("--indexed-readyos-parse-mount", action="store_true",
                 help="mount the checked indexed parser during ordinary ReadyOS Pascal Build")
cli.add_argument("--indexed-readyos-parse-cache", action="store_true",
                 help="reuse the checked ReadyOS parser page in REU when Heap permits")
cli.add_argument("--indexed-pointer-results", action="store_true",
                 help="compile bracket suffixes on scalar pointer-returning calls")
cli.add_argument("--readyos-provider-prefix-return", action="store_true",
                 help="return the ReadyOS indexed Parse loan with a one-page provider fetch")
cli.add_argument("--readyos-case-label-ranges", action="store_true",
                 help="mount the ReadyOS case-range worker with checked Parse stock")
cli.add_argument("--standalone-case-label-ranges", action="store_true",
                 help="install the standalone case-range worker with the Parse scanner")
cli.add_argument("--standalone-saved-results", action="store_true",
                 help="exchange the standalone indexed Parse and Emit result workers from REU")
cli.add_argument("--readyos-saved-results", action="store_true",
                 help="borrow idle ReadyOS shell commands for the result workers")
cli.add_argument("--scalar-promotion", action="store_true",
                 help="promote byte values in word expressions and mixed-width relations")
cli.add_argument("--named-string-constants", action="store_true",
                 help="compile immutable named strings in the signed Pascal parser")
cli.add_argument("--standalone-named-index", action="store_true",
                 help="load checked indexed string support in the standalone Parse arena")
cli.add_argument("--readyos-named-index", action="store_true",
                 help="try checked indexed strings with a ReadyOS compiler bank")
cli.add_argument("--readyos-bankless-named-index", action="store_true",
                 help="mount the checked index worker on both ReadyOS profiles (enables decoded Parse stock)")
cli.add_argument("--readyos-decoded-parse", action="store_true",
                 help="try checked decoded stock before reusing packed ReadyOS Parse stock")
cli.add_argument("--readyos-retain-link-cache", action="store_true",
                 help="preserve the checked Link packet in the ReadyOS compiler bank")
cli.add_argument("--readyos-retain-record-cache", action="store_true",
                 help="retain the overwritten Record stock pages in the ReadyOS compiler bank")
cli.add_argument("--readyos-bankless-record-refill", action="store_true",
                 help="read only the missing Record stock pages during a warm bankless Build")
cli.add_argument("--readyos-stock-cache", action="store_true",
                 help="boot an app-owned cache of signed ReadyOS system-code packets")
cli.add_argument("--standalone-stock-cache", action="store_true",
                 help="boot a signed standalone system-code cache in REU bank two")
cli.add_argument("--public-ordinal-stock", action="store_true",
                 help="boot the signed public-ordinal phase workers in their own REU stock bank")
cli.add_argument("--public-ordinal-abi", action="store_true",
                 help="stage the experimental public ordinal DLL interface")
cli.add_argument("--public-ordinal-names", action="store_true",
                 help="stage the experimental compiler for qualified public ordinal names")
cli.add_argument("--probe-stage", type=Path, help="export assembled symbols and staged sources for native probes")
cli.add_argument("--frame-record-spans", action="store_true",
                 help="emit one checked frame span copy for a local Record assignment")
cli.add_argument("--readyos-key-spill-backing", action="store_true",
                 help="reserve a recoverable ReadyOS app-bank extent for overflow call keys")
cli.add_argument("--standalone-private-record-values", action="store_true",
                 help="install the checked private Record value workers in standalone F1")
cli.add_argument("--readyos-private-record-values", action="store_true",
                 help="install the checked private Record value workers in ReadyOS F1")
cli.add_argument("--public-record-values", action="store_true",
                 help="enable public Record value descriptors in the signed ABI")
cli.add_argument("--assembly-record-value-forwarding", action="store_true",
                 help="install the checked Assembly Record frame-copy worker")
cli.add_argument("--record-result-abi", action="store_true",
                 help="enable signed Record results, native returns and direct Assembly calls")
cli.add_argument("--record-value-selectors", action="store_true",
                 help="compile scalar selectors on Record value results")
cli.add_argument("--fixed-array-run-stock", action="store_true",
                 help="pack the checked fixed-array Run companion files")
cli.add_argument("--fixed-array-values", action="store_true",
                 help="enable the native fixed-array value ABI preview")
cli.add_argument("--record-aggregate-stock", action="store_true",
                 help="link checked aggregate Record Run stock for this host")
cli.add_argument("--ordinal-parse-stock", action="store_true",
                 help="mount the checked ordinal language Parse worker on each Build")
cli.add_argument("--ordinal-link-stock", action="store_true",
                 help="prepare checked ordinal Link and qualification companions")
cli.add_argument("--ordinal-guard-abi", action="store_true",
                 help="enable signed guard-only ordinal DLL admission and Run")
cli.add_argument("--standalone-private-ordinals", action="store_true",
                 help="enable the checked standalone private ordinal Build preview")
cli.add_argument("--readyos-private-ordinals", action="store_true",
                 help="enable the checked ReadyOS private ordinal Build preview")
args = cli.parse_args()
ordinal_syntax = environ.get("SIGNED_RUNTIME_ORDINAL_LOOPS") == "1"
ordinal_steps = environ.get("SIGNED_RUNTIME_ORDINAL_STEPS") == "1"
ordinal_var = environ.get("SIGNED_RUNTIME_ORDINAL_VAR") == "1"
if ordinal_var and not (args.public_ordinal_names and environ.get("SIGNED_RUNTIME_ORDINAL_NOMINAL") == "1"):
    cli.error("Private checked ordinal references require the named ordinal compiler")
if ordinal_steps and not (args.public_ordinal_names and environ.get("SIGNED_RUNTIME_ORDINAL_NOMINAL") == "1"):
    cli.error("Checked ordinal steps require the named ordinal compiler")
ordinal_array_domains = any(environ.get(option) == "1" for option in (
    "SIGNED_RUNTIME_ORDINAL_ARRAYS", "SIGNED_RUNTIME_ORDINAL_ENUM_ARRAYS",
))
if ordinal_array_domains and not args.public_ordinal_names:
    cli.error("ordinal array domains require the checked Parse stock from --public-ordinal-names")
if args.public_ordinal_abi and not (args.public_ordinal_stock and args.record_aggregate_stock):
    cli.error("--public-ordinal-abi requires --public-ordinal-stock and --record-aggregate-stock")
if args.public_ordinal_names and not args.public_ordinal_abi:
    cli.error("--public-ordinal-names requires --public-ordinal-abi")
if args.record_value_selectors and not (args.record_aggregate_stock and args.record_result_abi):
    cli.error("--record-value-selectors requires --record-aggregate-stock and --record-result-abi")
if args.standalone_private_ordinals:
    if not args.standalone:
        cli.error("--standalone-private-ordinals only applies to standalone")
if args.readyos_private_ordinals and (args.standalone or not args.readyos_macro_graph_spill):
    cli.error("--readyos-private-ordinals requires the signed ReadyOS macro-graph profile")
if args.standalone_private_ordinals or args.readyos_private_ordinals:
    args.ordinal_parse_stock = True
    args.ordinal_guard_abi = True
if args.fixed_array_run_stock and not args.string_signature_preview:
    cli.error("--fixed-array-run-stock requires the signed string-signature profile")
if args.fixed_array_values and not (args.graph_stock and args.string_signature_preview):
    cli.error("--fixed-array-values requires --graph-stock and --string-signature-preview")
if args.record_aggregate_stock and not args.fixed_array_values:
    cli.error("--record-aggregate-stock requires --fixed-array-values")
if args.ordinal_parse_stock and not (args.record_aggregate_stock and args.string_value_run_loan):
    cli.error("--ordinal-parse-stock requires --record-aggregate-stock and --string-value-run-loan")
if args.ordinal_link_stock and not args.record_aggregate_stock:
    cli.error("--ordinal-link-stock requires --record-aggregate-stock")
if args.ordinal_guard_abi and not args.record_aggregate_stock:
    cli.error("--ordinal-guard-abi requires --record-aggregate-stock")
if args.record_result_abi and not (args.public_record_values and args.assembly_record_value_forwarding):
    cli.error("--record-result-abi requires --public-record-values and --assembly-record-value-forwarding")
if args.assembly_record_value_forwarding and not (args.public_record_values and args.graph_qualify):
    cli.error("Assembly value forwarding requires signed public Record values and graph qualification")
if args.public_record_values and not (args.standalone_private_record_values or args.readyos_private_record_values):
    cli.error("--public-record-values requires the private Record value worker for this host")
if args.readyos_private_record_values:
    if args.standalone or not (args.graph_qualify and args.frame_record_spans and args.readyos_provider_prefix_return):
        cli.error("--readyos-private-record-values requires signed ReadyOS, frame spans and provider return")
    args.readyos_key_spill_backing = True
if args.readyos_key_spill_backing and (args.standalone or not args.graph_qualify):
    cli.error("--readyos-key-spill-backing requires the signed ReadyOS profile")
if args.standalone_private_record_values and not (args.standalone and args.frame_record_spans):
    cli.error("--standalone-private-record-values requires standalone and --frame-record-spans")
args.readyos_named_index |= args.readyos_bankless_named_index
args.readyos_decoded_parse |= args.readyos_bankless_named_index
if args.readyos_bankless_record_refill:
    args.readyos_retain_record_cache = True
if args.indexed_readyos_parse_cache:
    args.indexed_readyos_parse_mount = True
if args.indexed_readyos_parse_mount:
    args.indexed_readyos_shared_parse = True
if args.standalone and not args.graph_stock:
    cli.error("--standalone requires --graph-stock")
if args.graph_cache and not args.graph_stock:
    cli.error("--graph-cache requires --graph-stock")
if args.graph_qualify and not args.graph_stock:
    cli.error("--graph-qualify requires --graph-stock")
if args.readyos_macro_stock and (args.standalone or not args.indexed_bankless_build or not args.graph_qualify):
    cli.error("--readyos-macro-stock requires the signed ReadyOS Build gateway")
if args.readyos_macro_graph_spill and not (
    not args.standalone and args.indexed_bankless_build and args.graph_cache and args.graph_qualify
    and args.assembly_record_value_forwarding
):
    cli.error("--readyos-macro-graph-spill requires the signed ReadyOS graph cache and Record value stock")
if args.transient_run_providers and not args.graph_qualify:
    cli.error("--transient-run-providers requires the signed graph profile")
if args.indexed_run_checkout and not args.transient_run_providers:
    cli.error("--indexed-run-checkout requires the transient Run layout")
if args.string_value_run_loan and not (args.indexed_boot_mount or args.indexed_bankless_mount):
    cli.error("--string-value-run-loan requires the native indexed Run checkout")
if args.string_value_run_loan and not (args.indexed_catalog_mount if args.standalone else args.indexed_readyos_catalog):
    cli.error("--string-value-run-loan requires the native Catalog Link layout")
if args.string_signature_preview:
    private_records = args.standalone_private_record_values if args.standalone else args.readyos_private_record_values
    if not (args.string_value_run_loan and private_records and args.record_result_abi):
        cli.error("the bounded-signature preview requires the host's string and Record value stock")
if args.indexed_native_binding and not args.indexed_run_checkout:
    cli.error("--indexed-native-binding requires the indexed Run stock")
if args.indexed_boot_mount and not (args.standalone and args.indexed_native_binding):
    cli.error("--indexed-boot-mount requires standalone native indexed binding")
if args.indexed_parse_mount and not args.indexed_boot_mount:
    cli.error("--indexed-parse-mount requires --indexed-boot-mount")
if args.indexed_catalog_mount and not args.indexed_parse_mount:
    cli.error("--indexed-catalog-mount requires --indexed-parse-mount")
if args.indexed_emit_mount and not args.indexed_catalog_mount:
    cli.error("--indexed-emit-mount requires --indexed-catalog-mount")
if args.indexed_owned_mount and (args.standalone or not args.indexed_native_binding):
    cli.error("--indexed-owned-mount requires ReadyOS native indexed binding")
if args.indexed_bankless_mount and not args.indexed_owned_mount:
    cli.error("--indexed-bankless-mount requires --indexed-owned-mount")
if args.indexed_bankless_build and not args.indexed_bankless_mount:
    cli.error("--indexed-bankless-build requires --indexed-bankless-mount")
if args.indexed_readyos_catalog and not args.indexed_bankless_build:
    cli.error("--indexed-readyos-catalog requires --indexed-bankless-build")
if args.indexed_readyos_emit and not args.indexed_readyos_catalog:
    cli.error("--indexed-readyos-emit requires --indexed-readyos-catalog")
if args.indexed_readyos_shared_parse and not args.indexed_readyos_emit:
    cli.error("--indexed-readyos-shared-parse requires --indexed-readyos-emit")
if args.indexed_pointer_results and not (args.indexed_emit_mount or args.indexed_readyos_parse_mount):
    cli.error("--indexed-pointer-results requires native Parse, Emit and Link for indexed pointers")
if args.readyos_provider_prefix_return and not (args.indexed_readyos_parse_mount and not args.standalone):
    cli.error("--readyos-provider-prefix-return requires the native ReadyOS indexed parser")
if args.readyos_case_label_ranges and not (args.indexed_readyos_parse_mount and not args.standalone):
    cli.error("--readyos-case-label-ranges requires the native ReadyOS indexed parser")
if args.standalone_case_label_ranges and not args.indexed_emit_mount:
    cli.error("--standalone-case-label-ranges requires the standalone indexed Emit pack layout")
if args.standalone_saved_results and not (args.standalone_case_label_ranges and args.indexed_pointer_results):
    cli.error("--standalone-saved-results requires the standalone range and indexed pointer result layout")
if args.readyos_saved_results and not (args.readyos_case_label_ranges and args.indexed_pointer_results):
    cli.error("--readyos-saved-results requires the ReadyOS range and indexed pointer result layout")
if args.scalar_promotion and not (args.standalone_saved_results or args.readyos_saved_results):
    cli.error("--scalar-promotion requires the signed saved-result compiler layout")
if args.named_string_constants and not (args.scalar_promotion and
                                       (args.standalone or args.indexed_bankless_build)):
    cli.error("--named-string-constants requires the signed compiler and its native boot stock")
if args.standalone_named_index and not (args.standalone and args.named_string_constants
                                       and args.standalone_saved_results):
    cli.error("--standalone-named-index requires standalone saved results and named string constants")
if args.readyos_named_index and not (not args.standalone and args.named_string_constants
                                    and args.readyos_saved_results):
    cli.error("--readyos-named-index requires ReadyOS saved results and named string constants")
if args.readyos_decoded_parse and not (args.readyos_saved_results and args.indexed_readyos_parse_cache):
    cli.error("--readyos-decoded-parse requires the ReadyOS saved results and Parse cache")
if args.readyos_retain_link_cache and not args.indexed_readyos_catalog:
    cli.error("--readyos-retain-link-cache requires the ReadyOS catalog validator")
if args.readyos_retain_record_cache and not (args.indexed_bankless_build and args.indexed_readyos_catalog):
    cli.error("--readyos-retain-record-cache requires the ReadyOS bankless Build and catalog layouts")
output = args.output.resolve()
builder = experiment.parent.parent / "routine-local-strings" / "build_probe.py"
build = run_path(str(builder))
assemble_base = build["BUILD"]["assemble"]
pack_readyos_base = build["BUILD"]["pack_readyos"]
macro_spill = run_path(str(experiment / "readyos_macro_spill.py")) if args.readyos_macro_graph_spill else None
private_record = None
if args.standalone_private_record_values or args.readyos_private_record_values:
    profile_script = "native_standalone.py" if args.standalone else "native_readyos.py"
    private_record = run_path(str(experiment.parent.parent / "record-value-frames" / profile_script))


def assemble(stage, readyos):
    assemble_base(stage, readyos)
    if private_record is None:
        return
    for _ in range(4):
        routes, _ = private_record["build_workers"](stage)
        previous = private_record["read_symbols"](stage / "src/record-value-entries.asm")
        if previous == routes:
            return
        private_record["write_routes"](stage, routes)
        assemble_base(stage, readyos)
    raise ValueError("Private Record stock did not converge after linking its entries")


def assemble_graph_file(stage, name, target):
    copyfile(stage / "app.sym", stage / "layout.sym")
    copyfile(stage / "src" / "usedlookup.asm", stage / "usedlookup.asm")
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", target, name],
        cwd=stage, check=True)


def configure_named_strings(stage, readyos):
    copyfile(named_strings / "worker.asm", stage / "named-string-worker.asm")
    copyfile(named_strings / "entries.asm", stage / "src/named-string-entries.asm")
    patches = ["compiler-hooks.patch", "initializers.patch"]
    main = stage / "src/main.asm"
    source = main.read_text()
    entries = '!source "src/named-string-entries.asm"\n'
    if readyos:
        patches.extend(("readyos-resume.patch", "readyos-seed-budget.patch",
                        "readyos-initializers-budget.patch"))
        copyfile(named_strings / "readyos-entries.asm", stage / "src/named-string-readyos.asm")
        copyfile(named_strings / "readyos-guard.asm", stage / "src/named-string-guard.asm")
        entries += '!source "src/named-string-readyos.asm"\n'
        high_end = "}\nend_app_high:"
        if source.count(high_end) != 1:
            raise ValueError("Expected one app-high image boundary")
        source = source.replace(high_end, '    !source "src/named-string-guard.asm"\n' + high_end)
        # Move four typed bytes from Parse and two from the compiler keys.
        schema_bytes = 0x32 if args.indexed_readyos_parse_cache else 0x31
        schema_budget = f"    asm_typed_schema_bytes = ${schema_bytes:x}\n"
        if source.count(schema_budget) != 1:
            raise ValueError("Expected one ReadyOS typed schema reservation")
        source = source.replace(schema_budget, f"    asm_typed_schema_bytes = ${schema_bytes + 6:x}\n")
    main.write_text(entries + source)
    for name in patches:
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", named_strings / name],
            cwd=stage, check=True)
    if readyos:
        loader = stage / "src/resumeasmstock.asm"
        source = loader.read_text()
        tail = "    jmp dma\n.done:\n"
        if source.count(tail) != 1:
            raise ValueError("Expected one checked ReadyOS resume transfer tail")
        replacement = (named_strings / "resume-handler.asm.inc").read_text()
        loader.write_text(source.replace(tail, replacement + ".done:\n"))
    packer = stage / "tools/pack_boot.py"
    stock = packer.read_text()
    manifest_check = "    if cursor != manifest:"
    if stock.count(manifest_check) != 1:
        raise ValueError("Expected one bootstrap manifest check")
    cold_stock = (named_strings / "cold-stock.py.inc").read_text()
    stock = stock.replace(manifest_check, cold_stock + manifest_check)
    if readyos:
        seal = "            comparison_file.extend(checked_header(resume_stock, resume_capacity, 0))"
        if stock.count(seal) != 1:
            raise ValueError("Expected one ReadyOS resume companion seal")
        resume_stock = (named_strings / "resume-stock.py.inc").read_text()
        stock = stock.replace(seal, resume_stock + seal)
        shell_pad = '                                wire = wire.ljust(limit, b"\\0") + matcher'
        if stock.count(shell_pad) != 1:
            raise ValueError("Expected one packed shell tail pad")
        handoff = (named_strings / "handoff-stock.py.inc").read_text()
        stock = stock.replace(shell_pad, handoff + shell_pad)
    packer.write_text(stock)


def assemble_named_strings(stage, output, readyos):
    source = stage / "named-string-overlay.asm"
    source.write_text('!source "app.sym"\n* = named_string_worker_ram\n'
                      '!source "named-string-worker.asm"\n')
    binary = stage / "named-string-worker.bin"
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", binary, source.name],
        cwd=stage, check=True)
    copyfile(binary, output / "probe.names")
    if readyos:
        boot = run_path(str(stage / "tools" / "pack_boot.py"))
        layout = boot["read_symbols"](stage / "app.sym")
        payload = binary.read_bytes()
        if "readyos_string_header_stock" in layout:
            salt = layout["named_string_worker_ram"] & 255
            low, rolling = boot["checked_header"](payload, len(payload) + 2, salt)[-2:]
        else:
            low, rolling = boot["rolling_sum"](payload)
        source = stage / "named-string-handoff.asm"
        source.write_text('!source "app.sym"\n'
                          f"named_string_sum_low = {low}\n"
                          f"named_string_sum_rolling = {rolling}\n"
                          + (named_strings / "readyos-handoff.asm").read_text())
        assemble_graph_file(stage, source.name, stage / "named-string-handoff.bin")


def pack_indexed_run_stock(stage, indexed):
    for name in ("indexrun.asm", "catalog.asm", "linked.asm", "indexgate.asm"):
        copyfile(indexed / name, stage / name)
    source = stage / "indexed-worker.asm"
    source.write_text('!source "app.sym"\n* = indexed_run_ram\n!source "indexrun.asm"\n')
    raw = stage / "indexed-worker.raw"
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", raw, source.name],
        cwd=stage, check=True)
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    layout = {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", (stage / "app.sym").read_text())}
    worker = raw.read_bytes()
    target = layout["indexed_run_ram"]
    size = 512
    if args.string_value_run_loan:
        extend_indexed_worker = run_path(str(string_value_stock))["extend_indexed_worker"]
        worker = extend_indexed_worker(stage, output, layout, boot, environ.get("ACME", "acme"), worker)
    wire = pack("<H", target) + boot["pack_block"](worker)
    stock_start = layout.get("indexed_string_stock_start", layout["meta"]-size)
    if boot["check_in_place"](wire, stock_start, target) != worker:
        raise ValueError("Indexed Run stock changes decoded bytes")
    stock = boot["checked_header"](wire, size, 0)
    if args.string_value_run_loan:
        string_stock = (output / "probe.string-value").read_bytes()
        (output / "probe.indexed-string").write_bytes(stock + string_stock)
    return stock, len(worker), len(wire)


def assemble_saved_result_workers(stage, symbols="app.sym", phases=("parse", "emit")):
    tool = [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-I", saved_results]
    workers = []
    for phase in phases:
        source = stage / f"saved-result-{phase}.asm"
        contents = f'!source "{symbols}"\n!source "{phase}-tool.asm"\n'
        if phase == "parse" and args.record_result_abi and not args.standalone:
            contents += '''; The indexed checkout runs after the scanner has expanded.
!source "borrowed-value-tool.asm"
!if parse_saved_borrowed_value_impl <> parse_saved_borrowed_value | * > expand_parse_scanner_end {
    !error "Saved borrowed comparisons cross the retired scanner loan"
}
'''
        source.write_text(contents)
        binary = source.with_suffix(".bin")
        run([*tool, "-o", binary, source.name], cwd=stage, check=True)
        worker = binary.read_bytes()
        if not worker:
            raise ValueError(f"Saved-result {phase} checkout cannot be empty")
        workers.append(worker)
    return workers


def build_standalone_saved_results(stage):
    parse_worker, emit_worker = assemble_saved_result_workers(stage)
    driver = stage / "saved-result-driver.asm"
    driver.write_text(f'''!source "app.sym"
saved_result_parse_bytes = {len(parse_worker)}
saved_result_emit_bytes = {len(emit_worker)}
!source "standalone-swap.asm"
''')
    binary = driver.with_suffix(".bin")
    tool = [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-I", saved_results]
    run([*tool, "-o", binary, driver.name], cwd=stage, check=True)
    print(f"Saved results borrow {len(parse_worker)} Parse and {len(emit_worker)} Emit bytes.")
    return binary.read_bytes()


def append_saved_record_parser(parser, start, layout, record):
    offset = layout["saved_result_record_ram"] - start
    if len(parser) > offset:
        raise ValueError("Saved record fields overlap the indexed Parse dispatch")
    return parser.ljust(offset, b"\0") + record


def pack_standalone_indexed_compiler(stage, indexed):
    source = stage / "indexed-parse.asm"
    tool = [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-I", indexed]
    source.write_text('''!source "app.sym"
* = indexed_parse_ram
jmp select_indexed_pointer_operand
jmp select_indexed_pointer_store
jmp select_indexed_var_argument
jmp peek_indexed_pointer_comparison
!ifdef indexed_pointer_results {
    jmp parse_indexed_pointer
}
!source "indexparse.asm"
!if * > indexed_parse_limit { !error "indexed parser exceeds its two pages" }
''')
    parser_code = stage / "indexed-parse.bin"
    run([*tool, "-o", parser_code, source.name], cwd=stage, check=True)
    if not args.indexed_catalog_mount:
        copyfile(parser_code, output / "probe.index-parse")
        return

    loader_code, layout = build_catalog_loader(stage, indexed)
    start = layout["indexed_parse_ram"]
    parser = parser_code.read_bytes()
    if args.standalone_saved_results:
        record, = assemble_saved_result_workers(stage, phases=("record",))
        parser = append_saved_record_parser(parser, start, layout, record)
    (output / "probe.index-parse").write_bytes(parser)
    loader_offset = layout["catalog_native_link_ram"] - start
    if len(parser) > loader_offset:
        raise ValueError("Indexed Parse tool overlaps Catalog Link")
    compiler_code = parser.ljust(loader_offset, b"\0") + loader_code.read_bytes()
    if args.indexed_emit_mount:
        emitter = stage / "indexed-emit.asm"
        emitter.write_text('''!source "app.sym"
* = indexed_emit_ram
jmp emit_catalog_begin
jmp emit_catalog_body_entry
jmp emit_catalog_export_entry
!source "catalog_emit_entry.asm"
!if * > indexed_emit_limit { !error "indexed emitter exceeds the standalone shim gap" }
''')
        emitter_code = stage / "indexed-emit.bin"
        run([*tool, "-o", emitter_code, emitter.name], cwd=stage, check=True)
        emit_offset = layout["indexed_emit_ram"] - layout["indexed_parse_ram"]
        if len(compiler_code) > emit_offset:
            raise ValueError("Catalog Link loader overlaps indexed Emit")
        compiler_code = compiler_code.ljust(emit_offset, b"\0") + emitter_code.read_bytes()
        print(f"Indexed Emit uses {emitter_code.stat().st_size} decoded bytes.")
    if args.standalone_saved_results:
        if layout["indexed_parse_ram"] + len(compiler_code) != layout["saved_result_swap"]:
            raise ValueError("Indexed Emit moved the saved-result checkout driver")
        compiler_code += build_standalone_saved_results(stage)
    parser_code.write_bytes(compiler_code)


def build_catalog_loader(stage, indexed):
    library = run_path(str(indexed / "catalog_stock.py"))
    with TemporaryDirectory(prefix="rp-pack-catalog-") as work:
        image, entries = library["build_validator"](stage, Path(work))
    layout = {name: int(value, 16) for name, value in re.findall(
        r"\b(\w+)\s*=\s*\$(\w+)", (stage / "app.sym").read_text())}
    for name in ("validate_code_at_overlay", "validate_code_end_overlay"):
        if entries[name] != layout[name]:
            raise ValueError(f"Catalog packet changes the Link entry address for {name}")
    packed_start = library["ORDINAL_PACKED_START" if "ordinal_link_gate" in layout else "PACKED_START"]
    stock = library["make_stock"](image, packed_start=packed_start)
    (output / "probe.catalog").write_bytes(stock)
    loader = stage / "catalog-loader.asm"
    entry = '''* = catalog_native_link_ram
jmp catalog_native_link
jmp catalog_bind_owner
!ifdef string_value_checkout_ram {
jmp read_indexed_run_file
}
!source "catalog_native_link.asm"
!source "catalog_dispatch.asm"
!if * > catalog_native_link_limit { !error "catalog loader exceeds its CPU allocation" }'''
    if layout.get("host_resident_snapshot"):
        entry = '!source "catalog_readyos_mount.asm"'
    loader.write_text(f'''!source "app.sym"
catalog_packet_sum = ${stock[-2]:02x}
catalog_packet_rolling = ${stock[-1]:02x}
{entry}
!if catalog_file_stage <> ${library["CATALOG_STAGE"]:04x} | catalog_link_end <> ${library["CATALOG_END"]:04x} {{ !error "catalog stock length or staging address changed" }}
!if catalog_packed_ram <> ${packed_start:04x} {{ !error "catalog decoder input address changed" }}
''')
    loader_code = stage / "catalog-loader.bin"
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-I", indexed,
         "-o", loader_code, loader.name], cwd=stage, check=True)
    print(f"Catalog Link uses {len(image)} decoded bytes, {len(stock)} disk bytes, "
          f"and a {loader_code.stat().st_size}-byte loader.")
    return loader_code, layout


def build_readyos_catalog_emitter(stage, indexed):
    source = stage / "catalog-emit.asm"
    source.write_text('''!source "app.sym"
emit_catalog_prefix_only = 1
* = indexed_emit_ram
!source "catalog_emit_entry.asm"
!if * > indexed_emit_stage_end { !error "catalog emitter exceeds the output workspace" }
''')
    raw = stage / "catalog-emit.bin"
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-I", indexed,
         "-o", raw, source.name], cwd=stage, check=True)
    print(f"ReadyOS indexed Emit uses {raw.stat().st_size} decoded bytes.")


def build_case_range_worker(stage):
    source = stage / "case-range-worker.asm"
    source.write_text('''!source "app.sym"
* = case_range_worker_ram
!source "src/caseintervals.asm"
!if * > case_range_worker_limit { !error "case worker crosses its Parse loan" }
!if case_range_compare_impl <> compare_case_label | case_range_remember_impl <> remember_case_label | case_range_error_impl <> case_label_error {
    !error "case worker entry points moved"
}
''')
    binary = source.with_suffix(".bin")
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", binary, source.name],
        cwd=stage, check=True)
    return binary.read_bytes()


def build_readyos_indexed_parser(stage, indexed):
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    layout = boot["read_symbols"](stage / "app.sym")
    tool = [environ.get("ACME", "acme"), "--strict-segments", "-I", indexed]
    source = stage / "indexed-parse.asm"
    source.write_text('''!source "app.sym"
* = statement_code_page
!source "indexparse.asm"
!ifdef indexed_pointer_results {
    !if * > provider_ram+$90 { !error "indexed result helpers exceed the provider prefix" }
} else {
    !if * > provider_ram+$80 { !error "indexed arguments exceed the provider prefix" }
}
''')
    raw = stage / "indexed-parse.prg"
    symbols = stage / "indexed-parse.sym"
    run([*tool, "-f", "cbm", "-l", symbols, "-o", raw, source.name], cwd=stage, check=True)
    entries = boot["read_symbols"](symbols)
    routes = {
        "indexed_parse_operand": "select_indexed_pointer_operand",
        "indexed_parse_store": "select_indexed_pointer_store",
        "indexed_parse_var_actual": "select_indexed_var_argument",
        "indexed_parse_compare": "peek_indexed_pointer_comparison",
    }
    if args.indexed_pointer_results:
        routes.update(indexed_parse_result="parse_indexed_pointer",
                      indexed_parse_call_compare="pointer_call_compare_entry")
    for entry, worker in routes.items():
        if layout[entry] != entries[worker]:
            raise ValueError(f"Indexed Parse entry moved: {entry}")
    start, image = layout["statement_code_page"], raw.read_bytes()
    if int.from_bytes(image[:2], "little") != start:
        raise ValueError("Indexed Parse dispatch changed its load address")
    arguments = layout["indexed_parse_argument_ram"]
    pieces = [(start, image[2:2+entries["indexed_parse_dispatch_end"]-start]),
              (arguments, image[2+arguments-start:])]
    pages = layout.get("indexed_parse_pages", 1)
    if args.readyos_case_label_ranges:
        pieces.append((layout["case_range_worker_ram"], build_case_range_worker(stage)))
    if args.readyos_saved_results:
        parse_worker, emit_worker, lvalue_worker, compare_worker, record = assemble_saved_result_workers(
            stage, "record-stock.sym", ("parse", "emit", "lvalue", "compare", "record"))
        pieces[0] = (start, append_saved_record_parser(pieces[0][1], start, layout, record))
        case_address, case_worker = pieces[-1]
        if case_address + len(case_worker) != layout["saved_result_aux_ram"]:
            raise ValueError("Saved pointer lvalues must follow the case worker")
        pieces[-1] = (case_address, case_worker + lvalue_worker)
        compare_address = layout["saved_result_compare_ram"]
        emit_offset = layout["saved_result_emit_ram"] - compare_address
        if len(compare_worker) > emit_offset:
            raise ValueError("Saved pointer comparisons overlap the result Emit worker")
        shell_tail = emit_worker
        if args.record_result_abi:
            parser = (stage / "record-value-result-parse.bin").read_bytes()
            if len(parser) > len(emit_worker):
                raise ValueError("Pascal Record result parser overlaps the live shell Build entry")
            shell_tail = parser[:-layout["record_result_parse_tail_bytes"]]
        shell = compare_worker.ljust(emit_offset, b"\0") + shell_tail
        pieces.extend(((layout["saved_result_parse_ram"], parse_worker),
                       (compare_address, shell)))
        print(f"ReadyOS saved results use {len(parse_worker)} Parse, {len(emit_worker)} Emit "
              f"and {len(lvalue_worker) + len(compare_worker) + len(record)} pointer-operation bytes.")
    app = (stage / "app.raw.prg").read_bytes()
    origin = int.from_bytes(app[:2], "little") - 2
    run_opcode = app[layout["seed_counter_helpers"]-origin]
    if not run_opcode & 0x80 or pieces[1][1][0] & 0x80:
        raise ValueError("Indexed Parse retry can no longer distinguish the mounted provider prefix")
    wire = bytearray()
    for index, (target, code) in enumerate(pieces):
        block = pack("<H", target) + boot["pack_block"](code)
        stage_start = layout["indexed_parse_stage"]
        if target < stage_start + pages * 256 and target + len(code) > stage_start:
            raise ValueError("Indexed Parse stock overlaps the staged page")
        if any(target < other + len(previous) and other < target + len(code)
               for other, previous in pieces[:index]):
            raise ValueError("Indexed Parse workers overlap")
        if boot["unpack_stream_block"](block, 2) != (code, len(block)):
            raise ValueError("Indexed Parse stock changes its decoded bytes")
        wire.extend(block)
    stock = boot["checked_header"](wire, pages * 256, 0)
    (output / "probe.index-parse").write_bytes(stock)
    if args.readyos_provider_prefix_return:
        builder = run_path(str(indexed / "provider_prefix_return.py"))
        extent = 0
        if args.readyos_private_record_values:
            extent = layout["record_value_emit_ram"] + layout["record_value_emit_bytes"] - layout["provider_ram"]
        builder["build_provider_prefix_return"](stage, stock, minimum_extent=extent)
    if args.readyos_decoded_parse:
        builder = run_path(str(indexed / "decoded_parse_stock.py"))
        builder["build_decoded_parse_stock"](stage, output, tool, boot, layout, pieces, stock)
        return
    driver = stage / "indexed-parse-driver.asm"
    driver.write_text(f'''!source "app.sym"
indexed_parse_seed_sum = ${stock[-2]:02x}
indexed_parse_seed_rolling = ${stock[-1]:02x}
!source "readyos_parse_driver.asm"
''')
    binary = stage / "indexed-parse-driver.bin"
    driver_symbols = stage / "indexed-parse-driver.sym"
    run([*tool, "-f", "plain", "-l", driver_symbols, "-o", binary, driver.name], cwd=stage, check=True)
    print(f"ReadyOS indexed Parse uses {len(wire)} packed bytes in {pages} checked page(s) "
          f"and a {binary.stat().st_size}-byte loader.")
    if args.indexed_readyos_parse_cache:
        cache = stage / "indexed-parse-cache-driver.asm"
        cache.write_text('''!source "indexed-parse-driver.sym"
!source "readyos_parse_cache_driver.asm"
''')
        cache_binary = cache.with_suffix(".bin")
        run([*tool, "-f", "plain", "-o", cache_binary, cache.name], cwd=stage, check=True)
        print(f"ReadyOS indexed Parse cache uses {cache_binary.stat().st_size} bytes of retired Link code.")


def pack_owned_checkout(stage, indexed, stock):
    for name in ("run_checkout.asm", "readyos_companion_run.asm"):
        copyfile(indexed / name, stage / name)
    source = stage / "indexed-owned-checkout.asm"
    seal = int.from_bytes(stock[-2:], "little")
    source.write_text(f'''!source "app.sym"
indexed_boot_mount = 0
indexed_owned_checkout = 1
indexed_dynamic_checkout = {int(args.indexed_bankless_mount)}
indexed_stock_seal = ${seal:04x}
* = indexed_gateway_ram
!source "run_checkout.asm"
!source "readyos_companion_run.asm"
!if * > word_copy_ram {{ !error "indexed checkout overlaps the mixed-word Run worker" }}
''')
    raw = stage / "indexed-owned-checkout.bin"
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", raw, source.name],
        cwd=stage, check=True)
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    layout = boot["read_symbols"](stage / "app.sym")
    gateway = raw.read_bytes()
    target = layout["indexed_gateway_ram"]
    wire = pack("<H", target) + boot["pack_block"](gateway)
    if boot["check_in_place"](wire, layout["indexed_gateway_stage"], target) != gateway:
        raise ValueError("Indexed checkout changes decoded bytes")
    if layout.get("ordinal_readyos_modal_scope"):
        from ordinal_public_link_stock import readyos_modal_gateway_padding

        wire = readyos_modal_gateway_padding(stage, layout, wire, environ.get("ACME", "acme"))
        return stock + boot["checked_header"](wire, 256, 0)
    if args.indexed_bankless_build:
        emit_bytes = layout["indexed_gateway_emit_bytes"]
        emit_offset = layout["indexed_gateway_emit_offset"]
        emit_tail = layout["emit_tail_bytes"]
        if len(wire) > emit_offset or emit_offset + emit_bytes != 254:
            raise ValueError(f"Indexed checkout needs {len(wire)} packed bytes before Emit at {emit_offset}")
        app = (stage / "app.raw.prg").read_bytes()
        origin = int.from_bytes(app[:2], "little") - 2
        emit = app[layout["seed_emitter"]-origin:layout["end_emitter"]-origin]
        encoded = boot["pack_block"](emit)
        if "ordinal_emit_suffix_bytes" in layout:
            from ordinal_private_emit_transport import readyos_gateway_padding

            wire = readyos_gateway_padding(stage, layout, wire, environ.get("ACME", "acme"))
        wire = wire.ljust(emit_offset, b"\0") + encoded[-emit_tail-emit_bytes:-emit_tail]
    return stock + boot["checked_header"](wire, 256, 0)


def assemble_readyos_handoff(stage, boot):
    symbols = stage / "record-stock.sym"
    layout = boot["read_symbols"](symbols)
    qualifier_symbols = stage / "native-qualifier-tool.sym"
    decoded = build["assemble_schema_seed"](
        stage, symbols.read_bytes(), "qualifiedimage", output_symbols=qualifier_symbols,
    ).read_bytes()
    candidate_page = boot["read_symbols"](qualifier_symbols)["qualified_candidate_page"]
    candidate_offset = candidate_page - layout["qualified_tool_ram"]
    if args.record_aggregate_stock:
        candidate_offset += 2   # split directory word precedes resident code
    candidate_load = bytes((0xA9, layout["qualified_candidate_reu"] >> 8))
    if candidate_offset < 1 or decoded[candidate_offset - 1:candidate_offset + 1] != candidate_load:
        raise ValueError("Candidate page fixup does not point to the qualifier's immediate load")
    if args.record_aggregate_stock:
        stock = run_path(str(experiment.parent / "aggregate_schema_stock.py"))
        wire = stock["pack_qualifier_wire"](decoded, layout, layout["qualified_stock_stage"],
                                            layout["qualified_tool_ram"])
    else:
        wire = pack("<H", layout["qualified_tool_ram"]) + boot["pack_block"](decoded)
    qualifier = boot["checked_header"](wire, 256 * layout["qualified_stock_pages"], 0)
    type_seal = int.from_bytes(qualifier[-2:], "little")
    copyfile(symbols, stage / "native-qualifier-layout.sym")
    root_offset = layout["lookup_qualified_signature_root"] - layout["record_implicit_ram"]
    root_size = layout["reset_qualified_parse"] - layout["lookup_qualified_signature_root"]
    root_start = layout["seed_record_implicit_tool"] + root_offset
    if root_offset < 0 or not 0 < root_size < 128 or root_start + root_size > layout["end_record_implicit_tool"]:
        raise ValueError("ReadyOS qualifier root helpers cross their compiler stock")
    root_bytes = (stage / "record-stock.bin").read_bytes()[root_start:root_start + root_size]
    (stage / "native-qualifier-roots.bin").write_bytes(root_bytes)
    config = stage / "native-qualifier-seal.asm"
    config.write_text(f"native_type_seal = ${type_seal:04x}\n"
                      f"native_candidate_page = ${candidate_page:04x}\n")
    raw = stage / "native-qualifier.raw"
    assemble_graph_file(stage, "readyos-qualifier.asm", raw)
    payload = raw.read_bytes()
    handoff = boot["checked_header"](payload, len(payload) + 2, 0)
    sign_seal = int.from_bytes(handoff[-2:], "little")
    with config.open("a") as seal:
        seal.write(f"native_sign_seal = ${sign_seal:04x}\n")
    return handoff, qualifier


def configure_public_record_values(stage, readyos, private_record):
    source = stage / "src"
    edit = private_record["edit"]
    main = source / "main.asm"
    main.write_text("public_record_value_abi = 1\nrecord_argument_ordinal = $20\n" + main.read_text())
    with (source / "record-value-entries.asm").open("a") as routes:
        for name in private_record["PUBLIC_PARSE_ROUTES"]:
            routes.write(f"{name} = $6000\n")
    schema = source / "schemaimage.asm"
    edit(schema, "record_signature_annex = 1\n", "record_signature_annex = 1\nrecord_value_leaf_validation = 1\n")
    edit(schema, "signature_layout_roots_hi = signature_layout_roots_lo+16\n",
         "signature_layout_roots_hi = signature_layout_roots_lo+16\n"
         "signature_layout_leaf_counts = signature_layout_roots_hi+signature_layout_max_roots\n")
    cache_work = "record_schema_work" if readyos else "signature_layout_roots_hi+16"
    edit(schema, f"cache_span_work = {cache_work}\n", "cache_span_work = record_schema_zp+4\n")
    # Exact matching runs after preflight and can reuse its saved zero page.
    bind_work = "record_schema_work" if readyos else "signature_layout_leaf_counts"
    edit(schema, "signature_bind_work = cache_span_work_end\n",
         f"signature_bind_work = {bind_work}\nsignature_bind_zp = cache_span_work_end\n")
    if readyos:
        edit(main, "typed_abi_extension_bytes = $b8", "typed_abi_extension_bytes = $be")
        edit(schema, "signature_layout_roots_hi+16 > schema_tool_end",
             "signature_layout_leaf_counts+signature_layout_max_roots > schema_tool_end")
    else:
        # Signed Emit uses the separate canonical publisher. Retain the
        # reserved entry offsets and keep the Link checkout validation-only.
        edit(schema, "    jmp schema_encode_entry\n    jmp schema_append_entry\n", "    !fill 6,0\n")
        edit(schema, '!source "src/encode.asm"\n!source "src/encodeannex.asm"\n!source "src/schemaowner.asm"\n', "")
        edit(schema, "schema_saved_zp = schema_owner_name+record_schema_name_bytes", "schema_saved_zp = record_annex_work_end")
        edit(schema, '!source "src/schemaencodestage.asm"\n', "")
        edit(source / "schematailloan.asm", "schema_encode_entry:\n    ldy #1\n    bne .invoke\nschema_append_entry:\n    ldy #2\n    bne .invoke\n", "")
        edit(source / "schematailloan.asm", ",<encode_schema_payload,<append_schema_payload", ",0,0")
        edit(source / "schematailloan.asm", ",>encode_schema_payload,>append_schema_payload", ",0,0")
    edit(source / "typedabi.asm", '''    cmp #typed_argument_limit
    bcs .done
''', '''    cmp #typed_argument_limit
    bcc .ordinary
    cmp #typed_argument_limit+1
    bne .invalid
    lda magic+2
    cmp #object_record_signature
    bcs .word
.invalid:
    sec
    rts
.ordinary:
''')

    implicit = source / ("recordimplicit.asm" if readyos else "recordimplicitseed.asm")
    edit(implicit, '''    and #15
    cmp #12
''', '''    and #record_argument_kind_mask
    cmp #record_pointer_nibble
''')
    edit(implicit, '''    and #$f0
    cmp #$c0
    bne +
    iny
''', '''    and #record_argument_kind_mask*16
    cmp #record_pointer_nibble*16
    bne +
    iny
''')

    pointer_actual = source / ("recordparameteractual.asm" if readyos else "recordparameters.asm")
    ordinal_test = "$10" if readyos else "8"
    ordinal = "record_argument_ordinal*2" if readyos else "record_argument_ordinal"
    edit(pointer_actual, f"    and #$18\n    cmp #{ordinal_test}\n",
         f"    and #record_argument_ordinal*3\n    cmp #{ordinal}\n")
    if readyos:
        edit(pointer_actual, "    cmp #8\n    lda body_record_low,y\n",
             "    cmp #record_argument_ordinal\n    lda body_record_low,y\n")
    edit(pointer_actual, "    adc #8\n", "    adc #record_argument_ordinal\n")

    # Keep the nominal ordinal above the five physical word-count bits.
    # Wide external calls store the count in their term kind so the
    # existing term archive and Emit cleanup carry it without a new row.
    arity_mask = "" if readyos else "    and #7\n"
    edit(source / "typedparse.asm", f'''{arity_mask}    ldx current_term
    jsr set_term_arity
''', "    jsr set_record_call_arity\n")
    edit(source / "subscripts.asm", "    sta term_attributes,y\n    inc term_count\n",
         "    jsr clear_record_call_term\n    inc term_count\n")
    edit(source / "parser.asm", "    pla\n    sta term_kind,x\n    pla\n    sta current_term\n",
         "    pla\n    jsr save_record_call_kind\n    pla\n    sta current_term\n")
    edit(source / "borrowingemit.asm", '''    jsr saved_result_borrowed_operand
    bne .ordinary
    lda body_index
    cmp m_exports
    bcs .ordinary
    lda expression_stack
    sta argument_stack
    lda term_low,x
    bmi +
    and #7
+
    jsr load_parameter
''', '''    lda body_index
    cmp m_exports
    bcs .ordinary
    lda term_low,x
    cmp #local_result_id
    beq .load
    sec
    sbc #pointer_record_parameter_tag
    cmp #parameter_kind_slots
    bcs .ordinary
.load:
    pha
    lda expression_stack
    sta argument_stack
    pla
    jsr load_parameter
''')
    edit(source / "emitpointer.asm", '''    lda term_kind,x
    cmp #term_string_character
    bne +
    lda #object_string_character
    jmp require_control_version
+
    cmp #term_pointer_read
    bcc .string
    sbc #term_pointer_read
    asl                         ; checked access kinds follow the ABI version order
    adc #object_typed_pointer
    jmp require_control_version
''', '''    lda term_kind,x
    bmi .done                    ; external call with a physical arity
    cmp #term_pointer_read
    bcc .string
    asl
    adc #object_typed_pointer-2*term_pointer_read
    cmp #object_typed_pointer+2*(term_string_character-term_pointer_read)
    bne +
    lda #object_string_character
+   jmp require_control_version
''')


def configure_record_result_abi(stage, edit):
    source = stage / "src"
    main = source / "main.asm"
    main.write_text("public_record_result_abi = 1\ntyped_record_value_result = $0d\n"
                    "record_call_snapshot = $c0\nrecord_assignment_arena = $d0\n"
                    "record_assignment_frame = $e0\n" + main.read_text())
    if not args.standalone:
        # Two schema bytes and one typed Pascal byte reuse checked snapshot padding.
        edit(main, "    asm_typed_schema_bytes = $38\n", "    asm_typed_schema_bytes = $36\n")
        edit(main, "    host_library_token_bytes = $4ed\n", "    host_library_token_bytes = $4ec\n")
        parse_budget = "typed_parse_bytes = $165-pointer_postfix-2*public_pointer_use-2*hosted*public_pointer_use"
        edit(main, parse_budget + "\n", parse_budget + "+hosted\n")
        fit_readyos_result_header(source, edit)
    configure_native_assembly_result_header(source, edit)


def configure_native_assembly_result_header(source, edit):
    main = source / "main.asm"
    feature = "native_assembly_record_results = 1\nnative_pascal_record_results = 1\n"
    result_entry = "declare_record_nominal_result"
    entry_check = ""
    if not args.standalone:
        result_entry = "declare_record_nominal_stock"
        feature += f"{result_entry} = record_parameter_main_ram+$32b\n"
        entry_check = f'    !if * <> {result_entry} {{ !error "nominal result declaration moved" }}\n'
    main.write_text(feature + main.read_text())
    classifier = f'''    cmp #var_record|type_byte
    bne +
    lda #typed_record_value_result
    jmp {result_entry}
    !fill 5,0                   ; keep the pointer declaration entries stable
'''
    if args.standalone:
        result_types = source / "privatepointerresult.asm"
        head = "+"
        old_kind = "+   cmp #var_pointer|type_byte\n"
        canonical = "    jsr declare_record_parameter\n"
        pointer = "    lda #pointer_result_record\n"
    else:
        result_types = source / "pointerresultdeclare.asm"
        head = "check_function_result_kind:"
        old_kind = head + "\n    cmp #var_pointer|type_byte\n"
        canonical = "+   jsr record_parameter_canonical\n"
        pointer = "+   lda #pointer_result_record\n"
    edit(result_types, old_kind, head + "\n" + classifier + "+   cmp #var_pointer|type_byte\n")
    # Argument roots are already recorded. The count now only tells
    # the header comparator whether it needs to compare nominal rows.
    results = source / "recordresults.asm"
    edit(results, canonical, pointer + "declare_record_nominal_result:\n" + entry_check +
         "    pha\n" + canonical.lstrip("+"))
    edit(results, '''    lda header_record_count
    ora #$80
    sta header_record_count
    inc header_typed
    lda #pointer_result_record
    rts
''', '''    inc header_record_count
    inc header_typed
    pla
    rts
    !fill 3,0                     ; keep the following nominal-result entries stable
''')


def fit_readyos_result_header(source, edit):
    main = source / "main.asm"
    # The ABI route changes use padding from the encoder and high snapshot.
    edit(main, "asm_abi_token_bytes = $954+$11*hosted+intern_typed_imports\n",
         "asm_abi_token_bytes = $956+$11*hosted+intern_typed_imports\n")
    edit(main, "asm_encoder_token_bytes = $578\n", "asm_encoder_token_bytes = $577\n")
    edit(main, "host_high_stage = $5735\n", "host_high_stage = $5736\n")
    edit(main, "host_high_token_bytes = $4eb\n", "host_high_token_bytes = $4ea\n")
    # The public compiler stream also borrows eight idle resident tokens.
    # Keep the named-string handoff and raw import matcher at their addresses.
    resident = source / "readyos_resident.asm"
    edit(resident, "host_resident_head_bytes = $d08\n", "host_resident_head_bytes = $d04\n")
    edit(resident, "host_resident_tail_bytes = $cfa\n", "host_resident_tail_bytes = $cf6\n")
    # Named strings already replace this inferred-constant path with a jump.
    # Its trailing padding is unnecessary in the relinked high snapshot.
    edit(source / "booleanconstants.asm", "    !fill 7,0\n", "")
    # Make room before the live sparse-initializer entry in the shared compiler tool.
    declaration = source / "publicarraycompile.asm"
    edit(declaration, '''    and #signature_type_mask
    cmp #type_word
    lda #$50
    bcc +
''', '''    lsr                          ; array byte/word kinds have different low bits
    lda #$50
    bcs +
''')
    calls = source / "publicarraycallers.asm"
    edit(calls, "    sta .expected\n", "    sta .expected+1\n")
    edit(calls, "+   cmp .expected\n", "+\n.expected:\n    cmp #0\n")
    edit(calls, ".expected: !byte 0\n", "")
    edit(calls, '''    cmp #$50
    beq .byte
    cpx #$60
    bne .bad
    lda #type_word
    bne .key
.byte:
    lda #type_byte
.key:
''', '''    ldy #type_byte
    cmp #$50
    beq .key
    cpx #$60
    bne .bad
    iny
.key:
    tya
''')
    store = '''parse_public_array_store_term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr prepare_public_array
    ldx #public_array_index
    jmp array_store_resolved

'''
    edit(calls, store, "")
    edit(calls, '''array_store_named_term:
    lda qualified_statement
    bne parse_public_array_store_jump
    jmp array_store_term
parse_public_array_store_jump:
    jmp parse_public_array_store_term

''', store + '''array_store_named_term:
    lda qualified_statement
    bne parse_public_array_store_term
    jmp array_store_term

''')


def configure_snapshot_binding(source, edit):
    main = source / "main.asm"
    snapshot_index = 22 if args.indexed_native_binding else 20
    main.write_text(f"provider_snapshot_index = {snapshot_index}\n" + main.read_text())
    provider = source / "providers.asm"
    names = source / "providernames.asm"
    edit(provider, "    bcs .failed\n    lda provider_bit,x\n", '''    bcs .failed
    cpx #provider_snapshot_index
    bne +
    ldx #18                       ; SnapRec uses the owner's Array.WriteXB gate
+   lda provider_bit,x
''')
    if args.indexed_native_binding:
        namespace = provider.read_text().split("; aux points to a 17-byte typed import.", 1)[0]
        edit(provider, namespace[namespace.index("!zone provider_namespace"):], '''!zone provider_namespace
provider_namespace:
    ldx #4*8
.next:
    ldy #0
.match:
    lda (aux),y
    cmp provider_names,x
    bne .advance
    inx
    iny
    cpy #8
    bne .match
    txa
    lsr
    lsr
    lsr
    tax
    dex
    clc
    rts
.advance:
    txa
    and #$f8
    sec
    sbc #8
    tax
    bpl .next
    sec
    rts

''')
        edit(provider, '''    +provider_function_offset .indexw
!if *-provider_name_offsets <> 22''', '''    +provider_function_offset .indexw
    +provider_function_offset .snaprec
!if *-provider_name_offsets <> provider_snapshot_index+1''')
        edit(provider, '.indexw: !text "indexw",0\n',
             '.indexw: !text "indexw",0\n.snaprec: !text "snaprec",0\n')
        for name in ("readb", "readw", "writeb", "writew", "readxb", "readxw"):
            edit(provider, f'.{name}: !text "{name}"' + ',0' * (8 - len(name)) + '\n',
                 f'.{name}: !text "{name}",0\n')
        edit(provider, "; Array's implicit call-key writer also indexes these padded names.\nprovider_array_functions:\n", "")
        reference = source / "refparse.asm"
        edit(reference, '''reference_parameter_term:
    lda current_term
    pha
    jsr reserve_term
    lda #term_parameter
    ldx #0
    jmp save_term

array_literal:
    lda current_term
    pha
    jsr reserve_term
    ldx #0
    lda #term_literal
    jmp save_term
''', '''reference_parameter_term:
    lda #term_parameter
    bne save_array_operand
array_literal:
    lda #term_literal
!zone save_array_operand
save_array_operand:
    sta .kind+1
    lda current_term
    pha
    jsr reserve_term
.kind:
    lda #0
    ldx #0
    jmp save_term
''')
        edit(reference, "    ldx array_reference_id\n    txa\n    and #$7f\n",
             "    lda array_reference_id\n    and #$7f\n")
        edit(reference, '''make_array_key:
    ldx #0
-   lda provider_names+32,x
    sta import_name,x
    lda provider_array_functions-12*8,y
    sta ident,x
    iny
    inx
''', '''make_array_key:
    tya
    lsr
    lsr
    lsr
    tax
    ldy provider_name_offsets,x
    ldx #0
-   lda provider_names+32,x
    sta import_name,x
    lda provider_functions,y
    beq +
    iny
+   sta ident,x
    inx
''')
        edit(reference, "    beq .open\n    pla\n    jmp .signature\n",
             "    bne .restore\n")
        edit(reference, "    +punctuation ')'\n    pla\n.signature:\n",
             "    +punctuation ')'\n.restore:\n    pla\n")
        edit(reference, "    jsr reserve_array_key\n    tax\n    tya\n    pha\n    txa\n    pha\n",
             "    jsr reserve_array_key\n    pha\n    tya\n    pha\n")
        edit(reference, "    pla\n    sta value\n    pla\n    sta value+1\n    jsr seal_reserved_call\n",
             "    pla\n    sta value+1\n    pla\n    sta value\n    jsr seal_reserved_call\n")
        edit(names, "provider_group_start: !byte 0,2,4,10,12,22\n",
             "provider_group_start: !byte 0,2,4,10,12,provider_snapshot_index+1\n")
        if not args.standalone:
            # Rebalance the Array, banked compiler, typed assembler and key
            # packets inside the existing ReadyOS snapshot spans.
            mid_tokens, banked_tokens, typed_tokens = (
                ("$6a7", "$67c", "$336") if args.record_result_abi else ("$6a8", "$67e", "$335")
            )
            edit(main, "    host_mid_token_bytes = $6a0\n", f"    host_mid_token_bytes = {mid_tokens}\n")
            edit(main, "    host_banked_token_bytes = $680-public_array_callers\n",
                 f"    host_banked_token_bytes = {banked_tokens}-public_array_callers\n")
            edit(main, "asm_typed_token_bytes = $339\n", f"asm_typed_token_bytes = {typed_tokens}\n")
            # Relinking the scanner's provider call requires one more token byte.
            edit(main, "scanner_token_bytes = $361-9*public_pointer_var_calls\n",
                 "scanner_token_bytes = $362-9*public_pointer_var_calls\n")
    else:
        edit(provider, '!if *-provider_functions <> 20*8',
             '    !text "snaprec",0\n!if *-provider_functions <> (provider_snapshot_index+1)*8')
        edit(names, "provider_group_count: !byte 2,2,6,2,8\n",
             "provider_group_count: !byte 2,2,6,2,provider_snapshot_index+1-12\n")
    edit(names, "provider_heap_bit:\n", "    !byte 16+type_byte          ; SnapRec\nprovider_heap_bit:\n")


def configure_assembly_value_forwarding(stage, edit):
    source = stage / "src"
    main = source / "main.asm"
    packet = "asm_value_packet_ram = $8b00\n"
    if args.record_result_abi:
        destination = ("record_init_helpers_ram" if args.standalone
                       else "boolean_tool_ram+boolean_tool_size")
        packet = ("asm_value_packet_ram = parse_helpers_ram\n"
                  f"asm_result_destination_ram = {destination}\n"
                  "asm_value_packet_end = asm_owned_ram+$100\n"
                  "asm_result_call_direct = asm_value_packet_ram\n"
                  "asm_result_emit_call = asm_result_call_direct+3\n"
                  "asm_result_emit_prepared = asm_result_call_direct+6\n"
                  "asm_call_result_roots = asm_result_call_direct+9\n"
                  "asm_result_return = asm_value_packet_ram+$11d\n"
                  "asm_result_raw_return = asm_result_return+3\n")
    else:
        packet += "asm_value_packet_end = asm_owned_ram\n"
    main.write_text("asm_value_worker_ram = $9000\nabi_value_record = $b0\n" + packet +
                    "asm_stored_field_dereference = $8b60\n"
                    "asm_stored_field_address = asm_stored_field_dereference+3\n"
                    "asm_stored_field_load = asm_stored_field_dereference+6\n"
                    "asm_stored_field_mode = asm_stored_field_dereference+9\n"
                    "asm_value_storage_ram = $8c00\n"
                    "asm_value_row_kind = asm_value_storage_ram+$2ff\n"
                    "asm_stored_pointer_declaration = asm_value_storage_ram+3\n"
                    "asm_stored_pointer_destination = asm_value_storage_ram+6\n"
                    "asm_stored_pointer_match = asm_value_storage_ram+9\n"
                    "asm_stored_pointer_reference = asm_value_storage_ram+12\n"
                    "asm_stored_pointer_classify = asm_value_storage_ram+15\n"
                    "asm_value_frame_end = asm_value_worker_ram\n"
                    "asm_value_call_argument = asm_value_worker_ram+3\n"
                    "asm_value_prepare = asm_value_worker_ram+6\n" + main.read_text())
    configure_snapshot_binding(source, edit)
    pointer = source / "asmpointer.asm"
    edit(pointer, '''    lda #<abi_scalar_types
    ldy #>abi_scalar_types
    ldx #4                       ; byte, char, word, integer
    jsr abi_match_name
    bcs .bad
    cpx #2
    lda #signature_pointer
    bcc +
    ora #signature_pointer_word
+   ldx emit_local_count
''', '''    jsr asm_stored_pointer_declaration
    ldx emit_local_count
''')
    edit(pointer, "    jsr abi_owned_pointer_type\n    sta .kind\n",
         "    jsr asm_stored_pointer_destination\n    sta .kind\n")
    edit(pointer, "    cmp .kind\n    bne .bad\n",
         "    ldy .kind\n    jsr asm_stored_pointer_match\n    bne .bad\n")
    # The common indexed address reader can select a whole row for both
    # nominal pointer assignment and a snapshot from array storage.
    record = source / "asmrecord.asm"
    edit(record, "    lda array_span_hi,x\n    asl\n    asl\n", '''    lda array_span_hi,x
    ora #abi_nominal_record
    sta asm_value_row_kind
    asl
    asl
''')
    edit(record, "    jsr asm_address_field\n    sta .field_kind\n", '''    jsr asm_address_field
    sta .field_kind
    lda #0
    sta asm_value_row_kind
''')
    owned = source / "asmowned.asm"
    edit(owned, '''    jsr abi_find_local
    bcc abi_bad_owned
    jsr abi_find_owned_name
abi_address_shape:
''', '''    jmp asm_stored_field_address
    !fill 5,$d0                  ; padding keeps the checked entry addresses and packed size
abi_address_shape:
''')
    edit(owned, '''abi_capture_owned:
    lda abi_reference_slot
''', '''abi_capture_owned:
    jmp asm_stored_field_load
abi_capture_owned_selected:
''')
    access = source / "asmrefaccess.asm"
    edit(access, "    ora .scalar_mode\n", "    jsr asm_stored_field_mode\n")
    edit(access, ".scalar_mode: !byte 0\n", "abi_access_scalar_mode:\n.scalar_mode: !byte 0\n")
    call = source / "asmtypedcall.asm"
    edit(call, ".load:\n    jmp abi_find_unit_reference\n",
         ".load:\n    jmp asm_stored_pointer_reference\n")
    edit(call, "    tax\n    tya\n    bne .one\n.nil:\n",
         "    tax\n    tya\n    jmp asm_stored_pointer_classify\n.nil:\n")
    edit(call, '''    jsr abi_reference_wire_kind
    sta abi_call_reference
    jsr abi_read_reference
    jsr abi_match_reference
    bne .bad
    jsr abi_push_reference
    jmp .next
''', '''    jsr asm_value_call_argument
    jmp .next
''')
    edit(call, '''    and #15
    cmp #typed_argument_limit
    beq .record
    cmp #0
    rts
.record:
''', '''    and #15
    cmp #typed_argument_limit+1
    beq .value
    cmp #typed_argument_limit
    beq .pointer
    cmp #0
    rts
.value:
    lda #abi_value_record
    bne .record
.pointer:
    lda #abi_nominal_record
.record:
    sta .kind+1
''')
    edit(call, "    ora #abi_nominal_record\n    rts\n", ".kind:\n    ora #0\n    rts\n")
    frame = source / "asmtypedframe.asm"
    edit(frame, '''    inx
    cmp #typed_argument_byte_array
    bcc .shift
    cmp #typed_argument_var_word
    bcs .shift
    inx
.shift:
''', '''    jsr asm_value_frame_end
''')
    edit(frame, "    lda abi_typed_kinds,x\n    cmp #typed_argument_byte_pointer\n", '''    lda abi_typed_kinds,x
    cmp #abi_value_record
    bcc +
    cmp #abi_nominal_record
    bcc abi_bad_typed_argument
+   cmp #typed_argument_byte_pointer
''')
    abi = source / "asmabi.asm"
    if args.record_result_abi:
        scalar = source / "asmscalarcall.asm"
        edit(scalar, "    jmp abi_call_typed_direct\n", "    jmp asm_result_call_direct\n")
        edit(call, "    jmp abi_emit_call\n", "    jmp asm_result_emit_call\n")
        edit(source / "asmtypedprepared.asm", "    jmp abi_emit_call\n", "    jmp asm_result_emit_prepared\n")
        for part in ("lo", "hi"):
            lane = "<" if part == "lo" else ">"
            edit(abi, f"{lane}abi_store_local,{lane}abi_return,", f"{lane}abi_store_local,{lane}asm_result_return,")
        edit(abi, "    lda abi_tracking\n    ora emit_local_count\n    beq .raw\n",
             "    jsr asm_result_raw_return\n    ora abi_tracking\n    beq .raw\n")
        # abi_known_depth returns the zero flag from loading abi_depth.
        edit(abi, "    jsr abi_known_depth\n    cmp #0\n    bne abi_stack_error\n",
             "    jsr abi_known_depth\n    bne abi_stack_error\n")
        edit(abi, ".return:\n    lda emit_local_count\n", ".return:\n    jsr asm_result_raw_return\n")
        for name in ("asm-record-call.asm", "asm-record-result.asm", "asm-record-raw-return.asm",
                     "asm-result-destination.asm"):
            copyfile(experiment / name, stage / name)
    edit(source / "asmtypedprepared.asm", '''    lda abi_prepared_kinds,x
    jsr abi_match_reference
    bne abi_bad_prepared_call
    inx
''', '''    lda abi_prepared_kinds,x
    jsr asm_value_storage_ram
    bne abi_bad_prepared_call
    inx
''')
    edit(abi, "<abi_call,<abi_prepare_word,<abi_prepare_byte", "<abi_call,<asm_value_prepare,<abi_prepare_byte")
    edit(abi, ">abi_call,>abi_prepare_word,>abi_prepare_byte", ">abi_call,>asm_value_prepare,>abi_prepare_byte")
    edit(abi, '''    lda emit_local_count
    beq .done
    lda #$20                     ; JSR stack guard / BCS +1 / RTS
''', '''abi_value_guard_route = *
    lda emit_local_count
    beq .done
    lda #$20                     ; JSR stack guard / BCS +1 / RTS
''')
    snapshot = source / "framearenarun.asm"
    if args.record_result_abi:
        edit(snapshot, '''    ldx wide_array_mode
    cpx #array_record_copy
    beq .arena
    cpx #array_record_copy+1
    bne .fail
.arena:
    txa
    and #1
    tax
''', '''    lda wide_array_mode
    eor #array_record_copy         ; private pages become 0 or 1
    cmp #2
    bcc .arena
    eor #(array_record_copy xor array_string_reference_copy)
    cmp #array_reference           ; only captured shapes may resolve here
    bcc .fail
.arena:
    tax
''')
        edit(snapshot, '''    lda .frame
    cmp run_stack
    bcc .depth
    bne .invalid
.depth:
''', '''    lda run_stack
    cmp .frame
    bcc .invalid
''')
    edit(snapshot, "    tay\n    ldx #0\n    lda aux\n.width:\n",
         "    tay\n    tax\n    lda aux\n.width:\n")
    edit(snapshot, '''.valid_width:
    txa
    clc
    adc aux+1
    sta wide_array_bound
''', '''.valid_width:
    stx wide_array_bound
''')
    edit(snapshot, '''.resolve:
    ldy #0
    sty string_pair_bound_marker
''', '''.resolve:
    ldy #0
    cpx #2
    bcc +
    iny                          ; a captured source carries the invoking owner
+   sty string_pair_bound_marker
''')
    for name in ("asm-record-values.asm", "asm-storage-values.asm", "asm-stored-pointers.asm", "asm-stored-fields.asm",
                 "asm-value-stock-loader.asm", "asm-value-stock.asm"):
        copyfile(experiment / name, stage / name)


def assemble_value_stock(stage, boot):
    raw = stage / "asm-value-stock.raw"
    assemble_graph_file(stage, "asm-value-stock.asm", raw)
    payload = raw.read_bytes()
    if not args.string_signature_preview:
        return boot["checked_header"](payload, len(payload) + 2, 0), b""

    layout = private_record["read_symbols"](stage / "app.sym")
    worker, installer = (stage / name for name in ("asm-bounded-stock.asm", "asm-bounded-install.asm"))
    worker.write_text('!source "layout.sym"\n!source "native-asm-bounded.asm"\n')
    assemble_graph_file(stage, worker.name, worker.with_suffix(".bin"))
    code = worker.with_suffix(".bin").read_bytes()
    if ("asm_banked_constant_lookup" in layout
            and layout["asm_bounded_worker_ram"] + len(code) > layout["asm_constant_lookup_ram"]):
        raise ValueError("Assembly bounded worker overlaps constant lookup")
    if "stock_cache_enabled" in layout:
        tail_bytes = layout["asm_bounded_stock_end"] - layout["asm_bounded_worker_ram"]
        tail = boot["checked_header"](code, tail_bytes, 0)
    else:
        wire = pack("<H", layout["asm_bounded_worker_ram"]) + boot["pack_block"](code)
        if boot["check_in_place"](wire, layout["asm_bounded_stock_stage"],
                                  layout["asm_bounded_worker_ram"]) != code:
            raise ValueError("Assembly bounded worker changes during packing")
        tail_bytes = layout["asm_bounded_stock_end"] - layout["asm_bounded_stock_stage"]
        tail = boot["checked_header"](wire, tail_bytes, 0)
    installer.write_text('!source "layout.sym"\n'
                         f'asm_bounded_stock_seal = ${int.from_bytes(tail[-2:], "little"):04x}\n'
                         '!source "asm-bounded-stock-unpack.asm"\n')
    assemble_graph_file(stage, installer.name, installer.with_suffix(".bin"))
    page = installer.with_suffix(".bin").read_bytes()
    extent = layout["asm_value_packet_end"] - layout["asm_value_packet_ram"]
    if extent - len(payload) != 258 or len(page) > 254:
        raise ValueError("Assembly bounded installer exceeds its checked staging page")
    return boot["checked_header"](payload + bytes(2) + page, extent, 0), tail


def assemble_with_graph_stock(stage, readyos):
    if args.fixed_array_values:
        main = stage / "src" / "main.asm"
        features = ("native_fixed_array_signatures", "native_fixed_array_link",
                    "native_fixed_array_compiler", "native_fixed_array_admission")
        main.write_text("".join(f"{name} = 1\n" for name in features) + main.read_text())
    graph = (experiment / "asmgraphstock.asm").read_text()
    if args.record_aggregate_stock and not readyos:
        graph = graph.replace("asm_graph_cache_reu = $4100", "asm_graph_cache_reu = $4200", 1)
    (stage / "src" / "asmgraphstock.asm").write_text(graph)
    if args.readyos_macro_stock:
        macro_recovery = run_path(str(experiment / "readyos_macro_stock.py"))
        macro_recovery["configure"](stage)
        macro_recovery["configure_loader"](stage)
    for name in ("discover-signed-gates.asm", "graph-stock.asm"):
        copyfile(experiment / name, stage / name)
    if macro_spill:
        macro_spill["configure"](stage)
        if args.readyos_stock_cache:
            configure_readyos_encoder_loan(stage)
    if args.readyos_stock_cache or args.standalone_stock_cache:
        configure_cached_macro_libraries(stage / "src")
        configure_assembly_opcode_lookup(stage / "src")
        configure_assembly_source_reader(stage / "src")
        configure_assembly_line_scan(stage / "src")
    if args.readyos_stock_cache or args.standalone_stock_cache:
        configure_plain_assembly(stage, readyos)
    if args.readyos_private_ordinals:
        from ordinal_private_emit_transport import configure_readyos_suffix

        configure_readyos_suffix(stage)
    if args.readyos_stock_cache:
        configure_readyos_decoded_phases(stage)
    seal = stage / "src" / "asmgraphseal.asm"
    features = "asm_graph_warm_cache = 1\n" if args.graph_cache else ""
    if args.graph_qualify:
        main = stage / "src" / "main.asm"
        gate_feature = "asm_graph_qualify_readyos" if readyos else "asm_graph_qualify"
        readyos_features = "asm_split_recovery = 1\nasm_type_heap_cache = 1\n" if readyos else ""
        main.write_text(f"{gate_feature} = 1\nasm_signed_aliases = 1\n{readyos_features}" + main.read_text())
        for name in ("qualify-graph.asm", "signed-lookup-worker.asm", "asm-signed-dispatch.asm",
                     "borrowed-field-worker.asm", "asm-borrowed-dispatch.asm"):
            copyfile(experiment / name, stage / name)
        for name in ("select-graph-import.asm", "borrowed-projection-template.asm"):
            copyfile(experiment / name, stage / "src" / name)
        if readyos:
            for name in ("readyos-qualifier.asm", "readyos-qualifier-bootstrap.asm", "schema-stock-start.asm"):
                copyfile(experiment / name, stage / name)
        else:
            copyfile(experiment / "qualify-publisher-refresh.asm", stage / "src" / "qualify-publisher-refresh.asm")
    if args.graph_cache:
        with (stage / "src" / "main.asm").open("a") as main:
            main.write("\n+check_asm_graph_cache\n")
    value_packet = None
    if args.assembly_record_value_forwarding:
        seal.write_text(features + "asm_graph_seal = 0\nasm_value_stock_seal = 0\n")
        assemble(stage, readyos)
        boot = run_path(str(stage / "tools" / "pack_boot.py"))
        value_packet, value_tail = assemble_value_stock(stage, boot)
        value_seal = int.from_bytes(value_packet[-2:], "little")
        features += f"asm_value_stock_seal = ${value_seal:04x}\n"
    seal.write_text(features + "asm_graph_seal = 0\n")
    assemble(stage, readyos)
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    if macro_spill:
        macro_spill["stage_worker"](stage, boot["read_symbols"](stage / "app.sym"), 0)
    if args.graph_qualify and readyos:
        handoff, qualifier = assemble_readyos_handoff(stage, boot)
    raw = stage / "graph-stock.raw"
    assemble_graph_file(stage, "graph-stock.asm", raw)
    payload = raw.read_bytes()
    packet = boot["checked_header"](payload, len(payload) + 2, 0)
    checksum = int.from_bytes(packet[-2:], "little")
    seal.write_text(features + f"asm_graph_seal = ${checksum:04x}\n")
    assemble(stage, readyos)
    if args.graph_qualify and readyos:
        if assemble_readyos_handoff(stage, boot) != (handoff, qualifier):
            raise ValueError("Installing the graph seal changed the ReadyOS qualifier stock")
        (output / "native-qualifier.bin").write_bytes(handoff)
        copyfile(stage / "record-stock.sym", output / "record-stock.sym")
    assemble_graph_file(stage, "graph-stock.asm", raw)
    if raw.read_bytes() != payload:
        raise ValueError("Installing the graph seal changed its referenced addresses")
    (output / "graph-stock.bin").write_bytes(packet)
    if value_packet is not None:
        if assemble_value_stock(stage, boot) != (value_packet, value_tail):
            raise ValueError("Installing the graph and value seals changed the value stock")
        (output / "asm-value-stock.bin").write_bytes(value_packet + value_tail)


def write_stock_cache_layout(stage, profile, *, public_ordinals=False, named_ordinals=False,
                             ordinal_gateway=False, ordinal_syntax=False, record_selectors=False):
    from stock_cache import write_layout

    source = stage / "src"
    write_layout(profile, source / "stock-cache-layout.asm", ordinal_archives=public_ordinals,
                 named_ordinals=named_ordinals, ordinal_gateway=ordinal_gateway,
                 ordinal_syntax=ordinal_syntax, record_selectors=record_selectors)
    main = source / "main.asm"
    main.write_text('!source "src/stock-cache-layout.asm"\n' + main.read_text())
    return source


def configure_cached_macro_libraries(source):
    loader = source / "asmmacrolibrary.asm"
    body = loader.read_text()
    start = body.index("macro_library_read_page:\n")
    end = body.index("!zone macro_library_open\n", start)
    body = body[:start] + "macro_library_read_page:\n    +read_cached_macro_page\n\n" + body[end:]
    start = body.index(".open:\n", body.index("!zone macro_library_open\n"))
    loader.write_text('!source "src/macrolibcache.asm"\n' + body[:start]
                      + ".open:\n    +open_cached_macro\n")


def configure_assembly_opcode_lookup(source):
    encoder = source / "asmencode.asm"
    body = encoder.read_text()
    scan = """    lda #<asm_modes
    sta .row+1
    lda #>asm_modes
    sta .row+2
.loop:
    ldy #0
    jsr .row
    beq .syntax
    tax
    ldy #3
.compare:
    jsr .row
    cmp asm_name-1,y
    bne .advance
    dey
    bne .compare
    ldy #0
    sty asm_opcode_bias+1
"""
    indexed_scan = """    ; The encoder does not keep a live pointer in aux while scanning rows.
    jsr asm_opcode_group
    sta aux+1
    bne .loop
.advance:
    txa
    asl
    bcc .counted
    lda #0                      ; compact row is four bytes, including carry
.counted:
    adc #3
    adc aux
    sta aux
    bcc .loop
    inc aux+1
.loop:
    ldy #0
    lda (aux),y
    beq .syntax
    tax
    ldy #2
.compare:
    lda (aux),y
    cmp asm_name,y
    bne .advance
    dey
    bne .compare
    sty asm_opcode_bias+1
    lda aux
    sta .row+1
    lda aux+1
    sta .row+2
"""
    advance = """.advance:
    txa
    bmi .family
    asl
    clc
    adc #4
    bcc .next_row
.family:
    lda #5
    clc
.next_row:
    adc .row+1
    sta .row+1
    bcc +
    inc .row+2
+   jmp .loop
"""
    lookup = ".lookup:\n    jsr asm_before_code\n"
    assert body.count(lookup + scan) == body.count(advance) == 1
    begin = body.index(".label:\n", body.index("!zone asm_statement\n"))
    end = body.index(advance, begin)
    label = body[begin:end]
    body = body[:begin] + body[end:]
    body = body.replace(lookup + scan, label + lookup + indexed_scan)
    body = body.replace("    bne +\n    jmp .label\n+   cpx #3\n",
                        "    beq .label\n    cpx #3\n")
    body = body.replace("    ldy #4\n    jsr .row\n    cpx #$80\n",
                        "    ldy #3\n    lda (aux),y\n    cpx #$80\n")
    encoder.write_text(body.replace(advance, ""))
    configure_opcode_directory(source / "asmopcodes.asm")
    main = source / "main.asm"
    layout = main.read_text()
    if "asm_opcode_token_bytes = $2a7\n" in layout:
        layout = layout.replace("asm_opcode_token_bytes = $2a7\n",
                                "asm_opcode_token_bytes = $2ad\n")
    else:
        assert layout.count("asm_opcode_token_bytes = $28a+hosted\n") == 1
        layout = layout.replace("asm_opcode_token_bytes = $28a+hosted\n",
                                "asm_opcode_token_bytes = $292+hosted\n")
    main.write_text(layout)


def configure_opcode_directory(opcodes):
    body = opcodes.read_text()
    source = body.index("asm_modes:\n") + len("asm_modes:\n")
    end = body.index("    !byte 0\n", source) + len("    !byte 0\n")
    rows = {}
    for line in body[source:end].splitlines()[:-1]:
        match = re.fullmatch(r'    !byte (.+?) : !text "([a-z]{3})" : !byte (.+)', line)
        if match is None:
            raise ValueError(f"Unexpected opcode table row: {line}")
        count, name, operands = match.groups()
        rows.setdefault(name[0], []).append((count, name[1:], operands))

    table = ["asm_empty_group: !byte 0"]
    starts = []
    offset = 1
    empty_label, empty_offset = "asm_empty_group", 0
    second_page = ord('z') + 1
    # asm_read_name admits ASCII a-z and underscore as first characters.
    # Every missing initial uses the nearest preceding group's terminator.
    for code in range(ord('_'), ord('z') + 1):
        letter = chr(code)
        if letter in rows:
            label = f"asm_group_{letter}"
            start_offset = offset
            table.append(label + ":")
            for count, suffix, operands in rows[letter]:
                table.append(f'    !byte {count} : !text "{suffix}" : !byte {operands}')
                offset += 4 if count.startswith("$80|") else 3 + 2 * int(count)
            empty_label, empty_offset = label + "_end", offset
            table.append(empty_label + ": !byte 0")
            offset += 1
        else:
            label, start_offset = empty_label, empty_offset
        if start_offset >= 256:
            second_page = min(second_page, code)
        starts.append(label)
    if offset > 512:
        raise ValueError("Opcode groups exceed two pages")
    table.append("asm_group_offsets:")
    table.append("    !byte " + ",".join("<" + name for name in starts))
    table.append(f"asm_group_second_page = {second_page}")
    table.append('!if <asm_modes <> 0 { !error "Opcode groups need a page-aligned start" }')

    body = body[:source] + "\n".join(table) + "\n" + body[end:]
    body = body.replace("start at index four", "start at index three")
    body = body.replace("asm_family_modes-3", "asm_family_modes-2")
    body = body.replace("asm_family_store-3", "asm_family_store-2")
    body = body.replace("    ldy #3\n    jsr asm_mode_row", "    ldy #2\n    jsr asm_mode_row")
    body = body.replace("    ldy #4\n.mode:", "    ldy #3\n.mode:")
    opcodes.write_text(body + """
; Select a known first-letter group and return its page. Missing letters
; resolve to a group terminator and follow the normal syntax diagnostic.
asm_opcode_group:
    ldx asm_name
    lda asm_group_offsets-'_',x
    sta aux
    lda #>asm_modes
    cpx #asm_group_second_page
    adc #0
    rts
""")


def configure_assembly_source_reader(source):
    encoder = source / "asmencode.asm"
    body = encoder.read_text()
    end_check = """asm_read:
    ldy asm_cursor
    cpy asm_end
    lda asm_cursor+1
    sbc asm_end+1
    bcs .end
    lda asm_cursor+1
    cmp asm_page
"""
    assert body.count(end_check) == 1
    body = body.replace(end_check, """asm_read:
    ldy asm_cursor
    lda asm_cursor+1
    cmp asm_end+1
    bcc .check_page
    bne .end
    cpy asm_end
    bcs .end
.check_page:
    cmp asm_page
""")
    space = "asm_space:\n    jsr asm_read\n"
    assert body.count(space) == 1
    body = body.replace(space, space + "asm_space_at_byte:\n")
    opening = "asm_body:\n    jsr asm_space\n"
    endings = (".newline:\n    jsr asm_step\n    bne asm_body\n.done:\n",
               ".newline:\n    jsr asm_step\n    jmp asm_body\n.done:\n")
    closing, = (ending for ending in endings if ending in body)
    assert body.count(opening) == body.count(closing) == 1
    body = body.replace(opening, opening + ".line:\n")
    body = body.replace(closing, """.newline:
    jsr asm_step
    jsr asm_space_at_byte
    bne .line
.done:
""")
    statement = "    jsr asm_read_name\n    ldx asm_name_length\n"
    assert body.count(statement) >= 1
    body = body.replace(statement, statement.replace("asm_read_name", "asm_read_name_at_byte"), 1)
    encoder.write_text(body)

    names = source / "asmsymbols.asm"
    body = names.read_text()
    entry = "asm_read_name:\n    ldx #0\n    jsr asm_read\n"
    assert body.count(entry) == 1
    names.write_text(body.replace(entry, """asm_read_name:
    jsr asm_read
asm_read_name_at_byte:
    ldx #0
"""))


def configure_assembly_line_scan(source):
    graph = source / "asmreach.asm"
    body = graph.read_text()
    position = ".position:\n    ldx #1\n"
    assert body.count(position) == 1
    graph.write_text(body.replace(position, """.position:
    ldx macro_body
    lda body_types,x
    beq +
    jsr macro_graph_skip_mnemonic
    bcc .line
+   ldx #1
"""))

    macro = source / "asmmacro.asm"
    body = macro.read_text()
    start = body.index("macro_skip_line:\n")
    tail = "\n.done:\n    rts\n"
    end = body.index(tail, start) + len(tail)
    body = body[:start] + "macro_skip_line:\n    jmp macro_skip_mapped_line\n" + body[end:]
    original = ".copy:\n    jsr macro_read\n    beq .line_done\n"
    assert body.count(original) == 1
    macro.write_text(body.replace(original, original.replace("macro_read", "macro_copy_run")))
    # The mapped physical page changes only at a normal source checkout.
    control = source / "asmmacrocontrol.asm"
    body = control.read_text()
    page_route = "    sta .read+2\n.read:\nmacro_source_operand_page"
    assert body.count(page_route) == 1
    body = body.replace(page_route, "    sta macro_skip_page+2\n"
                        "    sta macro_graph_peek+2\n"
                        "    sta macro_graph_separator+2\n" + page_route)
    control.write_text(body + """
!zone macro_skip_mapped_line
macro_skip_mapped_line:
.page:
    jsr macro_read
    beq .end
.next:
macro_skip_mapped_byte:
    cmp #13
    beq .newline
    cmp #10
    beq .newline
    iny
    beq .crossed_page
    cpy macro_end
    beq .check_end
macro_skip_page:
    lda source,y
    bne .next
    sty macro_input
.end:
    rts
.check_end:
    lda macro_input+1
    cmp macro_end+1
    bne macro_skip_page
    sty macro_input
    lda #0
    rts
.crossed_page:
    sty macro_input
    inc macro_input+1
    jmp .page
.newline:
    sty macro_input
    jmp macro_step

; The graph only needs labels and directives. Skip a three-letter token
; followed by a normal separator in a code body. The encoder still
; validates the mnemonic and operands. Leave all other forms to the graph.
!zone macro_graph_skip_mnemonic
macro_graph_skip_mnemonic:
    cpy #$fd
    bcs .fallback
    tya
    clc
    adc #3
    cmp macro_end
    bcc .letters
    lda macro_input+1
    cmp macro_end+1
    beq .fallback
.letters:
    ldx #3
.letter:
macro_graph_peek:
    lda source,y
    ora #$20
    cmp #'a'
    bcc .fallback
    cmp #'z'+1
    bcs .fallback
    iny
    dex
    bne .letter
macro_graph_separator:
    lda source,y
    cmp #' '
    beq .skip
    cmp #9
    beq .skip
    cmp #13
    beq .skip
    cmp #10
    beq .skip
    cmp #';'
    bne .fallback
.skip:
    jsr macro_skip_mapped_byte
    clc
    rts
.fallback:
    sec
    rts
; The packed loan uses the ordinary reader. The raw stock can redirect
; this entry to the extra mapped copier at the end of its image.
macro_copy_run:
    jmp macro_read
""")
    copyfile(experiment / "asm-mapped-copy.asm", source / "asm-mapped-copy.asm")
    main = source / "main.asm"
    body = main.read_text()
    inclusion = '    !source "src/asmreach.asm"\n'
    assert body.count(inclusion) == 1
    main.write_text(body.replace(inclusion, inclusion + '    !source "src/asm-mapped-copy.asm"\n'))


def configure_cached_assembly_constants(source, hosted):
    with (source / "stock-cache-layout.asm").open("a") as layout:
        layout.write("asm_constant_lookup_wire = asm_owned_ram+$1b0\n")
        if hosted:
            layout.write("asm_banked_constant_lookup = 1\nasm_constant_lookup_ram = $fbc0\n"
                         "asm_constant_lookup_gate = asm_macro_map_ram-8\n")
        else:
            layout.write("asm_constant_lookup_ram = asm_opcode_ram+$318\n")
    symbols = source / "asmsymbols.asm"
    body = symbols.read_text()
    original = "    jsr lookup_constant\n    bcs asm_label_value\n"
    assert body.count(original) == 1
    if hosted:
        start = body.index("    ldx #7\n.copy:\n", body.index("asm_constant:\n"))
        end = body.index(original, start) + len(original)
        body = body[:start] + """    php
    sei
    jsr asm_constant_lookup_gate
    pla
    and #4
    bne +
    cli
+   bcs asm_label_value
""" + body[end:]
    else:
        body = body.replace(original, "    jsr asm_constant_lookup_ram\n    bcs asm_label_value\n")
    symbols.write_text(body)


def configure_readyos_decoded_phases(stage):
    source = stage / "src"
    resident = source / "resident.asm"
    body = resident.read_text()
    packed_tail = """    cpx #phase_emit
    bne +
    ldx #dispatch_emit_tail
    jsr stage_gateway_emit_tail
    ldx #phase_emit
+   jsr overlay_descriptor
"""
    phase_dispatch = """    cpx #phase_parse
    beq .stock
    cpx #phase_emit
    bne +
.stock:
    jmp load_admitted_compiler_phase
+   jsr overlay_descriptor
"""
    assert body.count(packed_tail) == 1
    body = body.replace(packed_tail, phase_dispatch)
    descriptor = """    sta dma_reu+2
    lda #0
    sta dma_reu
    sta dma_c64
    lda .cache_pages,x
"""
    assert body.count(descriptor) == 1
    body = body.replace(descriptor, "overlay_cache_descriptor_bank:\n" + descriptor)
    body = body.replace(">edit_cache_reu,>parse_cache_reu,>emit_cache_reu",
                        ">edit_cache_reu,stock_rppraw_page,stock_rperaw_page")
    start = body.index("; This fragment was saved with the gateway")
    end = body.index("managed_run_demands:", start)
    resident.write_text(body[:start] + """; Parse and Emit checkout preserves the same window and phase handoffs.
load_admitted_compiler_phase:
    lda stock_cache_bank
    jsr overlay_cache_descriptor_bank
    jmp load_window
    !fill 14-(*-load_admitted_compiler_phase),0
""" + body[end:])

    # Keep the fixed seed offsets and check all generated suffixes.
    # The main Parse and Emit images come from the decoded boot archive.
    packer = stage / "tools/pack_boot.py"
    text = packer.read_text()
    placement = '        placements[symbols[f"phase_{name}"]] = stage, len(phases), len(tokens)'
    assert text.count(placement) == 1
    assemble_phase = "        tokens, stage = pack_phase(name, [(window, data[begin:end])])"
    assert text.count(assemble_phase) == 1
    text = text.replace(assemble_phase, """        if name == "edit":
            tokens, stage = pack_phase(name, [(window, data[begin:end])])
        else:
            tokens = struct.pack("<H", window) + pack_block(data[begin:end])
            stage = symbols[f"{name}_packed_end"] - len(tokens)""")
    packed_suffix = '        if name == "emit" and symbols.get("emit_tail_bytes"):\n'
    assert text.count(packed_suffix) == 1
    text = text.replace(packed_suffix, """        if name == "emit" and symbols.get("ordinal_readyos_modal_scope"):
            # Keep the fixed snapshot fragment. The modal gateway occupies
            # the old indexed suffix slot and Emit comes from decoded stock.
            emit_tail = tokens[-symbols["emit_tail_bytes"]:]
        elif name == "emit" and symbols.get("emit_tail_bytes"):
""")
    packer.write_text(text.replace(placement, """        if name in ("parse", "emit"):
            tokens = b""
""" + placement))



def configure_readyos_encoder_loan(stage):
    # The checked graph prepares the gate before returning its pages.
    # The macro map's idle Pascal key loan remains available during Emit.
    source = stage / "src"
    graph = source / "asmgraphstock.asm"
    body = graph.read_text()
    anchor = "    jsr macro_graph_commit\n"
    assert body.count(anchor) == 1
    graph.write_text(body.replace(anchor, "    jsr stage_readyos_asm_encoder\n") + """
stage_readyos_asm_encoder = asm_graph_end+$60
""")

    packet = stage / "graph-stock.asm"
    body = packet.read_text()
    anchor = "    !fill macro_graph_commit-*,0\n"
    assert body.count(anchor) == 1
    packet.write_text(body.replace(anchor, """    !fill stage_readyos_asm_encoder-*,0
    !source "readyos-raw-encoder.asm"
""" + anchor))
    copyfile(experiment / "readyos-raw-encoder.asm", stage / "readyos-raw-encoder.asm")
    copyfile(experiment / "readyos-encoder-reader.asm", source / "readyos-encoder-reader.asm")

    callers = source / "publicarraycallers.asm"
    body = callers.read_text()
    anchor = ".load_encoder:\n    ldx #1\n    jmp load_asm_seed\n"
    assert body.count(anchor) == 1
    callers.write_text(body.replace(anchor, anchor.replace("jmp load_asm_seed", "jmp load_readyos_asm_encoder")))



def configure_plain_assembly(stage, readyos):
    source = stage / "src"
    copyfile(experiment / "asm-plain-preflight.asm", source / "asm-plain-preflight.asm")
    bridge = source / "asmmacrobridge.asm"
    body = bridge.read_text()
    preload = "    ldx #0\n    jsr load_asm_seed\n" if readyos else "asm_macro_prepass:\n"
    assert body.count(preload) == 1
    admission = ("    jmp asm_try_plain\nasm_full_prepass:\n" if readyos else
                 "    jsr asm_try_plain\n    bcs +\n    rts\n+\n")
    bridge.write_text(body.replace(preload, preload + admission))

    main = source / "main.asm"
    body = main.read_text()
    if readyos:
        # ReadyOS already replaces the packed Parse/Emit streams with
        # boot-admitted images, leaving space in the main REU seed.
        source_budget = re.search(r"(?m)^asm_opcode_token_bytes = (.+)$", body)
        assert source_budget is not None
        body = body.replace(source_budget[0], "asm_opcode_token_bytes = $490", 1)
        body = body.replace("asm_opcode_packed_ram = compiler_key_ram-asm_opcode_token_bytes",
                            "asm_opcode_packed_ram = asm_opcode_ram")
        body += """
asm_try_plain = asm_macro_map_ram
load_readyos_asm_encoder = asm_macro_map_ram+$120
!if asm_opcode_ram+asm_opcode_token_bytes > string_assignment_delimiter {
    !error "plain Assembly checkout exceeds the native map loan"
}
"""
    else:
        body += """
asm_try_plain = asm_constant_lookup_ram
asm_opcode_checkout_bytes = compiler_key_ram-asm_opcode_ram-2
!if asm_opcode_checkout_bytes+2 > stock_rpaops_pages*$100 {
    !error "decoded Assembly opcode stock exceeds its REU packet"
}
"""
    main.write_text(body)


def configure_decoded_assembly_stock(stage):
    source = stage / "src"
    emit = source / "asmemit.asm"
    body = emit.read_text()
    if args.standalone_stock_cache:
        bank = "    cpx #1\n    bcc +\n    lda #1\n+\n"
        assert body.count(bank) == 1
        body = body.replace(bank, """    cpx #2
    bcc .stock
    cpx #4
    beq .stock
    lda #1
    bne .bank
.stock:
    lda #2                 ; standalone startup always reserves bank 2
.bank:
""")
        first = body.index(".targets_lo:")
        table = body[first:]
        table = table.replace("asm_opcode_packed_ram", "asm_opcode_ram")
        table = table.replace("asm_opcode_reu", "(stock_rpaops_page*$100)")
        table = table.replace("asm_opcode_token_bytes", "(asm_opcode_checkout_bytes+2)")
        table = table.replace("asm_encoder_packed_ram", "asm_encoder_ram")
        table = table.replace("asm_encoder_reu", "(stock_rpaenc_page*$100)")
        table = table.replace("asm_encoder_token_bytes", "(asm_encoder_size+2)")
        table = table.replace("asm_macro_packed_ram", "asm_macro_ram")
        table = table.replace("<asm_macro_reu,", "<asm_prewarm_macro_reu,")
        table = table.replace(">asm_macro_reu,", ">asm_prewarm_macro_reu,")
        table = table.replace("asm_macro_token_bytes", "(asm_macro_size+2)")
        body = body[:first] + table
    checked = "    jsr verify_asm_seed\n    bne asm_tool_unavailable\n    jmp unpack_staged_block\n"
    assert body.count(checked) == 1
    verify = """    jsr verify_asm_seed
    bne asm_tool_unavailable
!if hosted = 0 {
    cpx #2
    bcc .ready
    cpx #4
    beq .ready
} else {
    cpx #0
    beq .ready
}
    cpx #asm_seed_macro_control
    beq .control
    jmp unpack_staged_block
.control:
    jmp asm_raw_control_gate
.ready:
    rts
"""
    emit.write_text(body.replace(checked, verify))
    main = source / "main.asm"
    layout = main.read_text()
    if args.standalone_stock_cache:
        layout += """
asm_prewarm_macro_pages = 7
asm_prewarm_macro_reu = (stock_rpaops_page+stock_rpaops_pages)*$100
asm_prewarm_scratch_reu = $f800
!if asm_macro_size+2 > asm_prewarm_macro_pages*$100 {
    !error "decoded macro exceeds its prewarm REU extent"
}
"""
    main.write_text(layout + """
!if <asm_encoder_ram { !error "decoded encoder must start at a page boundary" }
!if asm_encoder_ram+asm_encoder_size+2 > emitter_imports {
    !error "decoded encoder seal overlaps live imports"
}
!if asm_encoder_size+2 > stock_rpaenc_pages*$100 {
    !error "decoded encoder exceeds its REU stock packet"
}

asm_raw_control_gate_bytes = 50
asm_raw_control_gate = asm_macro_control_packed_ram+asm_macro_control_token_bytes-asm_raw_control_gate_bytes
!if asm_raw_control_gate < asm_macro_control_ram+asm_macro_control_size+2 {
    !error "macro control DMA overwrites its own gate"
}
!if asm_macro_control_size+2 > stock_rpamct_pages*$100 {
    !error "decoded macro control exceeds its boot stock"
}
!if hosted {
    !if (stock_rpamct_page-1)*$100 < emit_cache_reu | (stock_rpamct_page+stock_rpamct_pages)*$100 > edit_cache_reu-$100 {
        !error "decoded Assembly archive overlaps ReadyOS work-bank helpers"
    }
}
""")

    packer = stage / "tools/pack_boot.py"
    body = packer.read_text()
    packed = '    control, _ = pack_phase("asm_macro_control", ['
    start = body.index(packed)
    end = body.index("], fixed=True)", start) + len("], fixed=True)")
    stage_target = '(symbols["asm_macro_control_ram"], macro_control)'
    assert body[start:end].count(stage_target) == 1
    body = body[:start] + """
    mapped_tail = symbols["macro_copy_mapped_run"] - symbols["asm_macro_control_ram"]
    packed_control = macro_control[:mapped_tail]
""" + body[start:end].replace(stage_target, stage_target.replace("macro_control)", "packed_control)")) + """
    gate = (Path(__file__).resolve().parent.parent / "asm-raw-control-gate.bin").read_bytes()
    _, used = unpack_stream_block(control, 2)
    if len(gate) != symbols["asm_raw_control_gate_bytes"] or used > len(control)-len(gate):
        raise ValueError("Macro control gate overlaps packed data")
    control = control[:-len(gate)] + gate
    raw_control = bytearray(macro_control)
    entry = symbols["macro_copy_run"] - symbols["asm_macro_control_ram"]
    if raw_control[entry:entry+3] != b"\\x4c" + struct.pack("<H", symbols["macro_read"]):
        raise ValueError("Mapped copy entry is missing from macro control")
    raw_control[entry+1:entry+3] = struct.pack("<H", symbols["macro_copy_mapped_run"])
    write_decoded_assembly_stock("control", raw_control, control, symbols["stock_rpamct_pages"])""" + body[end:]
    encoder = '    assembly, _ = pack_phase("asm_encoder", [(symbols["asm_encoder_ram"], data[asm_start:asm_end])], fixed=True)\n'
    assert body.count(encoder) == 1
    body = body.replace(encoder, encoder + """
    write_decoded_assembly_stock("encoder", data[asm_start:asm_end], assembly,
                                 symbols["stock_rpaenc_pages"])
""")
    opcode = '    opcode, _ = pack_phase("asm_opcode", [(symbols["asm_opcode_ram"], data[asm_end:opcode_end])], fixed=True)\n'
    assert body.count(opcode) == 1
    image = """
    plain = (Path(__file__).resolve().parent.parent / "asm-plain-preflight.bin").read_bytes()
    base = data[asm_end:opcode_end]
    offset = symbols["asm_try_plain"] - symbols["asm_opcode_ram"]
    if len(base) > offset:
        raise ValueError("Assembly preflight overlaps the opcode worker")
    plain_opcodes = base.ljust(offset, b"\\0") + plain
"""
    if args.readyos_stock_cache:
        body = body.replace(opcode, image + """
    size = symbols["asm_opcode_token_bytes"]
    if len(plain_opcodes) > size:
        raise ValueError("Decoded Assembly opcodes exceed the ReadyOS seed")
    opcode = plain_opcodes.ljust(size, b"\\0")
""")
    if args.standalone_stock_cache:
        body = body.replace(opcode, image + opcode + """
    size = symbols["asm_opcode_checkout_bytes"]
    if len(plain_opcodes) > size:
        raise ValueError("Assembly preflight crosses the standalone compiler keys")
    write_decoded_assembly_stock("opcode", plain_opcodes.ljust(size, b"\\0"), opcode,
                                 symbols["stock_rpaops_pages"])
""")
        macro = '    macro, _ = pack_phase("asm_macro", [(symbols["asm_macro_ram"], data[record_end:macro_end])],'
        start = body.index(macro)
        # Find this packed block's closing line, independent of its line wrapping.
        end = body.index("fixed=True)", start) + len("fixed=True)")
        body = body[:end] + """
    # Keep the compressed seed's normal decoder and put the raw seal in
    # its unused tail. Both representations now have the same zero sums.
    _, used = unpack_stream_block(macro, 2)
    if used > len(macro)-4:
        raise ValueError("Macro prewarm seal exceeds packed padding")
    image = data[record_end:macro_end]
    raw_seal = checked_header(image, len(image)+2, -(len(image)+2) & 255)[-2:]
    macro = checked_header(macro[:-4] + raw_seal, len(macro), -len(macro) & 255)
""" + body[end:]
    start = body.index("def pack_main_seed(")
    body = body[:start] + """def write_decoded_assembly_stock(name, image, packed, pages):
    # The existing guard has one checksum per worker. The decoded form
    # carries two balancing bytes so it can use the same linked guard.
    expected_low, expected_high = rolling_sum(packed, -len(packed) & 255)
    salt = -(len(image) + 2) & 255
    low, high = rolling_sum(image, salt)
    balance = (expected_high - high - low - expected_low) & 255
    decoded = image + bytes((balance, (expected_low - low - balance) & 255))
    capacity = pages * 256
    if len(decoded) > capacity:
        raise ValueError(f"Decoded Assembly {name} exceeds its stock packet")
    if rolling_sum(decoded, salt) != (expected_low, expected_high):
        raise ValueError(f"Decoded Assembly {name} does not match its linked seal")
    stock = Path(__file__).resolve().parent.parent / f"asm-raw-{name}.bin"
    stock.write_bytes(decoded.ljust(capacity, b"\\0"))


""" + body[start:]
    packer.write_text(body)


def configure_readyos_nested_record_checkout(source):
    path = source / "loadnestedrecord.asm"
    body = path.read_text()
    start = body.index("    lda nested_record_cached\n")
    end = body.index("    ldx #parse_gate_save-parse_record_dma\n", start)
    body = body[:start] + """    jsr load_nested_record_file
    bcs .discard
    jsr check_nested_record_stock
    bcs .discard
""" + body[end:]
    start = body.index("    lsr nested_record_cached\n")
    end = body.index("nested_record_transfer:\n", start)
    body = body[:start] + """select_implicit_record_tool:
    ldx #>record_implicit_ram
    ldy #record_implicit_pages
    bne nested_record_select

""" + body[end:]
    body = body.replace("    ldx #>nested_record_ram\n.pages:\n", "    ldx #>nested_record_ram\n", 1)

    body = body.replace("    lda #0\n    jsr stage_record_pages\n", "    jsr stage_record_pages\n", 1)
    start = body.index("    sta .warm\n", body.index("stage_record_pages:\n"))
    end = body.index("    ldx .row\n    lda .pages,x\n", start)
    body = body[:start] + """    lda #0
    sta .row
    sta .check_index
.next:
    ldx .row
    lda .pages,x
    clc
    adc #>nested_record_ram
    tax
    lda #>nested_record_ram
    jsr read_record_pages_at
    bcs .read_error
    tya
    beq .compare
.read_error:
    sec
    rts
.compare:
    lda nested_record_mirror
    cmp #$ff
    beq .software
    sta dma_reu+2
    lda .check_index
    clc
    adc #stock_nested_mirror_page
    sta dma_reu+1
    lda #$93
    jsr dma
    lda $df00
    and #$60
    cmp #$40
    bne .bad
    lda .check_index
    clc
    adc dma_len+1
    sta .check_index
    jmp .checked
.software:
""" + body[end:]
    warm_check = "    lda .warm\n    bne .advance\n    jsr .stage\n"
    assert body.count(warm_check) == 1
    body = body.replace(warm_check, ".checked:\n    jsr .stage\n")
    body = body.replace(".warm = nested_page_work\n", "")
    body = body.replace("; The raw packets share a staging loan but have separate warm caches.",
                        "; Stage admitted rows in the normal compile loans.")
    body = body.replace("    cmp #.end-.pages\n    bcc .next\n",
                        "    cmp #.end-.pages\n    bcs +\n    jmp .next\n+\n")
    path.write_text(body)

    path = source / "recordcompilation.asm"
    body = path.read_text()
    cached = "nested_record_cached: !byte 0\n"
    assert body.count(cached) == 1
    path.write_text(body.replace(cached, "nested_record_mirror: !byte $ff\n"))


def configure_readyos_stock_cache(stage, *, public_ordinals=False, named_ordinals=False,
                                  ordinal_gateway=False, ordinal_syntax=False, record_selectors=False):
    source = write_stock_cache_layout(stage, "readyos", public_ordinals=public_ordinals,
                                      named_ordinals=named_ordinals, ordinal_gateway=ordinal_gateway,
                                      ordinal_syntax=ordinal_syntax, record_selectors=record_selectors)
    use_auxiliary = public_ordinals or ordinal_syntax or record_selectors
    configure_cached_assembly_constants(source, hosted=True)
    configure_decoded_assembly_stock(stage)
    record = source / "recordcompilation.asm"
    body = record.read_text()
    owned = "    !word local_record_stock_ram,owned_local_record_reu,local_record_stock_bytes"
    assert body.count(owned) == 1
    record.write_text(body.replace(
        owned, "    !word local_record_stock_ram,stock_rprgat_page*$100,stock_rprgat_pages*$100"))
    install = source / "installcomparison.asm"
    body = install.read_text()
    route = "    cmp host_reu_bank\n    beq .fragment\n    ldx #record_packed_app_end\n.fragment:"
    assert body.count(route) == 1 and body.endswith("    rts\n")
    body = body.replace(route, "    cmp host_reu_bank\n    bne .done\n.fragment:")
    install.write_text(body.removesuffix("    rts\n") + ".done:\n    rts\n")
    with (source / "main.asm").open("a") as layout:
        layout.write("""
!if (stock_rpaenc_page+stock_rpaenc_pages)*$100 > edit_cache_reu-$100 {
    !error "decoded assembly boot stock overlaps ReadyOS work-bank caches"
}
!if stock_rprgat_pages*$100 > local_record_stock_bytes {
    !error "decoded Record gate crosses the packed staging loan"
}
""")

    adapter = source / "readyos.asm"
    body = adapter.read_text()
    if use_auxiliary:
        # This byte survives the packed resident restore during launcher resume.
        # host_reu_claim can reuse host_reu_page until it validates the snapshot.
        scratch = "mapped_type: !byte 0\n"
        assert body.count(scratch) == 1
        body = body.replace(scratch, "mapped_type = host_reu_page\nordinal_stock_bank: !byte $ff\n")
    adapter.write_text(body + "\nstock_cache_bank = resume_cookie\n")

    bootstrap = source / "bootstrap.asm"
    allocation = "    jsr allocate_parser_bank\n    sta parser_helpers_bank\n"
    ordinal_bank = """    jsr allocate_parser_bank
    sta ordinal_boot_bank
    cmp #$ff
    beq .set_compiler_bank
""" if use_auxiliary else ""
    assert bootstrap.read_text().count(allocation) == 1
    bootstrap.write_text(bootstrap.read_text().replace(allocation, f"""    jsr allocate_parser_bank
    cmp #$ff
    beq .set_compiler_bank
    sta stock_cache_bank
{ordinal_bank}    jsr allocate_parser_bank
.set_compiler_bank:
    sta parser_helpers_bank
"""))

    shell = source / "standalone.asm"
    body = shell.read_text()
    resume = "    lda resume_cookie\n    cmp #$a7\n    beq .resume\n"
    cookie = "    lda #$a7\n    sta resume_cookie\n"
    assert body.count(resume) == body.count(cookie) == 1
    # Keep the snapshot boundaries at the same CPU addresses. REU
    # fragments elsewhere in the image are placed relative to them.
    shell.write_text(body.replace(resume, "    lda stock_cache_bank\n    cmp #0\n    bne .resume\n")
                         .replace(cookie, "    lda #$a7\n    bit stock_cache_bank\n"))

    reader = source / "recordstockio.asm"
    reader_body = reader.read_text()
    following = "note_public_record_bound:"
    assert reader_body.count(following) == 1
    reader.write_text('record_stock_reader_begin:\n'
                      '!source "src/stockarchive-reader.asm"\n'
                      '!fill record_stock_reader_begin+77-*,0\n'
                      'read_record_pages_at = read_cached_stock_pages\n'
                      'close_record_stock = close_cached_stock\n\n'
                      + following + reader_body.split(following, 1)[1])

    for filename, packet, end in (("loadnestedrecord.asm", "rpnest2", ".end_name"),
                                  ("qualifiedgateway.asm", "rptype", ".name_end")):
        path = source / filename
        body = path.read_text()
        legacy = (f"    lda #{end}-.name\n"
                  "    ldx #<.name\n    ldy #>.name\n    jsr open_record_stock\n")
        assert body.count(legacy) == 1
        path.write_text(body.replace(legacy, f"    lda #stock_{packet}_page\n"
                                            f"    ldx #stock_{packet}_pages\n"
                                            "    jsr open_cached_stock\n"))

    configure_readyos_nested_record_checkout(source)

    publisher = source / "schemapublishload.asm"
    body = publisher.read_text()
    legacy = ("    lda #.name_end-.name\n    ldx #<.name\n"
              "    ldy #>.name\n    jsr open_record_stock\n")
    publisher_name = '.name: !text "RPSCOM"\nschema_stock_kind: !text "P,S"\n.name_end:\n'
    assert body.count(legacy) == body.count(publisher_name) == 1
    publisher.write_text(body.replace(legacy, """    lda #stock_rpscomp_page
    ldx #stock_rpscomp_pages
    ldy schema_stock_kind
    cpy #'P'
    beq +
    lda #stock_rpscomn_page
    ldx #stock_rpscomn_pages
+   jsr open_cached_stock
""").replace(publisher_name, "schema_stock_kind: !byte 0\n"))

    comparison = source / "comparisonfile.asm"
    comparison.write_text("""; Install the checked compiler and native companion from boot stock.
!zone comparison_file
load_comparison_file:
    lda #stock_rpcmpz_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>comparison_disk_stage
    sta dma_c64+1
    lda #>comparison_disk_bytes
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>comparison_disk_end
    jsr checksum_through_page
    bne .done
    jsr install_comparison_stock
    jmp resume_asm_loader_ram
.done:
    rts
!if stock_rpcmpz_pages <> (comparison_disk_bytes+resume_asm_disk_end-resume_asm_disk_stage)/$100 {
    !error "Compiler companion cache and checkout use different extents"
}
""")

    native = source / "resumeasmstock.asm"
    body = native.read_text()
    start = body.index(".next:\n")
    end = body.index("    lda #0\n    sta dma_c64\n", start)
    native.write_text(body[:start] + """    lda #stock_rpcmpz_page+>comparison_disk_bytes
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>resume_asm_disk_stage
    sta dma_c64+1
    lda #>(resume_asm_disk_end-resume_asm_disk_stage)
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>resume_asm_disk_end
""" + body[end:].replace("    bne .aborted\n", "    beq +\n    rts\n+\n", 1))

    seed = source / "bootseedfile.asm"
    boot = "    jsr seed_runtime\n    bcc .ready\n"
    assert seed.read_text().count(boot) == 1
    seed_runtime = "" if use_auxiliary else "    jsr seed_runtime\n    bcs .failed\n"
    admit = seed_runtime + "    jsr boot_system_stock\n    bcc .ready\n.failed:\n"
    seed.write_text(seed.read_text().replace(boot, admit) + '\n!source "src/stockarchive-boot.asm"\n')


def configure_standalone_stock_cache(stage, *, public_ordinals=False, named_ordinals=False,
                                     ordinal_syntax=False, record_selectors=False):
    source = write_stock_cache_layout(stage, "standalone", public_ordinals=public_ordinals,
                                      named_ordinals=named_ordinals, ordinal_syntax=ordinal_syntax,
                                      record_selectors=record_selectors)
    use_auxiliary = public_ordinals or ordinal_syntax or record_selectors
    with (source / "stock-cache-layout.asm").open("a") as layout:
        layout.write("stock_cache_bank = standalone_seeded\n")
        if use_auxiliary:
            layout.write("ordinal_stock_bank = 3\n")
    configure_cached_assembly_constants(source, hosted=False)
    configure_decoded_assembly_stock(stage)
    # The named-index packer links the cold loader independently, so the
    # extra startup code does not consume addresses in the raw ACME image.
    signature = stage / "named-index-signature.asm"
    body = signature.read_text()
    stock_error = "STOCK ERR" if named_ordinals or ordinal_syntax or record_selectors else "RPSTKS CACHE ERROR"
    body = body.replace("    beq .byte\n    bne .close_bad\n",
                        "    beq .byte\n    jmp .close_bad\n")
    finish = "    lda #$91\n    jsr .workspace\n    jmp finish_cold_seed\n"
    assert body.count(finish) == 1
    signature.write_text(body.replace(finish, """    jsr boot_system_stock
    bcc .stock_ready
    ldx #<.stock_error
    ldy #>.stock_error
    jsr say
    lda #$80
    bne .mark_stock
.stock_ready:
    lda #2
.mark_stock:
    sta standalone_seeded
""" + finish.replace("jmp finish_cold_seed", "jmp .prewarm"))
                         + f"""
.prewarm:
    lda standalone_seeded
    bmi .finish_seed
    ; The boot PRG has already installed these compact images in REU.
    ; Populate the existing decoded cache before returning to runtime_init.
    ldx #phase_parse
    jsr load_packed_overlay
    ldx #phase_emit
    jsr load_packed_overlay
.finish_seed:
    jmp finish_cold_seed
.stock_error: !text 13,"{stock_error}",13,0
!source "src/stockarchive-boot.asm"
!source "src/asmprewarm.asm"
""")

    loader = source / "recordstockloader.asm"
    body = loader.read_text()
    start = body.index("    lda #.name_end-.name\n", body.index("!zone read_standalone_record_stock"))
    checksum = body.index("    eor .crc_high\n", start)
    after_crc = body.index("    sta .crc_high\n", checksum) + len("    sta .crc_high\n")
    verify = body.index("    lda .crc_low\nrecord_stock_crc_lo", after_crc)
    end = body.index('!source "src/ordinal-record-cold-mapper.asm"', verify)
    verified = body[verify:end].replace("    jmp .finish\n", "    rts\n")
    loader.write_text(body[:start] + """    !if record_file_pages <> stock_rprstj_pages { !error "Record archive extent changed" }
    lda stock_cache_bank
    cmp #2
    bne .bad
    lda #$ff
    sta .crc_low
    sta .crc_high
    lda #1
    sta .page
    lda #stock_rprstj_page
    sta .archive_page
.load:
    lda .archive_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>load_stage
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    lda #0
    sta .offset
.read:
    ldx .offset
    lda load_stage,x
""" + body[checksum:after_crc] + """    inc .offset
    bne .read
    ldx .page
    beq .check
    jsr .transfer_page
    inx
    cpx #record_file_pages
    bcc +
    ldx #0
+   stx .page
    inc .archive_page
    bne .load
.bad:
    sec
    rts
.check:
""" + verified + ".archive_page: !byte 0\n\n" + body[end:])


def assemble_with_experiment(stage, readyos):
    patches = ["readyos-experiment.patch"]
    if args.discovery:
        patches.append("readyos-discovery.patch")
    if args.graph_stock:
        host = "readyos" if readyos else "standalone"
        patches = ["native-graph-stock.patch", f"{host}-graph-dispatch.patch"]
    if args.graph_qualify:
        patches.extend((f"{host}-graph-qualify.patch", "discarded-qualify.patch",
                        "borrowed-qualify.patch", "child-address-qualify.patch"))
        if readyos:
            patches.extend(("readyos-native-recovery.patch", "readyos-type-heap.patch"))
        else:
            patches.append("standalone-record-cache.patch")
    for patch in patches:
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", experiment / patch], cwd=stage, check=True)
    if args.transient_run_providers:
        indexed = experiment.parent.parent / "indexed-pointers"
        for patch in (f"{host}-run-workspace.patch", "run-provider-staging.patch"):
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / patch], cwd=stage, check=True)
        if args.indexed_run_checkout:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "run-index-invalidate.patch"],
                cwd=stage, check=True)
        if args.indexed_native_binding:
            for patch in ("native-provider-binding.patch", f"{host}-native-provider.patch"):
                run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / patch], cwd=stage, check=True)
            if readyos:
                run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-companion-reader.patch"],
                    cwd=stage, check=True)
        if args.indexed_owned_mount:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-owned.patch"],
                cwd=stage, check=True)
        if args.indexed_bankless_mount:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-bankless.patch"],
                cwd=stage, check=True)
        if args.indexed_bankless_build:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-bankless-build.patch"],
                cwd=stage, check=True)
        if args.indexed_readyos_catalog:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-catalog.patch"],
                cwd=stage, check=True)
        if args.indexed_readyos_emit:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-emit.patch"],
                cwd=stage, check=True)
        if args.indexed_readyos_shared_parse:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-shared-parse.patch"],
                cwd=stage, check=True)
        if args.indexed_readyos_parse_mount:
            copyfile(indexed / "readyos_parse_entries.asm", stage / "src" / "indexed-parse-entries.asm")
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-parse-mount.patch"],
                cwd=stage, check=True)
        if args.indexed_readyos_parse_cache:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-indexed-parse-cache.patch"],
                cwd=stage, check=True)
        if args.indexed_boot_mount:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "standalone-indexed-mount.patch"],
                cwd=stage, check=True)
            main = stage / "src" / "main.asm"
            main.write_text("indexed_boot_mount = 1\n" + main.read_text())
            copyfile(indexed / "run_checkout.asm", stage / "src" / "indexed-run-checkout.asm")
            (stage / "indexed-run-seal.asm").write_text("indexed_stock_seal = 0\n")
        if args.indexed_parse_mount:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "standalone-indexed-parse.patch"],
                cwd=stage, check=True)
        if args.indexed_catalog_mount:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "standalone-indexed-catalog.patch"],
                cwd=stage, check=True)
        if args.indexed_emit_mount:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "standalone-indexed-emit.patch"],
                cwd=stage, check=True)
        if args.indexed_emit_mount or args.indexed_readyos_emit:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "assembly-indexed-emit.patch"],
                cwd=stage, check=True)
        if args.indexed_pointer_results:
            main = stage / "src" / "main.asm"
            feature = "indexed_pointer_results = 1\n"
            if not readyos:
                feature += "indexed_parse_result = indexed_parse_ram+12\n"
            main.write_text(feature + main.read_text())
            for patch in ("indexed-pointer-results.patch", f"{host}-indexed-result-suffix.patch"):
                run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / patch], cwd=stage, check=True)
        if args.readyos_provider_prefix_return:
            main = stage / "src" / "main.asm"
            feature = ("provider_prefix_return_ram = link_validator_packed_ram+link_validator_head_bytes+link_header_fragment+link_map_fragment\n"
                       "provider_prefix_return_reu = (asm_validate_reu+readyos_tail+asm_validate_token_bytes)&$ffff\n"
                       "provider_prefix_return_capacity = link_validate_fragment\n")
            main.write_text(feature + main.read_text())
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-provider-prefix-return.patch"],
                cwd=stage, check=True)
    if args.readyos_case_label_ranges or args.standalone_case_label_ranges:
        cases = experiment.parent.parent / "case-label-ranges"
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", cases / "case-lowering.patch"],
            cwd=stage, check=True)
        if readyos:
            copyfile(cases / "readyos-checkout.asm", stage / "src" / "readyos-case-checkout.asm")
            copyfile(cases / "readyos-placement.asm", stage / "src" / "readyos-case-placement.asm")
            main = stage / "src" / "main.asm"
            main.write_text('readyos_case_ranges = 1\n' + main.read_text()
                            + '\n!source "src/readyos-case-placement.asm"\n')
            with (stage / "src" / "parsecase.asm").open("a") as source:
                source.write('\n!source "src/readyos-case-checkout.asm"\n')
        else:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", cases / "standalone-checkout.patch"],
                cwd=stage, check=True)
    if args.standalone_saved_results:
        copyfile(saved_results / "standalone-phase-entries.asm", stage / "src/saved-result-phase-entries.asm")
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", saved_results / "standalone-indexed.patch"],
            cwd=stage, check=True)
    if args.readyos_saved_results:
        copyfile(saved_results / "arguments-tool.asm", stage / "src" / "saved-arguments-tool.asm")
        main = stage / "src" / "main.asm"
        source = main.read_text()
        # Use the dispatcher packet's padding for the longer Emit stream.
        emit_tail = 53 if args.indexed_readyos_parse_cache or args.scalar_promotion else 54
        source = source.replace("emit_tail_bytes = 51", f"emit_tail_bytes = {emit_tail}")
        # The equality scanner leaves room for the larger primary Parse stream.
        scanner_budget = "$361" if args.indexed_readyos_parse_cache else "$360"
        source = source.replace("scanner_token_bytes = $363-9*public_pointer_var_calls",
                                f"scanner_token_bytes = {scanner_budget}-9*public_pointer_var_calls")
        # The relocated pointer parser increases the packed BASIC shadow.
        # Shift the same number of typed bytes into the schema padding.
        source = source.replace("host_banked_token_bytes = $67e-public_array_callers",
                                "host_banked_token_bytes = $680-public_array_callers")
        if args.indexed_readyos_parse_cache:
            source = source.replace("asm_typed_schema_bytes = $30", "asm_typed_schema_bytes = $32")
        else:
            source = source.replace("asm_typed_schema_bytes = $2f", "asm_typed_schema_bytes = $31")
        main.write_text("readyos_saved_results = 1\n" + source)
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", saved_results / "readyos-indexed.patch"],
            cwd=stage, check=True)
    if args.scalar_promotion:
        for name in ("comparison-width.asm", "ordinal-literal.asm"):
            copyfile(scalar_promotions / name, stage / "src" / name)
        for name in ("numeric-terms.patch", "condition-scan.patch", f"{host}-condition-width.patch",
                     "case-selector-width.patch"):
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", scalar_promotions / name], cwd=stage, check=True)
    if args.readyos_decoded_parse:
        main = stage / "src/main.asm"
        source = main.read_text().replace("indexed_parse_cache_driver_ram+$12", "indexed_parse_driver_ram+$82")
        main.write_text("readyos_decoded_parse = 1\n"
                        "decoded_parse_stage = statement_kind\n"
                        "decoded_parse_warm = decoded_parse_stage+$48\n"
                        "decoded_parse_cold = decoded_parse_warm+3\n"
                        "decoded_parse_tail_reu = indexed_parse_cache_reu+indexed_parse_pages*$100\n"
                        "decoded_parse_transfer_bytes = 26\n"
                        "decoded_parse_transfer_reu = link_map_fragment_reu"
                        "+link_map_fragment-decoded_parse_transfer_bytes\n" + source)
        compiler = stage / "src/compilecomparison.asm"
        with compiler.open("a") as stream:
            stream.write("\n" + (indexed / "readyos_decoded_parse_mount.asm").read_text())
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-decoded-parse.patch"],
            cwd=stage, check=True)
    if args.readyos_retain_link_cache:
        main = stage / "src/main.asm"
        main.write_text("readyos_retained_link_cache = 1\n"
                        "catalog_owned_head_reu = record_pointer_previous_archive_reu+body_archive_stride\n"
                        "catalog_owned_head_pages = 5\n"
                        "catalog_owned_tail_reu = compiler_cache_end\n"
                        "catalog_owned_tail_pages = 1\n" + main.read_text())
    if args.readyos_retain_record_cache:
        copyfile(indexed / "readyos_record_mirror.asm", stage / "readyos_record_mirror.asm")
        for name in ("readyos-record-mirror-trial.patch", "readyos-record-checkout-address.patch"):
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / name], cwd=stage, check=True)
    if args.readyos_bankless_record_refill:
        name = "bankless-record-seed.asm"
        copyfile(indexed / name, stage / name)
        run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / "readyos-bankless-record-refill.patch"],
            cwd=stage, check=True)
    if readyos and args.transient_run_providers:
        patches = ["readyos-run-frame-workspace.patch"]
        if not args.indexed_native_binding:
            patches.append("readyos-unindexed-run-packing.patch")
        for name in patches:
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", indexed / name], cwd=stage, check=True)
    if args.named_string_constants:
        configure_named_strings(stage, readyos)
    if args.standalone_named_index:
        index = run_path(str(named_strings / "standalone_index.py"))
        index["configure_standalone_index"](stage)
    if args.readyos_named_index:
        index = run_path(str(named_strings / "readyos_index.py"))
        index["configure_readyos_index"](stage, bankless=args.readyos_bankless_named_index)
    if args.frame_record_spans:
        frame_spans = experiment.parent.parent / "record-value-frames"
        for name in ("frame-span-operand.asm", "frame-span-term.asm"):
            copyfile(frame_spans / name, stage / "src" / name)
        host_patch = "readyos.patch" if readyos else "standalone.patch"
        for name in (host_patch, "stack-destination.patch"):
            run(["patch", "-f", "-F0", "-s", "-p1", "-i", frame_spans / name],
                cwd=stage, check=True)
    if args.readyos_key_spill_backing:
        frames = experiment.parent.parent / "record-value-frames"
        run_path(str(frames / "native_recovery.py"))["configure_readyos_key_backing"](stage)
    if private_record is not None:
        private_record["configure"](stage, record_results=args.record_result_abi)
    if args.public_record_values:
        configure_public_record_values(stage, readyos, private_record)
    if args.record_result_abi:
        configure_record_result_abi(stage, private_record["edit"])
    if args.assembly_record_value_forwarding:
        configure_assembly_value_forwarding(stage, private_record["edit"])
    if args.string_value_run_loan:
        run_path(str(string_value_stock))["configure_run_loan"](
            stage, readyos, signature_preview=args.string_signature_preview)
        if args.record_aggregate_stock:
            aggregate = run_path(str(experiment.parent / "aggregate_run_stock.py"))
            aggregate["configure_admission"](stage, readyos)
            schema_stock = run_path(str(experiment.parent / "aggregate_schema_stock.py"))
            schema_stock["configure_link_schema"](stage / "src", readyos)
            schema_stock["configure_publisher_schema"](stage / "src", readyos)
            schema_stock["configure_qualifier_schema"](stage, readyos)
            parser_stock = run_path(str(experiment.parent / "aggregate_compiler_stock.py"))
            parser_stock["configure"](stage, readyos)
            if args.ordinal_parse_stock:
                ordinal_path = experiment.parent.parent / "ordinal-types/ordinal_parse_stock.py"
                run_path(str(ordinal_path))["configure"](stage, readyos, compact=args.readyos_private_ordinals)
            if args.ordinal_guard_abi:
                ordinal_path = experiment.parent.parent / "ordinal-types/ordinal_signed_admission.py"
                run_path(str(ordinal_path))["configure"](stage, readyos)
            if args.standalone_private_ordinals or args.readyos_private_ordinals:
                from ordinal_parse_stock import configure_standalone_emit_backing
                from ordinal_private_emit_transport import configure as configure_private_emit
                from ordinal_private_parse_stage import configure_compact

                configure_compact(stage / "src", readyos)
                emit_page = None if readyos else configure_standalone_emit_backing(stage, compact=True)
                configure_private_emit(stage, readyos, reu_page=emit_page)
    # Named ReadyOS Parse borrows the selector's low Emit range for its
    # scalar-reference path. Keep the two packaged archive profiles paired.
    selector_stock = args.record_value_selectors or args.public_ordinal_names
    use_auxiliary = args.public_ordinal_stock or ordinal_syntax or selector_stock
    if use_auxiliary and not (args.readyos_stock_cache or args.standalone_stock_cache):
        raise ValueError("Supplemental compiler workers require a boot-admitted stock cache")
    if args.readyos_stock_cache:
        if not readyos:
            raise ValueError("ReadyOS stock caching requires the hosted profile")
        configure_readyos_stock_cache(stage, public_ordinals=args.public_ordinal_stock,
                                      named_ordinals=args.public_ordinal_names,
                                      ordinal_gateway=args.public_ordinal_abi,
                                      ordinal_syntax=ordinal_syntax, record_selectors=selector_stock)
    if args.standalone_stock_cache:
        if readyos:
            raise ValueError("Standalone stock caching requires the standalone profile")
        configure_standalone_stock_cache(stage, public_ordinals=args.public_ordinal_stock,
                                         named_ordinals=args.public_ordinal_names, ordinal_syntax=ordinal_syntax,
                                         record_selectors=selector_stock)
    output.mkdir(parents=True, exist_ok=True)
    if args.public_ordinal_abi:
        from ordinal_public_link_stock import configure_public_ordinal_link

        link_options = {"compiler": True, "named": True} if args.public_ordinal_names else {}
        if args.public_ordinal_names and ordinal_syntax:
            from ordinal_typed_loop_stage import configure_shared_scope

            configure_shared_scope(stage / "src" / "main.asm")
        configure_public_ordinal_link(stage, emitter=True, qualify=True,
                                      scope_via_shell=True, readyos_modal=readyos,
                                      private_vars=ordinal_var, **link_options)
        if args.public_ordinal_names and not readyos:
            main = stage / "src" / "main.asm"
            source = main.read_text()
            budget = next(line for line in source.splitlines() if line.startswith("phase_token_budget = "))
            main.write_text(source.replace(budget + "\n", budget + "+4\n", 1))
        if readyos:
            # The extra Link opcodes grow the compressed resident head.
            # Move four bytes from its adjacent tail without moving RAM.
            resident = stage / "src" / "readyos_resident.asm"
            source = resident.read_text()
            head = "host_resident_head_bytes = $d0f"
            tail = "host_resident_tail_bytes = $cf9"
            assert source.count(head) == source.count(tail) == 1
            resident.write_text(source.replace(head, "host_resident_head_bytes = $d13")
                                .replace(tail, "host_resident_tail_bytes = $cf5"))
        display = "ordinal-public-display.asm"
        copyfile(stage / display, output / display)
    selector_checkout = args.record_value_selectors or (readyos and args.public_ordinal_names)
    if selector_stock:
        selector = run_path(str(experiment.parent.parent / "record-value-frames/record_selector_stock.py"))
    if selector_checkout:
        selector["configure_record_value_selectors"](stage, readyos, selectors=args.record_value_selectors)
    if ordinal_steps:
        from ordinal_step_stage import configure_steps

        configure_steps(stage / "src", readyos)
    if ordinal_var:
        from stock_cache import ORDINAL_VAR_PACKET

        _, page, pages = ORDINAL_VAR_PACKET
        main = stage / "src/main.asm"
        main.write_text(f"ordinal_var_stock = 1\nstock_rpovar_page = ${page:02x}\n"
                        f"stock_rpovar_capacity = {pages}\n" + main.read_text())
        if not readyos:
            from ordinal_var_standalone_stage import configure_standalone_var_transport

            configure_standalone_var_transport(stage / "src")
    if args.graph_stock:
        assemble_with_graph_stock(stage, readyos)
        if args.indexed_run_checkout:
            stock, decoded, packed = pack_indexed_run_stock(stage, indexed)
            if args.indexed_boot_mount:
                (stage / "indexed-run.bin").write_bytes(stock)
                seal = int.from_bytes(stock[-2:], "little")
                (stage / "indexed-run-seal.asm").write_text(f"indexed_stock_seal = ${seal:04x}\n")
                assemble(stage, readyos)
                if pack_indexed_run_stock(stage, indexed)[0] != stock:
                    raise ValueError("Installing the indexed Run stock changed its linked addresses")
            if args.indexed_parse_mount:
                pack_standalone_indexed_compiler(stage, indexed)
            if args.indexed_readyos_catalog:
                build_catalog_loader(stage, indexed)
            if args.indexed_readyos_emit:
                build_readyos_catalog_emitter(stage, indexed)
            if args.indexed_readyos_parse_mount:
                build_readyos_indexed_parser(stage, indexed)
            if args.indexed_owned_mount:
                seed = pack_owned_checkout(stage, indexed, stock)
                (stage / "indexed-owned-seed.bin").write_bytes(seed)
                (output / "probe.index-owned").write_bytes(seed)
            (output / "probe.index").write_bytes(stock)
            print(f"Indexed Run stock uses {decoded} decoded and {packed} packed bytes.")
    else:
        assemble(stage, readyos)
        copyfile(stage / "record-stock.sym", output / "record-stock.sym")
        if args.discovery:
            copyfile(experiment / "discover-signed-gates.asm", stage / "discover-signed-gates.asm")
            assemble_graph_file(stage, "discover-signed-gates.asm", output / "discover-signed-gates.bin")
    if args.named_string_constants:
        assemble_named_strings(stage, output, readyos)
    if args.standalone_named_index:
        index["assemble_standalone_index"](stage)
    if args.readyos_named_index:
        index["assemble_readyos_index"](stage, bankless=args.readyos_bankless_named_index)
    if args.readyos_stock_cache or args.standalone_stock_cache:
        plain = stage / "asm-plain-preflight.asm"
        plain.write_text('!source "app.sym"\n!source "src/asm-plain-preflight.asm"\n')
        run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
             "-o", "asm-plain-preflight.bin", plain.name], cwd=stage, check=True)
        gate = stage / "asm-raw-control-gate.asm"
        gate.write_text('!source "app.sym"\n* = asm_raw_control_gate\n!source "src/asmrawcontrol.asm"\n')
        run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
             "-o", "asm-raw-control-gate.bin", gate.name], cwd=stage, check=True)
    if args.readyos_stock_cache:
        from stock_cache import write_decoded_phases

        boot = run_path(str(stage / "tools" / "pack_boot.py"))
        write_decoded_phases((stage / "app.raw.prg").read_bytes(),
                             boot["read_symbols"](stage / "app.sym"), output)
    if args.readyos_private_record_values:
        copyfile(stage / "record-value-stock.bin", output / "probe.record-value")
        copyfile(stage / "record-value-emit-stock.bin", output / "probe.record-value-emit")
    if ordinal_syntax:
        copyfile(stage / "ordinal-syntax.bin", output / "probe.ordinal-syntax")
    if ordinal_steps:
        copyfile(stage / "ordinal-step-stock.bin", output / "probe.ordinal-step")
    if selector_checkout:
        selector["build_record_selector_stock"](stage, output, readyos)
    elif selector_stock:
        selector["build_unused_record_selector_stock"](output)
    if args.fixed_array_run_stock and not args.fixed_array_values:
        fixed_arrays = experiment.parent.parent / "fixed-array-values"
        stock_tools = run_path(str(fixed_arrays / "run_stock.py"))
        read_symbols = stock_tools["read_symbols"]
        layout = read_symbols(stage / "app.sym") | read_symbols(stage / "string-value-worker.sym")
        stock_tools["build_run_stock"](output / "array-run", layout, readyos, environ.get("ACME", "acme"))
    if ordinal_array_domains:
        from ordinal_array_stage import assemble_array_domains
        from ordinal_signed_link_stock import symbols

        layout = symbols(stage / "app.sym")
        reader = None
        parse = None
        if layout.get("ordinal_array_nominal"):
            parse = symbols(stage / "native-ordinal-callable-routing.sym")
            reader = parse["read_nominal_ordinal_name"]
        assemble_array_domains(output, layout, environ.get("ACME", "acme"),
                               nominal_reader=reader, native_parse=parse)
    if ordinal_var:
        from ordinal_private_var_stock import assemble_private_ordinal_var
        from ordinal_signed_link_stock import symbols

        assemble_private_ordinal_var(output, symbols(stage / "app.sym"), environ.get("ACME", "acme"))
    if args.probe_stage:
        sources = args.probe_stage / "src"
        copytree(stage / "src", sources, dirs_exist_ok=True, ignore=ignore_patterns("*.orig", "*.rej"))
        copyfile(stage / "app.sym", args.probe_stage / "app.sym")
        if args.fixed_array_values:
            artifacts = ("record-stock.sym", "record-value-bounded-stock-read.bin",
                         "record-value-string-signature-install.bin") if readyos else ("record-value-loader.bin",)
            if args.record_aggregate_stock:
                artifacts += ("frame-record-compiler.bin", "record-arena-compiler.bin",
                              "record-field-copy-compiler.bin", "record-string-operand-parse.bin",
                              "record-string-expression-emit.bin", "ordinal-loop-stock.bin",
                              "ordinal-loop-worker.bin", "ordinal-loop-low.bin")
                if readyos:
                    artifacts += ("ordinal-gateway.bin",)
                else:
                    artifacts += ("record-value-loader.sym",)
            if args.ordinal_parse_stock:
                artifacts += ("ordinal-parse-stock.bin", "ordinal-parse-worker.bin",
                              "ordinal-parse-worker.sym")
            if args.standalone_private_ordinals or args.readyos_private_ordinals:
                artifacts += ("ordinal-private-emit-stock.bin", "ordinal-parse-dispatch.bin")
            for name in ("fixed-array-compiler-worker.bin", *artifacts):
                copyfile(stage / name, args.probe_stage / name)


def pack_readyos_with_macro_stock(stage, products, **kwargs):
    pack_readyos_base(stage, products, **kwargs)
    recovery = run_path(str(experiment / "readyos_macro_stock.py"))
    image = products / "probe.prg"
    stock, worker = recovery["worker_packets"](stage, image)
    recovery["set_seal"](stage, worker)
    pack_readyos_base(stage, products, **kwargs)
    if recovery["worker_packets"](stage, image) != (stock, worker):
        raise ValueError("Installing the macro worker seal changed its checked stock")
    (products / "probe.macro-stock").write_bytes(stock)
    (products / "probe.macro-worker").write_bytes(worker)


def pack_readyos_with_macro_graph(stage, products, **kwargs):
    pack_readyos_base(stage, products, **kwargs)
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    layout = boot["read_symbols"](stage / "app.sym")
    image = products / "probe.prg"
    stock = macro_spill["recovery_packet"](image, layout)
    macro_spill["stage_worker"](stage, layout, int.from_bytes(stock[-2:], "little"))
    raw = stage / "graph-stock.raw"
    assemble_graph_file(stage, "graph-stock.asm", raw)
    graph = boot["checked_header"](raw.read_bytes(), layout["asm_graph_packet_end"] - layout["asm_graph_ram"], 0)
    macro_spill["set_graph_seal"](stage, graph)
    assemble_graph_file(stage, "graph-stock.asm", raw)
    if raw.read_bytes() != graph[:-2]:
        raise ValueError("Installing the graph seal changed the graph's payload")
    pack_readyos_base(stage, products, **kwargs)
    if macro_spill["recovery_packet"](image, layout) != stock:
        raise ValueError("Installing the checked graph changed the protected stock")
    (products / "graph-stock.bin").write_bytes(graph)
    (products / "probe.macro-stock").write_bytes(stock)


build["BUILD"]["assemble"] = assemble_with_experiment
readyos_packer = pack_readyos_base
if args.readyos_macro_stock:
    readyos_packer = pack_readyos_with_macro_stock
elif macro_spill:
    readyos_packer = pack_readyos_with_macro_graph


def pack_readyos_with_schema_backing(stage, products, **kwargs):
    schema_stock = run_path(str(experiment.parent / "aggregate_schema_stock.py"))
    kwargs["record_schema_seed"] = schema_stock["build_backing"](
        stage, products, kwargs["record_schema_seed"], environ.get("ACME", "acme"))
    readyos_packer(stage, products, **kwargs)


def pack_readyos_release(stage, products, **kwargs):
    pack = pack_readyos_with_schema_backing if args.record_aggregate_stock else readyos_packer
    pack(stage, products, **kwargs)
    if args.readyos_stock_cache:
        copyfile(stage / "asm-raw-control.bin", products / "probe.rpamct")
        copyfile(stage / "asm-raw-encoder.bin", products / "probe.rpaenc")
        pack_decoded_record_workspace(stage, products)


def pack_decoded_record_workspace(stage, products):
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    symbols = boot["read_symbols"](stage / "record-stock.sym")
    wire = (products / "probe.compare").read_bytes()
    offset = (symbols["record_pointer_disk_stage"] - symbols["comparison_disk_stage"]
              + symbols["record_pointer_disk_bytes"])

    def unpack_stock(kind, base, start):
        target = int.from_bytes(wire[start:start + 2], "little")
        image, end = boot["unpack_stream_block"](wire, start + 2)
        capacity = symbols[f"stock_{kind}_pages"] * 256
        if target != symbols[base] or not image or len(image) + 2 > capacity:
            raise ValueError(f"{kind} does not match the linked Record workspace")
        return image, boot["checked_header"](image, capacity, 0), end

    _, workspace, offset = unpack_stock("rprwks", "local_record_tool_ram", offset)
    array, arrays, _ = unpack_stock("rprary", "local_record_array_ram", offset)
    if symbols["compile_record_phases"] != symbols["local_record_tool_ram"]:
        raise ValueError("Record entry must be at the start of its decoded workspace")
    checkout = stage / "decoded-record-workspace.asm"
    helper = experiment.parent.parent / "record-value-frames/readyos-record-workspace.asm"
    checkout.write_text(f'''!source "record-stock.sym"
workspace_sum = {workspace[-2]}
workspace_rolling = {workspace[-1]}
workspace_array_sum = {arrays[-2]}
workspace_array_rolling = {arrays[-1]}
workspace_array_bytes = {len(array)}
!source "{helper}"
''')
    gate_bin = checkout.with_suffix(".bin")
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
         "-o", gate_bin, checkout], cwd=stage, check=True)
    entry = symbols["record_parse_packet_ram"]
    worker = gate_bin.read_bytes()
    gate = bytearray()
    gate_capacity = symbols["stock_rprgat_pages"] * 256
    for target, block in ((symbols["compile_record_phases"], b"\x4c" + pack("<H", entry)),
                          (entry, worker)):
        gate.extend(pack("<H", target))
        start = len(gate)
        gate.extend(boot["pack_block"](block))
        if boot["unpack_stream_block"](gate, start) != (block, len(gate)):
            raise ValueError("Decoded Record checkout gate does not round trip")
    if len(gate) > gate_capacity:
        raise ValueError("Decoded Record checkout gate exceeds its REU extent")
    for name, packet in (("rprgat", gate.ljust(gate_capacity, b"\0")),
                         ("rprwks", workspace), ("rprary", arrays)):
        (products / f"probe.{name}").write_bytes(packet)


build["BUILD"]["pack_readyos"] = pack_readyos_release
profile = "--standalone-assembly-records" if args.standalone else "--readyos-assembly-records"
argv[1:] = [profile, str(output)]
build["main"]()
if args.public_ordinal_abi:
    from ordinal_public_emit_stock import build_ordinal_publish_stock
    from ordinal_public_link_stock import build_ordinal_coordinator
    from ordinal_signed_link_stock import build_ordinal_link_stock

    acme = environ.get("ACME", "acme")
    layout = output / "probe.sym"
    build_ordinal_link_stock(layout, output, acme)
    build_ordinal_publish_stock(layout, output, acme)
    build_ordinal_coordinator(layout, output, acme,
                              display_source=output / "ordinal-public-display.asm")
elif args.ordinal_link_stock:
    ordinal_path = experiment.parent.parent / "ordinal-types/ordinal_signed_link_stock.py"
    ordinal = run_path(str(ordinal_path))
    ordinal["build_ordinal_link_stock"](output / "probe.sym", output, environ.get("ACME", "acme"))
    if args.probe_stage:
        copytree(output / "ordinal-link", args.probe_stage / "ordinal-link", dirs_exist_ok=True)
        for name in ("probe.ordinal-link", "probe.ordinal-qualify", "probe.ordinal-entries"):
            copyfile(output / name, args.probe_stage / name)
