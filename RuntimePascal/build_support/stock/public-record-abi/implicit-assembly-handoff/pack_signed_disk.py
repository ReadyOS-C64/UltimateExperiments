"""Install both signed native compiler profiles on one combined D81."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from runpy import run_path
from shutil import copyfile
from subprocess import run as run_command
from tempfile import TemporaryDirectory

from acceptance_vice import enter, run
from array_var_probe import install_sources
from assembly_record_frame_probe import reject_source
from borrowed_field_probe import FIELD_SOURCES, UNKNOWN, run_from_reu
from child_address_probe import CHILD_ADDRESS_SOURCES
from graph_stock_probe import graph_stock_file, install_stock
from probe import frame_companion, probe_disk, standalone_record_companion
from qualified_probe import build_sample
from readyos_vice import ROOT, disk_command, run_monitor, symbols_for


def verify(monitor, symbols):
    enter(monitor, symbols)
    for filename in (b"FIELDOWN.PAS", b"FIELDASM.PAS", b"FIELDUSE.PAS"):
        build_sample(monitor, symbols, filename)
    run(monitor, "1234")
    build_sample(monitor, symbols, b"WORDSET.PAS")
    run_from_reu(monitor, symbols, 2, "5678")
    reject_source(monitor, symbols, "unknown", UNKNOWN, ".loadref p^.unknown")
    run(monitor, "5678")
    for filename in (b"CHILDOWN.PAS", b"CHILDASM.PAS", b"CHILDUSE.PAS"):
        build_sample(monitor, symbols, filename)
    run(monitor, "1234")
    build_sample(monitor, symbols, b"CHILDPRE.PAS")
    run_from_reu(monitor, symbols, 5, "6940")
    build_sample(monitor, symbols, b"LOCALCH.PAS")
    run(monitor, "6319")


def install_record_refill(folder, disk, products, layout):
    raw = (products / "probe.nested").read_bytes()
    page_size = 256
    first_parameter = layout["record_copy_packet_pages"]
    # The qualifier follows the parameter pages. The refill starts again
    # at the selector and includes the implicit pages and frame arguments.
    selector = first_parameter + layout["record_parameter_main_pages"] + 1
    packed = selector + 1 + layout["record_implicit_pages"] + 1
    if len(raw) != (packed + layout["nested_record_pages"]) * page_size:
        raise ValueError("Bankless Record refill has an unexpected source packet size")
    refill = (raw[first_parameter * page_size:(first_parameter + 1) * page_size]
              + raw[selector * page_size:(packed + layout["record_implicit_pages"]) * page_size])
    companion = Path(folder) / "rpnstw"
    companion.write_bytes(refill)
    disk_command(disk, "-write", companion, "rpnstw,s")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("standalone", type=Path)
    cli.add_argument("readyos", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--verify", action="store_true", help="boot each profile and exercise field replacement")
    cli.add_argument("--fixed-array-run-stock", action="store_true", help="include the fixed-array Run companion files")
    cli.add_argument("--record-aggregate-stock", action="store_true",
                     help="include the checked aggregate Record Run companion files")
    cli.add_argument("--ordinal-link-stock", action="store_true",
                     help="include the checked ordinal Link and qualifier companions")
    cli.add_argument("--macro-library", action="append", default=[], metavar="NAME=FILE",
                     help="stage an Assembly macro source library when the REU archive boots")
    args = cli.parse_args()
    standalone = symbols_for(args.standalone / "probe.prg")
    readyos = symbols_for(args.readyos / "probe.prg")
    cache_profiles = tuple(host for host, layout in (("standalone", standalone), ("readyos", readyos))
                           if "stock_cache_bank" in layout)
    ordinal_archives = tuple(host + "_ordinal" for host, layout in (("standalone", standalone), ("readyos", readyos))
                             if "ordinal_archive_profile" in layout)
    if ordinal_archives and (len(ordinal_archives) != 2 or len(cache_profiles) != 2):
        cli.error("ordinal stock requires a boot-admitted archive on both hosts")
    public_ordinals = "stock_rpolnk_page" in standalone
    ordinal_syntax = "stock_rposyn_page" in standalone
    record_selectors = "stock_rprsel_page" in standalone
    if any((name in standalone) != (name in readyos)
           for name in ("stock_rpolnk_page", "stock_rposyn_page", "stock_rprsel_page")):
        cli.error("both builds must agree on the supplemental stock profiles")
    if bool(ordinal_archives) != (public_ordinals or ordinal_syntax or record_selectors):
        cli.error("the supplemental stock profile is missing its host archive")
    named_ordinals = "stock_rpoqln_page" in standalone
    ordinal_var = "ordinal_var_stock" in standalone
    var_symbols = ("ordinal_var_stock", "stock_rpovar_page", "stock_rpovar_capacity")
    if any((symbol in layout) != ordinal_var for layout in (standalone, readyos)
           for symbol in var_symbols) or (ordinal_var and not named_ordinals):
        cli.error("both named ordinal builds must agree on private checked references")
    ordinal_steps = "ordinal_step_stock" in standalone
    step_symbols = ("ordinal_step_stock", "stock_rpostp_page", "stock_rpostp_capacity")
    if any((symbol in layout) != ordinal_steps for layout in (standalone, readyos)
           for symbol in step_symbols) or (ordinal_steps and not named_ordinals):
        cli.error("both named ordinal builds must agree on the checked step stock")
    ordinal_arrays = "stock_rpoarr_page" in standalone
    array_symbols = ("stock_rpoarr_page", "stock_rpoarr_capacity", "ordinal_array_domains")
    if any((symbol in layout) != ordinal_arrays for layout in (standalone, readyos)
           for symbol in array_symbols) or (ordinal_arrays and not named_ordinals):
        cli.error("both named ordinal builds must agree on the boot-admitted array domains")
    if bool(standalone.get("ordinal_array_nominal")) != bool(readyos.get("ordinal_array_nominal")):
        cli.error("both builds must agree on private enum-indexed arrays")
    named_stock = ("stock_rpoqln_page", "stock_rpopar_page", "ordinal_public_parse_extension_enabled")
    if any((symbol in layout) != named_ordinals
           for layout in (standalone, readyos) for symbol in named_stock) or (named_ordinals and not public_ordinals):
        cli.error("both builds must agree on the boot-admitted named ordinal qualifier and Parse extension")
    if any(("ordinal_loop_shared_scope" in layout) != (named_ordinals and ordinal_syntax)
           for layout in (standalone, readyos)):
        cli.error("both builds must agree on the shared ordinal compiler scope")
    ordinal_gateway = "stock_rpordg_page" in readyos
    if ordinal_gateway and not public_ordinals:
        cli.error("the immutable ReadyOS ordinal gateway needs a boot-admitted archive")
    if args.macro_library and not cache_profiles:
        cli.error("--macro-library requires a boot-time stock cache")
    if "readyos_token" in standalone or "readyos_token" not in readyos:
        cli.error("expected standalone products followed by ReadyOS products")
    if any("asm_field_worker_ram" not in layout for layout in (standalone, readyos)):
        cli.error("both builds require --graph-stock --graph-qualify")
    indexed_run = "provider_array_indexed" in standalone
    if indexed_run != ("provider_array_indexed" in readyos):
        cli.error("both builds must agree on --indexed-run-checkout")
    if ("indexed_native_binding" in standalone) != ("indexed_native_binding" in readyos):
        cli.error("both builds must agree on --indexed-native-binding")
    standalone_stock = graph_stock_file(standalone)
    if standalone_stock == graph_stock_file(readyos):
        cli.error("both graph packets need distinct supported disk filenames")
    values = "asm_value_worker_ram" in standalone
    if values != ("asm_value_worker_ram" in readyos):
        cli.error("both builds must agree on Assembly Record value forwarding")
    if ("provider_snapshot_index" in standalone) != ("provider_snapshot_index" in readyos):
        cli.error("both builds must agree on the captured Record snapshot import")
    if ("public_record_result_abi" in standalone) != ("public_record_result_abi" in readyos):
        cli.error("both builds must agree on the Record result ABI")
    string_loan = "string_value_checkout_ram" in standalone
    if string_loan != ("string_value_checkout_ram" in readyos):
        cli.error("both builds must agree on the string value Run loan")
    if string_loan:
        for name in ("object_string_value", "provider_string_value"):
            if name not in standalone or standalone[name] != readyos.get(name):
                cli.error(f"both string value builds must agree on {name}")
    record_run = "record_aggregate_run_loan" in standalone
    if record_run != ("record_aggregate_run_loan" in readyos):
        cli.error("both builds must agree on the aggregate Record Run loan")
    if args.record_aggregate_stock and not record_run:
        cli.error("--record-aggregate-stock requires linked Record Run loaders")
    with probe_disk(args.readyos, True, frame_companion(readyos)) as (folder, disk):
        if "readyos_bankless_named_index" in readyos:
            tools = Path(__file__).resolve().parents[2] / "named-string-constants"
            stock = run_path(str(tools / "bankless_index_stock.py"))
            reu, payload = stock["abi_recovery_page"](args.readyos / "probe.prg", readyos)
            if reu != readyos["bankless_index_reu"]:
                raise ValueError("Bankless named-index stock and ABI companion overlap different pages")
            recovery = Path(folder) / "rpnabi"
            recovery.write_bytes(payload)
            disk_command(disk, "-write", recovery, "rpnabi,s")
        disk_command(disk, "-delete", "rpstand,p")
        disk_command(disk, "-write", args.standalone / "probe.prg", "rpstand")
        disk_command(disk, "-write", args.standalone / "probe.record", standalone_record_companion(standalone))
        disk_command(disk, "-write", args.standalone / "probe.link", "rpslink,s")
        if "catalog_native_link_ram" in standalone:
            disk_command(disk, "-write", args.standalone / "probe.catalog", "rpcats,s")
        if "catalog_native_link_ram" in readyos:
            disk_command(disk, "-write", args.readyos / "probe.catalog", "rpcath,s")
        if "macro_worker_ram" in readyos:
            recovery = run_path(str(Path(__file__).with_name("readyos_macro_stock.py")))
            stock = args.readyos / "probe.macro-stock"
            if stock.read_bytes() != recovery["build_packet"](args.readyos / "probe.prg", readyos):
                raise ValueError("Macro recovery stock differs from the final ReadyOS bootstrap")
            disk_command(disk, "-write", stock, "rpmacr,s")
            if "macro_graph_spill" not in readyos:
                disk_command(disk, "-write", args.readyos / "probe.macro-worker", "rpmacw,s")
        if "indexed_parse_mount" in readyos:
            filename = "probe.index-parse-file" if "decoded_parse_stage" in readyos else "probe.index-parse"
            disk_command(disk, "-write", args.readyos / filename, "rpparh,s")
        if "native_record_values" in readyos:
            disk_command(disk, "-write", args.readyos / "probe.record-value", "rpvalh,s")
            disk_command(disk, "-write", args.readyos / "probe.record-value-emit", "rpvaleh,s")
        if "ordinal_readyos_callable_refill" in readyos:
            refill = args.readyos / "probe.ordinal-callable-refill"
            if refill.stat().st_size != 3 * 256:
                raise ValueError("ReadyOS callable refill needs three checked pages")
            disk_command(disk, "-write", refill, "rpclh,s")
            if "ordinal_callable_parse_reu_page" in standalone:
                install_sources(folder, disk, {
                    name: (ROOT / "examples" / f"{name}.pas").read_text()
                    for name in ("ordown", "ordcall", "ordlocal")
                })
        disk_command(disk, "-write", args.standalone / "graph-stock.bin", standalone_stock)
        install_stock(folder, disk, (args.readyos / "graph-stock.bin").read_bytes(), readyos)
        disk_command(disk, "-write", args.readyos / "native-qualifier.bin", "rpsign,s")
        if values:
            disk_command(disk, "-write", args.standalone / "asm-value-stock.bin", "rpavs,s")
            disk_command(disk, "-write", args.readyos / "asm-value-stock.bin", "rpavh,s")
        if string_loan:
            disk_command(disk, "-write", args.standalone / "probe.indexed-string", "rpinds,s")
            disk_command(disk, "-write", args.readyos / "probe.indexed-string", "rpindh,s")
        elif indexed_run:
            if "indexed_boot_mount" not in standalone:
                disk_command(disk, "-write", args.standalone / "probe.index", "rpinds,s")
            disk_command(disk, "-write", args.readyos / "probe.index", "rpindh,s")
        array_run = "native_fixed_array_admission" in standalone
        if array_run != ("native_fixed_array_admission" in readyos):
            cli.error("both builds must agree on fixed-array admission")
        if array_run or args.fixed_array_run_stock:
            for products, worker, checkout in (
                (args.standalone, "RPARRS", "rparcs,s"),
                (args.readyos, "RPARRH", "rparch,s"),
            ):
                stock = products / "array-run"
                local_name = Path(folder) / worker.lower()
                copyfile(stock / worker, local_name)
                disk_command(disk, "-write", local_name, worker.lower() + ",s")
                if not array_run:
                    disk_command(disk, "-write", stock / "fixed-array-run-checkout.bin", checkout)
        if record_run:
            stock = run_path(str(Path(__file__).resolve().parent.parent / "aggregate_run_stock.py"))
            for host, products in (("standalone", args.standalone), ("readyos", args.readyos)):
                for filename, name in (("record-index-stock.bin", stock["PACKET_NAMES"][host]),
                                       ("record-run-loader-seed.bin", stock["SEED_NAMES"][host])):
                    disk_command(disk, "-write", products / "record-run" / filename, name + ",s")
            schema_stock = run_path(str(Path(__file__).resolve().parent.parent / "aggregate_schema_stock.py"))
            disk_command(disk, "-write", args.readyos / "probe.aggregate-schema", schema_stock["DISK_NAME"] + ",s")
        if args.ordinal_link_stock:
            ordinal_path = Path(__file__).resolve().parents[2] / "ordinal-types/ordinal_signed_link_stock.py"
            names = run_path(str(ordinal_path))["RECORD_NAMES"]
            for host, products in (("standalone", args.standalone), ("readyos", args.readyos)):
                for phase, filename in names[host].items():
                    disk_command(disk, "-write", products / f"probe.ordinal-{phase}", filename + ",s")
        install_sources(folder, disk, FIELD_SOURCES | CHILD_ADDRESS_SOURCES)
        if all("named_string_worker_ram" in layout for layout in (standalone, readyos)):
            install_sources(folder, disk, {
                name: (ROOT / "examples" / f"{name}.pas").read_text()
                for name in ("txtconst", "txtcall", "txtinit", "initcall")
            })
        if "standalone_named_index" in standalone:
            install_sources(folder, disk, {
                name: (ROOT / "examples" / f"{name}.pas").read_text()
                for name in ("txtindex", "idxcall")
            })
        if "indexed_emit_ram" in standalone:
            install_sources(folder, disk, {
                name: (ROOT / "examples" / f"{name}.pas").read_text()
                for name in ("indexlib", "indexuse", "indexv2", "ixread", "asmindex", "ixuse")
            })
        if any("indexed_pointer_results" in layout for layout in (standalone, readyos)):
            install_sources(folder, disk, {"callidx": (ROOT / "examples" / "callidx.pas").read_text()})
        if "readyos_case_ranges" in readyos or "standalone_case_ranges" in standalone:
            install_sources(folder, disk, {
                name: (ROOT / "examples" / f"{name}.pas").read_text() for name in ("caserng", "rnguse")
            })
        if "standalone_saved_results" in standalone or "readyos_saved_results" in readyos:
            samples = ("saveres", "savruse", "resptr", "respuse")
            if any("parse_saved_pointer_equation" in layout for layout in (standalone, readyos)):
                samples += ("resops",)
            if any("parse_saved_record_field" in layout for layout in (standalone, readyos)):
                samples += ("recops", "recopuse")
            if any("match_saved_pointer_value" in layout for layout in (standalone, readyos)):
                samples += ("recval", "recpcopy")
            if any("parse_retained_scalar_argument" in layout for layout in (standalone, readyos)):
                samples += ("passloc", "passext", "ptrtake", "recpass", "rectake")
            if any("borrowed_record_comparison" in layout for layout in (standalone, readyos)):
                samples += ("receq", "recquse", "recqtwin")
            if any("parse_published_record_result_value" in layout for layout in (standalone, readyos)):
                samples += ("recqcall", "recqnilp")
            if any("ordinal_width_hint" in layout for layout in (standalone, readyos)):
                samples += ("ordlib", "orduse", "ordlib2")
            if any("infer_case_selector_width" in layout for layout in (standalone, readyos)):
                samples += ("ordswch",)
            install_sources(folder, disk, {
                name: (ROOT / "examples" / f"{name}.pas").read_text()
                for name in samples
            })
        if "bankless_record_seed_stage" in readyos:
            install_record_refill(folder, disk, args.readyos, readyos)
        if cache_profiles:
            from stock_cache import archive_disk, assemble_loader, macro_inputs

            if "readyos" in cache_profiles:
                cache_profiles += ("readyos_assembly",)

            try:
                macros = (macro_inputs(args.macro_library) if args.macro_library
                          else {"SAMPLE.MAC": ROOT / "examples/sample.mac"})
                products = {"standalone": args.standalone, "readyos": args.readyos}
                archives = tuple(archive_disk(disk, Path(folder), cache_profiles + ordinal_archives, macro_files=macros,
                                              decoded_products=products, named_ordinals=named_ordinals,
                                              ordinal_gateway=ordinal_gateway, public_ordinals=public_ordinals,
                                              ordinal_syntax=ordinal_syntax, record_selectors=record_selectors,
                                              ordinal_arrays=ordinal_arrays, ordinal_steps=ordinal_steps, ordinal_var=ordinal_var))
            except ValueError as error:
                cli.error(str(error))
            for archive in archives:
                disk_command(disk, "-write", archive, archive.name + ",s")
            loader = Path(folder) / "rpstage.prg"
            record_stock = (args.readyos / "probe.record-value").read_bytes() if "readyos" in cache_profiles else None
            nested_stock = (args.readyos / "probe.nested").read_bytes() if "readyos" in cache_profiles else None
            assemble_loader(ROOT / "src/stockarchive-loader.asm", loader,
                            record_stock=record_stock, nested_stock=nested_stock,
                            ordinal_archives=public_ordinals, named_ordinals=named_ordinals,
                            ordinal_gateway=ordinal_gateway, ordinal_syntax=ordinal_syntax,
                            record_selectors=record_selectors, ordinal_arrays=ordinal_arrays, ordinal_steps=ordinal_steps, ordinal_var=ordinal_var)
            disk_command(disk, "-write", loader, "rpstage,p")
        if args.verify:
            standard = environ.get("RP_TEST_STANDARD", "pal")
            standalone_memory = 256 if "standalone" in cache_profiles else 128
            hosted_memory = 256 if "readyos" in cache_profiles else 128
            with TemporaryDirectory(prefix="rp-signed-disk-verify-") as temporary:
                check = Path(temporary) / "verify.d81"
                for label, layout, memory in (("standalone", standalone, standalone_memory),
                                               ("ReadyOS", readyos, hosted_memory),
                                               ("ReadyOS", readyos, 1024)):
                    copyfile(disk, check)
                    verify.__name__ = f"verify_signed_disk_{standard}_{memory}"
                    run_monitor(check, None, layout, verify, reu_kib=memory, vice_args=(f"-{standard}",))
                    print(f"{label} at {memory} KiB ran field replacement, Build rollback, and prepared child addresses",
                          flush=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        copyfile(disk, args.output)
        print(args.output)


if __name__ == "__main__":
    main()
