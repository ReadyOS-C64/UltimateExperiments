"""Build packed-frame prototypes on top of the combined release."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from runpy import run_path
from shutil import copyfile, copytree
import subprocess
import re
from struct import pack
from tempfile import TemporaryDirectory


DIRECTORY = Path(__file__).resolve().parent
PUBLIC_RECORD = DIRECTORY.parent / "public-record-abi"
BUILD = run_path(str(DIRECTORY.parent / "packed-local-arrays/build_probe.py"))


def assemble_schema_seed(stage, layout, source="schemaimage", *, output_symbols=None):
    symbol_file = "qualifier-layout.sym" if source == "qualifiedimage" else "app-schema.sym"
    (stage / symbol_file).write_bytes(layout)
    image = stage / f"{source}.bin"
    labels = ["-l", output_symbols] if output_symbols is not None else []
    subprocess.run(
        [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
         *labels, "-o", image, f"src/{source}.asm"],
        cwd=stage, check=True,
    )
    return image


def pack_standalone_stock(stage, output):
    layout = (stage / "app.sym").read_bytes()
    symbols = {
        name.decode("ascii"): int(value, 16)
        for name, value in re.findall(rb"\b(\w+)\s*=\s*\$(\w+)", layout)
    }
    boot = run_path(str(stage / "tools/pack_boot.py"))
    compiler_stock = bytearray()
    schema = {}
    if "boot_schema_seed" in symbols:
        schema["record_schema_seed"] = assemble_schema_seed(stage, layout).read_bytes()
    if "schema_qualifier_stock_pages" in symbols:
        schema["record_qualifier_seed"] = assemble_schema_seed(stage, layout, "qualifiedimage").read_bytes()
        schema["qualifier_cold"] = assemble_schema_seed(stage, layout, "qualifiedcold").read_bytes()
    if "record_public_ram" in symbols:
        for argument, source in (
            ("record_public_seed", "recordpublicseed"),
            ("record_extern_seed", "recordexternseed"),
            ("record_publisher_seed", "schemapublisher"),
            ("publisher_cold", "publishercold"),
        ):
            schema[argument] = assemble_schema_seed(stage, layout, source).read_bytes()
    if "record_implicit_ram" in symbols:
        schema["record_implicit_seed"] = assemble_schema_seed(stage, layout, "recordimplicitseed").read_bytes()
    if symbols["boot_manifest"] == symbols["end_boot_manifest"]:
        schema["detached_manifest"] = assemble_schema_seed(stage, layout, "bootmanifest").read_bytes()
    if "boot_indexed_run_stock" in symbols:
        schema["indexed_run_stock"] = (stage / "indexed-run.bin").read_bytes()
    if "indexed_parse_ram" in symbols:
        schema["indexed_parse_code"] = (stage / "indexed-parse.bin").read_bytes()
    signature_stock = None
    if "seed_signature_boot" in symbols:
        raw = assemble_schema_seed(stage, layout).read_bytes()
        target = symbols["schema_tool_ram"]
        wire = pack("<H", target) + boot["pack_block"](raw)
        stage_ram = symbols["schema_signature_stage"]
        if boot["check_in_place"](wire, stage_ram, target) != raw:
            raise ValueError("Record signature stock changes decoded bytes")
        pages = symbols["schema_loan_pages"]
        if "standalone_saved_results" in symbols:
            pages = symbols["saved_result_stock_pages"]
            parse_stage = symbols["saved_result_boot_ram"]
            emit_stage = symbols["saved_result_emit_boot_ram"]
            emit_limit = symbols.get("named_index_boot_ram", symbols["source_extension"])
            if target + len(raw) > stage_ram + len(wire) or parse_stage != stage_ram + pages * 256:
                raise ValueError("Saved-result packets overlap the signature decoder")
            for phase, destination, limit, capacity in (
                ("parse", parse_stage, emit_stage, symbols["saved_result_boot_bytes"]),
                ("emit", emit_stage, emit_limit, symbols["saved_result_emit_capacity"]),
            ):
                worker = (stage / f"saved-result-{phase}.bin").read_bytes()
                if destination & 255 or len(worker) > capacity or destination + len(worker) > limit:
                    raise ValueError(f"Saved-result {phase} crosses its staging or REU reservation")
                worker_wire = pack("<H", destination) + boot["pack_block"](worker)
                if boot["unpack_stream_block"](worker_wire, 2) != (worker, len(worker_wire)):
                    raise ValueError(f"Saved-result {phase} signature stock changes decoded bytes")
                wire += worker_wire
        if "standalone_named_index" in symbols:
            page = (stage / "named-index-page.bin").read_bytes()
            if len(page) != 256:
                raise ValueError("Indexed string stock must be one page")
            target = symbols["named_index_boot_ram"]
            if (target & 255 or target < stage_ram + pages * 256
                    or target + len(page) > symbols["source_extension"]):
                raise ValueError("Indexed string staging crosses its cold staging page")
            index_wire = pack("<H", target) + boot["pack_block"](page)
            if boot["unpack_stream_block"](index_wire, 2) != (page, len(index_wire)):
                raise ValueError("Indexed string stock changes decoded bytes")
            wire += index_wire
        signature_stock = boot["checked_header"](wire, pages * 256, 0)
    image = boot["pack_boot"](
        (stage / "app.raw.prg").read_bytes(),
        symbols,
        frame_arena_seed=(stage / "framearenaseed.bin").read_bytes(),
        frame_packed_seed=(stage / "framepackedseed.bin").read_bytes(),
        compiler_stock=compiler_stock,
        **schema,
    )
    output.mkdir(parents=True, exist_ok=True)
    (output / "probe.prg").write_bytes(image)
    (output / "probe.sym").write_bytes(layout)
    (output / "probe.record").write_bytes(compiler_stock)
    if "asm_raw_control_gate" in symbols:
        copyfile(stage / "asm-raw-control.bin", output / "probe.rpamct")
        copyfile(stage / "asm-raw-encoder.bin", output / "probe.rpaenc")
        copyfile(stage / "asm-raw-opcode.bin", output / "probe.rpaops")
    if signature_stock is not None:
        (output / "probe.link").write_bytes(signature_stock)
    print(f"Standalone image is {len(image):,} bytes with {len(compiler_stock):,} bytes of disk stock.")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("--readyos", action="store_true")
    cli.add_argument("--whole", action="store_true", help="include whole-string operations")
    cli.add_argument("--initializers", action="store_true",
                     help="include whole-string operations and literal declaration initializers")
    cli.add_argument("--borrow", action="store_true",
                     help="include initializers and invocation-scoped typed var arguments")
    cli.add_argument("--array-initializers", action="store_true",
                     help="also initialize packed local byte and word arrays")
    cli.add_argument("--array-assignment", action="store_true",
                     help="also compile whole-array assignment between packed locals")
    cli.add_argument("--mixed-array-assignment", action="store_true",
                     help="also copy between packed locals and module storage")
    cli.add_argument("--array-var", action="store_true",
                     help="also pass packed local byte and word arrays by var")
    cli.add_argument("--frame-element", action="store_true",
                     help="also pass packed local array elements as scalar var arguments")
    cli.add_argument("--string-character", action="store_true",
                     help="also pass packed local string characters as scalar var arguments")
    cli.add_argument("--string-element", action="store_true",
                     help="also pass module and borrowed string characters as scalar var arguments")
    cli.add_argument("--string-pointer", action="store_true",
                     help="also take stored byte pointers to module string characters")
    cli.add_argument("--nested-records", action="store_true",
                     help="also compile named nested records")
    cli.add_argument("--nested-frames", action="store_true",
                     help="also compile named nested records inside routines")
    cli.add_argument("--child-record-copy", action="store_true",
                     help="also copy whole selected child records")
    cli.add_argument("--child-record-address", action="store_true",
                     help="also take stored pointers to selected child records")
    cli.add_argument("--standalone-record-stock", action="store_true",
                     help="load the standalone record compiler from a checked disk companion")
    cli.add_argument("--private-record-parameters", action="store_true",
                     help="compile private Pascal routines with typed record-pointer parameters")
    cli.add_argument("--private-record-results", action="store_true",
                     help="also return typed record pointers from private Pascal functions")
    cli.add_argument("--record-result-selectors", action="store_true",
                     help="also select scalar fields directly on private record-pointer results")
    cli.add_argument("--public-record-exports", action="store_true",
                     help="publish interface record types in DLL objects")
    cli.add_argument("--public-record-reload", action="store_true",
                     help="validate and load DLLs with public record directories on ReadyOS")
    cli.add_argument("--qualified-record-types", action="store_true",
                     help="use loaded public record types in private declarations")
    cli.add_argument("--public-record-forwarding", action="store_true",
                     help="publish aliases and nested fields of loaded public record types")
    cli.add_argument("--record-signature-link", action="store_true",
                     help="load and link DLLs with public record-pointer signatures")
    cli.add_argument("--standalone-signed-records", action="store_true",
                     help="compile public record-pointer signatures and explicit extern calls on standalone")
    cli.add_argument("--record-signature-publish", action="store_true",
                     help="also compile Pascal DLLs with public record-pointer signatures on ReadyOS")
    cli.add_argument("--record-borrowed-projection", action="store_true",
                     help="also access scalar fields of public record-pointer parameters on ReadyOS")
    cli.add_argument("--record-signature-calls", action="store_true",
                     help="also lower explicit Pascal extern calls with public record-pointer arguments")
    cli.add_argument("--record-signature-results", action="store_true",
                     help="also forward or pass record-pointer results from explicit Pascal externs")
    cli.add_argument("--record-result-projection", action="store_true",
                     help="also read and write scalar fields on returned extern record pointers")
    cli.add_argument("--implicit-record-calls", action="store_true",
                     help="use signed record routines through qualified names or uses")
    cli.add_argument("--standalone-assembly-records", action="store_true",
                     help="publish native Assembly record-pointer signatures on standalone")
    cli.add_argument("--readyos-assembly-records", action="store_true",
                     help="publish native Assembly record-pointer signatures and calls on ReadyOS")
    cli.add_argument("--readyos-assembly-record-calls", action="store_true",
                     help="alias for --readyos-assembly-records")
    args = cli.parse_args()
    args.readyos_assembly_records |= args.readyos_assembly_record_calls
    args.readyos = args.readyos or args.readyos_assembly_records
    if args.standalone_record_stock and args.readyos:
        cli.error("--standalone-record-stock only applies to standalone")
    if args.standalone_signed_records and args.readyos:
        cli.error("--standalone-signed-records only applies to standalone")
    if args.standalone_assembly_records and args.readyos:
        cli.error("--standalone-assembly-records only applies to standalone")
    if args.public_record_reload and not args.readyos:
        cli.error("--public-record-reload requires --readyos")
    implicit_record_calls = (args.implicit_record_calls or args.standalone_assembly_records
                             or args.readyos_assembly_records)
    standalone_implicit = implicit_record_calls and not args.readyos
    standalone_signed = args.standalone_signed_records or standalone_implicit
    record_result_projection = args.record_result_projection or (implicit_record_calls and args.readyos)
    record_signature_results = args.record_signature_results or record_result_projection
    record_signature_calls = args.record_signature_calls or record_signature_results
    record_borrowed_projection = args.record_borrowed_projection or record_signature_calls
    record_signature_publish = args.record_signature_publish or record_borrowed_projection
    if record_signature_publish and not args.readyos:
        cli.error("record-pointer publication requires --readyos")
    record_signature_link = (args.record_signature_link or record_signature_publish
                             or standalone_signed)
    public_forwarding = args.public_record_forwarding or record_signature_link
    qualified_record_types = args.qualified_record_types or public_forwarding
    public_record_exports = args.public_record_exports or qualified_record_types
    hosted_export = args.readyos and public_record_exports
    hosted_reload = args.public_record_reload or hosted_export
    record_selectors = args.record_result_selectors or public_record_exports or hosted_reload
    private_results = args.private_record_results or record_selectors
    private_parameters = args.private_record_parameters or private_results
    standalone_stock = not args.readyos and (args.standalone_record_stock or private_parameters)
    builder = BUILD["build_combined"]
    flavor = "runtimepascal-readyos" if args.readyos else "runtimepascal"
    platform = "readyos" if args.readyos else "standalone"
    patches = [DIRECTORY / f"{platform}.patch"]
    child_address = args.child_record_address or private_parameters or standalone_stock
    child_copy = args.child_record_copy or child_address
    nested_frames = args.nested_frames or child_copy
    nested_records = args.nested_records or nested_frames
    string_pointer = args.string_pointer or nested_records
    string_element = args.string_element or string_pointer
    string_character = args.string_character or string_element
    frame_element = args.frame_element or string_character
    array_var = args.array_var or frame_element
    mixed_arrays = args.mixed_array_assignment or array_var
    array_assignment = args.array_assignment or mixed_arrays
    array_initializers = args.array_initializers or array_assignment
    borrow = args.borrow or array_initializers
    if args.whole or args.initializers or borrow:
        patches.append(DIRECTORY / f"whole-{platform}.patch")
    if args.initializers or borrow:
        patches.append(DIRECTORY / f"initializers-{platform}.patch")
    if borrow:
        patches.append(DIRECTORY / f"borrow-{platform}.patch")
    if array_initializers:
        patches.append(DIRECTORY.parent / "packed-local-arrays" / f"initializers-{platform}.patch")

    if array_assignment:
        patches.append(DIRECTORY.parent / "packed-local-arrays" / f"assignment-{platform}.patch")

    if mixed_arrays:
        patches.append(DIRECTORY.parent / "packed-local-arrays" / f"mixed-assignment-{platform}.patch")

    if array_var:
        patches.append(DIRECTORY.parent / "packed-local-arrays" / f"var-{platform}.patch")
    if frame_element:
        patches.append(DIRECTORY.parent / "packed-local-arrays" / f"element-{platform}.patch")
    if string_character:
        patches.append(DIRECTORY / f"character-{platform}.patch")
    if string_element:
        patches.append(DIRECTORY / f"string-element-{platform}.patch")
    if string_pointer:
        patches.append(DIRECTORY / f"string-pointer-{platform}.patch")
    if nested_records:
        patches.append(DIRECTORY / f"nested-records-{platform}.patch")
    if nested_frames:
        patches.append(DIRECTORY / f"nested-frames-{platform}.patch")
    if child_copy:
        patches.append(DIRECTORY / f"child-record-copy-{platform}.patch")
    if child_address:
        patches.append(DIRECTORY / f"child-record-address-{platform}.patch")
    if standalone_stock:
        patches.append(DIRECTORY / "standalone-record-stock.patch")
    if private_parameters:
        suffix = "-readyos" if args.readyos else ""
        patches.append(DIRECTORY / f"private-record-parameters{suffix}.patch")
        if private_results:
            patches.append(DIRECTORY / f"private-record-results{suffix}.patch")
        if record_selectors:
            patches.append(DIRECTORY / f"record-result-selectors{suffix}.patch")
        if hosted_reload:
            patches.append(PUBLIC_RECORD / "readyos-reload.patch")
        if hosted_export:
            patches.append(PUBLIC_RECORD / "readyos-publish.patch")
        elif public_record_exports:
            patches.append(PUBLIC_RECORD / "standalone.patch")
        if qualified_record_types:
            patches.append(PUBLIC_RECORD / f"{platform}-qualifier.patch")
        if public_forwarding:
            patches.append(PUBLIC_RECORD / f"{platform}-forwarding.patch")
        if record_signature_link:
            patches.append(PUBLIC_RECORD / f"{platform}-signature-link.patch")
        if record_signature_publish:
            patches.append(PUBLIC_RECORD / "readyos-signature-publish.patch")

    with TemporaryDirectory(prefix="rp-frame-string-probe-") as temporary:
        stage = Path(temporary) / "app"

        def stage_app(tree, products, name, features, *, seed=False, desktop=False):
            if name == flavor:
                copytree(tree, stage)

        builder.compile_app = stage_app
        builder.build(disk=False, base=builder.BASE)
        for patch in patches:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i", patch],
                           cwd=stage, check=True)
        if public_record_exports or hosted_reload:
            for filename in ("schema.asm", "annex.asm"):
                copyfile(PUBLIC_RECORD / filename, stage / "src" / filename)
        if public_record_exports:
            for filename in ("encode.asm", "encodeannex.asm"):
                copyfile(PUBLIC_RECORD / filename, stage / "src" / filename)
        if qualified_record_types:
            for filename in ("lookup.asm", "materialize.asm", "qualifiedimage.asm"):
                copyfile(PUBLIC_RECORD / filename, stage / "src" / filename)
        if public_forwarding:
            copyfile(PUBLIC_RECORD / "schemaowner.asm", stage / "src/schemaowner.asm")
        if record_signature_link:
            signature_tools = ("cachespan", "signaturekind", "signaturelayout",
                               "signaturevalidate", "signaturebind", "signaturehook")
            if not args.readyos:
                signature_tools += ("schematailloan", "signatureboot")
            for name in signature_tools:
                copyfile(PUBLIC_RECORD / (name + ".asm"), stage / "src" / (name + ".asm"))
        if record_signature_publish or standalone_signed:
            names = ("signaturefixup", "signatureheader", "signaturepublish")
            if record_signature_publish:
                names += ("recordpublicparse",)
            for name in names:
                copyfile(PUBLIC_RECORD / (name + ".asm"), stage / "src" / (name + ".asm"))
        if standalone_signed:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                            PUBLIC_RECORD / "standalone-signed-records.patch"],
                           cwd=stage, check=True)
        if record_borrowed_projection:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                            PUBLIC_RECORD / "readyos-borrowed-projection.patch"],
                           cwd=stage, check=True)
        if record_signature_calls:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                            PUBLIC_RECORD / "readyos-signature-calls.patch"],
                           cwd=stage, check=True)
        if record_signature_results:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                            PUBLIC_RECORD / "readyos-signature-results.patch"],
                           cwd=stage, check=True)
        if record_result_projection:
            subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                            PUBLIC_RECORD / "readyos-result-projection.patch"],
                           cwd=stage, check=True)
        if implicit_record_calls:
            for name in ("qualifiedsignature.asm", "qualifiedroots.asm", "recordlocaltransport.asm"):
                copyfile(PUBLIC_RECORD / name, stage / "src" / name)
            for feature in ("implicit-record-calls", "local-public-record-calls"):
                subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                                PUBLIC_RECORD / f"{platform}-{feature}.patch"],
                               cwd=stage, check=True)
        if args.standalone_assembly_records or args.readyos_assembly_records:
            copyfile(PUBLIC_RECORD / "asmreference-overlay.asm", stage / "src/asmreference-overlay.asm")
            features = [f"{platform}-assembly-records", "assembly-record-frame-helpers"]
            if args.standalone_assembly_records:
                features.append("standalone-assembly-record-calls")
            else:
                features.extend(("readyos-assembly-record-owners", "readyos-assembly-record-calls"))
            features.append(f"{platform}-assembly-record-addresses")
            if args.readyos_assembly_records:
                features.extend(("readyos-qualified-primary-buffer", "readyos-run-buffer-workers",
                                 "readyos-buffer-native-entry", "readyos-buffer-launcher-snapshot",
                                 "readyos-bankless-parse-retry", "readyos-bankless-qualifier-loan"))
            for feature in features:
                subprocess.run(["patch", "-f", "-F0", "-s", "-p1", "-i",
                                PUBLIC_RECORD / f"{feature}.patch"],
                               cwd=stage, check=True)
        BUILD["assemble"](stage, args.readyos)
        if args.readyos:
            seed = assemble_schema_seed(stage, (stage / "app.sym").read_bytes()) if hosted_reload else None
            publisher = None
            if hosted_export:
                publisher = stage / "schema-publisher.bin"
                subprocess.run(
                    [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
                     "-l", publisher.with_suffix(".sym"), "-o", publisher, "src/schemapublisher.asm"],
                    cwd=stage, check=True,
                )
            qualifier = None
            if qualified_record_types:
                qualifier = assemble_schema_seed(stage, (stage / "record-stock.sym").read_bytes(), "qualifiedimage")
            BUILD["pack_readyos"](stage, args.output.resolve(),
                                  record_schema_seed=seed, schema_publisher=publisher, schema_qualifier=qualifier)
        elif standalone_stock:
            pack_standalone_stock(stage, args.output.resolve())
        else:
            BUILD["pack"](stage, args.output.resolve(), reduced=False)


if __name__ == "__main__":
    main()
