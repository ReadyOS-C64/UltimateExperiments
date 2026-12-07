"""Stage the ReadyOS callable Generate capsule on the checked Record channel."""

from os import environ
from pathlib import Path
from runpy import run_path
from struct import pack
from sys import argv

from ordinal_callable_archive_emit import SOURCE_LOAN, SOURCE_LOAN_BYTES, build_archived_callable_emit
from ordinal_callable_signed_emit import (
    FOOTER_ENTRY, GATE_SEED, SOURCE_SHADOW, STORE_ENTRY, assemble_source_loan,
    configure_signed_callable_emit, read_symbols,
)
from ordinal_parse_stock import edit, replace_once
from ordinal_private_emit_transport import READYOS_DRIVER_BYTES, verify_initializer_prologue
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


STOCK_RAM = 0xD000
STOCK_BYTES = 0x200
DRIVER_SEED = SOURCE_SHADOW


def build_checkout(stage, layout, acme="acme"):
    if not layout["hosted"]:
        raise ValueError("The ReadyOS callable checkout needs the signed hosted map")
    if not STOCK_RAM + STOCK_BYTES <= layout["ordinal_emit_suffix_ram"] < GATE_SEED:
        raise ValueError("The callable packet crosses the checked Emit suffix")
    if DRIVER_SEED != GATE_SEED + SOURCE_LOAN_BYTES:
        raise ValueError("The temporary driver seed overlaps the live callable worker")
    worker, entries, _, _ = build_archived_callable_emit(stage, layout, acme, private=True)
    start = layout["emit_pascal_end"]
    driver, _ = assemble_source_loan(
        stage, layout, start, SOURCE_LOAN, acme, pages=2,
        footer=entries[FOOTER_ENTRY + "_entry"], check_footer=False, only_status=True,
    )
    if len(driver) > READYOS_DRIVER_BYTES or start + READYOS_DRIVER_BYTES > layout["branch_mode"]:
        raise ValueError("The ReadyOS callable driver crosses Pascal branch rows")
    if "step_emit_bridge_base" in layout and start + len(driver) > layout["step_emit_bridge_base"]:
        raise ValueError("The ReadyOS callable driver crosses the step bridge")
    payload = worker.ljust(SOURCE_LOAN_BYTES, b"\0") + driver.ljust(READYOS_DRIVER_BYTES, b"\0")
    wire = pack("<H", GATE_SEED) + pack_block(payload)
    stock = checked_header(wire, STOCK_BYTES, 0)
    if unpack_stream_block(stock, 2) != (payload, len(wire)) or rolling_sum(stock) != (0, 0):
        raise ValueError("The ReadyOS callable packet changed during checked packing")
    return stock, entries, len(wire) + 2, len(worker), len(driver)


def build_native_emit_stock(stage, layout, acme="acme"):
    stock, entries, used, worker, driver = build_checkout(stage, layout, acme)
    for name, address in entries.items():
        if name != FOOTER_ENTRY + "_entry" and layout[name] != address:
            raise ValueError(f"ReadyOS callable Generate route {name} moved during linking")
    verify_initializer_prologue((stage / "app.raw.prg").read_bytes(), layout)
    (stage / "ordinal-private-emit-stock.bin").write_bytes(stock)
    print(f"ReadyOS callable Generate uses {used}/{len(stock)} checked bytes. "
          f"The worker and driver use {worker} and {driver} decoded bytes.", flush=True)
    return stock


def configure_checkout(stage):
    src = stage / "src"
    main = src / "main.asm"
    edit(main, "ordinal_emit_stock_pages = 1\n",
         "ordinal_emit_stock_pages = 2\nordinal_readyos_callable_emit = 1\n")
    edit(main, "ordinal_emit_stock_ram+$100 > ordinal_loop_ram",
         "ordinal_emit_stock_ram+ordinal_emit_stock_pages*$100 > ordinal_emit_suffix_ram")
    mount = src / "ordinal-private-emit-mount.asm"
    edit(mount, "#>(ordinal_emit_stock_ram+$100)", "#>(ordinal_emit_stock_ram+ordinal_emit_stock_pages*$100)")
    edit(mount, "    lda $d500,x\n", f"    lda ${DRIVER_SEED:04x},x\n")


def configure_gates(stage):
    layout = read_symbols(stage / "app.sym")
    if "ordinal_argument_kind_entry" in layout:
        return False
    _, entries, _, _, _ = build_checkout(stage, layout, environ.get("ACME", "acme"))
    gates = {name: address for name, address in entries.items()
             if name not in (STORE_ENTRY + "_entry", FOOTER_ENTRY + "_entry")}
    configure_signed_callable_emit(stage, gates)
    return True


def stage_emit_reader(stage, source):
    reader = source.read_text()
    reader = replace_once(reader, "#>(record_value_emit_stage+$100)",
                          "#>(record_value_emit_stage+ordinal_emit_stock_pages*$100)")
    for offset in ("fe", "ff"):
        reader = replace_once(reader, f"record_value_emit_stage+${offset}",
                              f"record_value_emit_stage+(ordinal_emit_stock_pages-1)*$100+${offset}")
    reader = replace_once(reader, "    lda record_value_emit_stage,x\n    sta ordinal_emit_stock_ram,x\n",
                          """    !for .page, 0, ordinal_emit_stock_pages-1 {
        lda record_value_emit_stage+$100*.page,x
        sta ordinal_emit_stock_ram+$100*.page,x
    }
""")
    path = stage / "readyos-callable-assignment-emit-read.asm"
    path.write_text(reader)
    return path


def readyos_record_run_path(path):
    namespace = run_path(path)
    name = Path(path).name
    if name == "ordinal_private_emit_transport.py":
        namespace["build_native_emit_stock"] = build_native_emit_stock
    if name == "ordinal_parse_stock.py":
        original = namespace["readyos_packet"]

        def parse_packet(stage, layout):
            if "ordinal_readyos_callable_parse" in layout:
                from ordinal_callable_readyos_parse_stock import readyos_packet

                return readyos_packet(stage, layout)
            return original(stage, layout)

        namespace["readyos_packet"] = parse_packet
    return namespace


def staged_run_path(path):
    namespace = run_path(path)
    if Path(path).name == "native_readyos.py":
        worker_builder = namespace["build_workers"].__globals__
        assemble_worker = worker_builder["assemble_worker"]

        def route_worker(stage, name, code, **kwargs):
            if name == "assignment-emit":
                reader = stage_emit_reader(stage, Path(path).with_name("readyos-assignment-emit-read.asm"))
                code = replace_once(code, '!source "readyos-assignment-emit-read.asm"\n',
                                    f'!source "{reader}"\n')
            return assemble_worker(stage, name, code, **kwargs)

        worker_builder.update(run_path=readyos_record_run_path, assemble_worker=route_worker)
    return namespace


def main():
    native_parse = "--native-callable-parse" in argv
    if native_parse:
        argv.remove("--native-callable-parse")
    public_headers = "--public-ordinal-headers" in argv
    if public_headers:
        argv.remove("--public-ordinal-headers")
        if not native_parse:
            raise SystemExit("Public ordinal headers require --native-callable-parse")
    refill = "--qualifier-refill" in argv
    if refill:
        argv.remove("--qualifier-refill")
        if not native_parse:
            raise SystemExit("The qualifier refill needs --native-callable-parse")
    if len(argv) < 2 or "--standalone" in argv or "--readyos-private-ordinals" not in argv:
        raise SystemExit("Use this wrapper with build_experiment.py --readyos-private-ordinals")
    builder = Path(argv.pop(1)).resolve()
    if builder.name != "build_experiment.py":
        raise ValueError("The ReadyOS checkout requires the signed aggregate builder")
    text = replace_once(builder.read_text(), "from runpy import run_path",
                        "from ordinal_callable_readyos_stock import staged_run_path as run_path")
    text = replace_once(
        text, "                configure_private_emit(stage, readyos, reu_page=emit_page)\n",
        """                configure_private_emit(stage, readyos, reu_page=emit_page)
                from ordinal_callable_readyos_stock import configure_checkout
                configure_checkout(stage)
""")
    if native_parse:
        text = replace_once(text, "                configure_checkout(stage)\n", f"""                configure_checkout(stage)
                from ordinal_callable_readyos_parse_stock import configure_parse
                configure_parse(stage, public_headers={public_headers!r})
""")
    if refill:
        native_configuration = f"                configure_parse(stage, public_headers={public_headers!r})\n"
        text = replace_once(text, native_configuration, native_configuration + """\
                from ordinal_callable_readyos_refill import configure_refill
                configure_refill(stage)
""")
        text = replace_once(text, "def assemble_readyos_handoff(stage, boot):\n",
                            """def assemble_readyos_handoff(stage, boot):
    from ordinal_callable_readyos_refill import prepare_refill
    prepare_refill(stage, output)
""")
    text = replace_once(text, "def assemble(stage, readyos):\n    assemble_base(stage, readyos)\n",
                        """def assemble(stage, readyos):
    assemble_base(stage, readyos)
    from ordinal_callable_readyos_stock import configure_gates
    if configure_gates(stage):
        assemble_base(stage, readyos)
""")
    argv[0] = str(builder)
    exec(compile(text, str(builder), "exec"), {"__file__": str(builder), "__name__": "__main__"})


if __name__ == "__main__":
    main()
