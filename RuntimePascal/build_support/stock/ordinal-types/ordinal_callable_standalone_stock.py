"""Opt-in standalone Generate checkout for the archived scalar callable stage."""

from dataclasses import dataclass
from os import environ
from pathlib import Path
from runpy import run_path
from struct import pack
from sys import argv

from ordinal_callable_archive_emit import SOURCE_LOAN, SOURCE_LOAN_BYTES, build_archived_callable_emit
from ordinal_callable_signed_emit import (
    FOOTER_ENTRY, GATE_SEED, STORE_ENTRY, assemble_source_loan, configure_signed_callable_emit, read_symbols,
)
from ordinal_parse_stock import REU_PAGE, replace_once
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


@dataclass(frozen=True)
class Checkout:
    driver_address: int
    driver: bytes
    worker: bytes
    entries: dict
    packet: bytes
    used: int


def build_checkout(stage, layout, acme="acme"):
    """Use the private standalone cold mapper and both existing packet pages."""
    if layout["hosted"] or layout["ordinal_emit_stock_pages"] * 256 != SOURCE_LOAN_BYTES:
        raise ValueError("Standalone callable Generate requires the private two-page cold mapper")
    if layout["saved_result_parse_bank"] != 1:
        raise ValueError("Standalone callable Generate requires the signed saved-result banking layout")
    start = layout["ordinal_emit_stock_reu_page"] * 256
    end = start + SOURCE_LOAN_BYTES
    parse_start = layout.get("ordinal_callable_parse_reu_page", REU_PAGE) * 256
    parse_end = parse_start + layout["ordinal_parse_stock_pages"] * 256
    saved = layout["saved_result_parse_reu"]
    saved_end = saved + layout["saved_result_boot_bytes"]
    indexed = layout["indexed_boot_stock_reu"]
    if not (start < end <= saved < saved_end <= indexed
            and (parse_end <= start or saved_end <= parse_start < parse_end <= indexed)):
        raise ValueError("Callable Generate overlaps Parse, saved-result or indexed compiler stock")
    worker, entries, _, _ = build_archived_callable_emit(stage, layout, acme, private=True)
    if entries[STORE_ENTRY + "_entry"] != SOURCE_LOAN:
        raise ValueError("The guarded assignment moved away from its existing Generate entry")
    driver_address = layout["emit_pascal_end"]
    driver, _ = assemble_source_loan(
        stage, layout, driver_address, SOURCE_LOAN, acme, pages=SOURCE_LOAN_BYTES // 256,
        footer=entries[FOOTER_ENTRY + "_entry"],
        only_status="ordinal_loop_shared_scope" in layout or "ordinal_step_stock" in layout,
    )
    if driver_address + len(driver) > min(layout["branch_mode"], layout["schema_select_hook"]):
        raise ValueError("The callable source-loan driver crosses live Generate dispatch or branch rows")
    if "step_emit_bridge_base" in layout and driver_address + len(driver) > layout["step_emit_bridge_base"]:
        raise ValueError("The standalone callable driver crosses the step bridge")
    wire = pack("<H", driver_address) + pack_block(driver) + pack("<H", GATE_SEED) + pack_block(worker)
    packet = checked_header(wire, SOURCE_LOAN_BYTES, 0)
    decoded_driver, next_block = unpack_stream_block(packet, 2)
    decoded_worker, end = unpack_stream_block(packet, next_block + 2)
    target = int.from_bytes(packet[next_block:next_block + 2], "little")
    if (decoded_driver, decoded_worker, target, end) != (driver, worker, GATE_SEED, len(wire)):
        raise ValueError("Standalone callable Generate changes during checked packing")
    if rolling_sum(packet) != (0, 0):
        raise ValueError("Standalone callable Generate has an invalid packet checksum")
    return Checkout(driver_address, driver, worker, entries, packet, len(wire) + 2)


def install_standalone_gates(stage):
    """Patch the staged Generate call sites on the first standalone assembly pass."""
    layout = read_symbols(stage / "app.sym")
    if "ordinal_argument_kind_entry" in layout:
        return False
    checkout = build_checkout(stage, layout, environ.get("ACME", "acme"))
    gates = {name: address for name, address in checkout.entries.items()
             if name not in (STORE_ENTRY + "_entry", FOOTER_ENTRY + "_entry")}
    configure_signed_callable_emit(stage, gates)
    return True


def replace_packet(stage, layout, original):
    """Replace only the packed private worker in an already validated companion."""
    checkout = build_checkout(stage, layout, environ.get("ACME", "acme"))
    for name, address in checkout.entries.items():
        if name != FOOTER_ENTRY + "_entry" and layout[name] != address:
            raise ValueError(f"Callable Generate gate {name} moved during final linking")
    path = stage / "ordinal-private-emit-stock.bin"
    slot_end = len(original) - (layout["record_arena_stock_pages"] + 1) * 256
    slot_start = slot_end - len(checkout.packet)
    if slot_start < 0 or original[slot_start:slot_end] != path.read_bytes():
        raise ValueError("The standalone callable packet does not match its private cold-mapped slot")
    path.write_bytes(checkout.packet)
    print(f"Callable ordinal Generate uses {checkout.used}/{len(checkout.packet)} checked bytes. "
          f"The source-loan driver uses {len(checkout.driver)} bytes.", flush=True)
    return original[:slot_start] + checkout.packet + original[slot_end:]


def pack_native_parse_and_emit(stage, layout, compiler_stock):
    from ordinal_callable_standalone_parse_stock import build_parse_stock

    acme = environ.get("ACME", "acme")
    parse = build_parse_stock(stage, layout, acme)
    checkout = build_checkout(stage, layout, acme)
    for name, address in checkout.entries.items():
        if name != FOOTER_ENTRY + "_entry" and layout[name] != address:
            raise ValueError(f"Callable Generate gate {name} moved during final linking")
    (stage / "ordinal-private-emit-stock.bin").write_bytes(checkout.packet)
    tail = (layout["record_arena_stock_pages"] + 1) * 256
    return compiler_stock[:-tail] + parse + checkout.packet + compiler_stock[-tail:]


def staged_standalone_run_path(path):
    namespace = run_path(path)
    if Path(path).name == "ordinal_parse_stock.py":
        original = namespace["standalone_packet"]

        def standalone_packet(stage, layout, compiler_stock):
            if "ordinal_callable_parse_reu_page" in layout:
                return pack_native_parse_and_emit(stage, layout, compiler_stock)
            return replace_packet(stage, layout, original(stage, layout, compiler_stock))

        namespace["standalone_packet"] = standalone_packet
    return namespace


def staged_run_path(path):
    namespace = run_path(path)
    if Path(path).name == "native_standalone.py":
        namespace["build_workers"].__globals__["run_path"] = staged_standalone_run_path
    return namespace


def main():
    """Wrap the signed standalone builder without modifying the release sources."""
    native_parse = "--native-callable-parse" in argv
    if native_parse:
        argv.remove("--native-callable-parse")
    public_headers = "--public-ordinal-headers" in argv
    if public_headers:
        argv.remove("--public-ordinal-headers")
        if not native_parse:
            raise SystemExit("Public ordinal headers require --native-callable-parse")
    if len(argv) < 2 or "--standalone" not in argv or "--standalone-private-ordinals" not in argv:
        raise SystemExit("Use this wrapper with build_experiment.py --standalone --standalone-private-ordinals")
    builder = Path(argv.pop(1)).resolve()
    if builder.name != "build_experiment.py":
        raise ValueError("The staged checkout requires the signed aggregate builder")
    text = replace_once(builder.read_text(), "from runpy import run_path",
                        "from ordinal_callable_standalone_stock import staged_run_path as run_path")
    text = replace_once(text, "def assemble(stage, readyos):\n    assemble_base(stage, readyos)\n",
                        """def assemble(stage, readyos):
    assemble_base(stage, readyos)
    from ordinal_callable_standalone_stock import install_standalone_gates
    if install_standalone_gates(stage):
        assemble_base(stage, readyos)
""")
    if native_parse:
        text = replace_once(
            text, "                configure_private_emit(stage, readyos, reu_page=emit_page)\n",
            f"""                configure_private_emit(stage, readyos, reu_page=emit_page)
                from ordinal_callable_standalone_parse_stock import configure_stock
                configure_stock(stage, public_headers={public_headers!r})
""")
    argv[0] = str(builder)
    exec(compile(text, str(builder), "exec"), {"__file__": str(builder), "__name__": "__main__"})


if __name__ == "__main__":
    main()
