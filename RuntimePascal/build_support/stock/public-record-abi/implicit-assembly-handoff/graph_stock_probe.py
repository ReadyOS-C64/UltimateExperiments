"""Exercise checked native graph stock, its memory loan, and failed Build recovery."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from re import search
from shutil import copyfile
from socket import create_connection, socket

from acceptance_vice import enter, release, run
from array_var_probe import install_sources
from assembly_record_addresses_probe import qualified_buffer_pressure, qualified_pressure_sources
from discovery_probe import once, provider, root, source, variants, wait_pc
from pack_boot import checked_header
from probe import frame_companion, probe_disk, standalone_record_companion
from qualified_probe import build_sample
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


STATE = source("OwnState", "    ldy #1\n    lda @Count\n    ldx @Count,y\n",
               declarations="var Count: word = $1234;\n")
BROKEN = STATE.replace("    ldy #1", "    .word &Unknown\n    ldy #1")
BROKEN_MACRO = STATE.replace("    ldy #1", """    .mcall BadData
    .macro BadData
        .word &Unknown
    .endmacro
    ldy #1""")
LIBRARY = '''.macro Relay 1
    .call \\1, nil
.endmacro
'''
SOURCES = variants | {
    "library": (source("Lib", "    .mlib scan.mac\n    .mcall Relay, RecRoot.Again\n"), b"\x08"),
    "state": (STATE, b""),
}
ORIGINAL_SITES = {"qualified": "next:", "used": ".call Again", "prepared": ".callprep RecRoot.Again"}


def loan(monitor, symbols, start, end):
    return monitor.memory(symbols[start], symbols[end] - symbols[start])


def graph_loan(monitor, symbols):
    end = "asm_graph_packet_end" if "asm_graph_packet_end" in symbols else "asm_graph_end"
    return loan(monitor, symbols, "asm_graph_ram", end)


def verify_graph(monitor, symbols, name, expected):
    filename = name.upper().encode() + b".PAS"
    disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
    start = symbols["asm_graph_checkout"]
    end = symbols["macro_graph_finalize"]
    once(monitor, start)
    once(monitor, end)
    monitor.keyboard(b"\x85")
    wait_pc(monitor, start)
    previous = graph_loan(monitor, symbols)
    monitor.resume()
    wait_pc(monitor, end)
    count = monitor.memory(symbols["asm_external_gate_count"])[0]
    expected_limit = symbols["max_modules"] * symbols["max_exports"]
    assert count <= expected_limit
    actual = monitor.memory(symbols["asm_external_gates"], count) if count else b""
    assert actual == expected, (name, list(actual), list(expected))
    sites = []
    if count:
        low = monitor.memory(symbols["asm_external_site_low"], count)
        high = monitor.memory(symbols["asm_external_site_high"], count)
        sites = [lo + 256 * hi for lo, hi in zip(low, high)]
        if name in ORIGINAL_SITES:
            assert sites == [SOURCES[name][0].index(ORIGINAL_SITES[name])], (name, sites)
        else:
            lower = symbols["asm_macro_text"] - symbols["source"]
            upper = lower + symbols["asm_macro_text_bytes"]
            assert all(lower <= site < upper for site in sites), (name, sites)
            assert sites == sorted(set(sites)), (name, sites)
    assert graph_loan(monitor, symbols) == previous, name
    monitor.resume()
    if expected:
        monitor.wait_state(symbols["last_error"], b"\x02")
        monitor.wait_for("ERROR $02")
    else:
        monitor.wait_for("PUBLISHED")
        release(monitor, symbols)
        run(monitor, "1234")
    gates = ", ".join(f"${gate:02x} at ${site:04x}" for gate, site in zip(actual, sites))
    print(f"{name} discovered [{gates}] and returned the Layout loan", flush=True)


def verify_rejection(monitor, symbols, label, error, previous_result="1234"):
    checksums = monitor.memory(symbols["module_sum"], 2 * symbols["max_modules"])
    prepass = symbols["transfer_macro_workspace"]
    checkout = symbols["asm_graph_checkout"]
    abort = symbols["abort_emit"]
    control = symbols["asm_macro_control_ram"]
    size = symbols["asm_macro_control_loan"]
    for address in (prepass, checkout, abort):
        once(monitor, address)
    monitor.keyboard(b"\x85")
    # Parse and Emit can execute different instructions at the same address.
    for _ in range(symbols["max_bodies"] + 1):
        wait_pc(monitor, prepass)
        if monitor.memory(symbols["active_overlay"]) == bytes([symbols["phase_emit"]]):
            break
        once(monitor, prepass)
        monitor.resume()
    else:
        raise AssertionError("Macro Control loan was never reached in Emit")
    control_before = monitor.memory(control, size)
    monitor.resume()
    wait_pc(monitor, checkout)
    layout_before = graph_loan(monitor, symbols)
    monitor.resume()
    wait_pc(monitor, abort)
    restored = monitor.memory(control, size)
    difference = next((control + offset for offset, (before, after) in
                       enumerate(zip(control_before, restored)) if before != after), None)
    assert difference is None, (label, f"Macro Control loan at ${difference:04x}")
    assert graph_loan(monitor, symbols) == layout_before, label
    monitor.resume()
    code = symbols[error]
    monitor.wait_state(symbols["last_error"], bytes([code]))
    monitor.wait_for(f"ERROR ${code:02X}")
    assert monitor.memory(symbols["module_sum"], len(checksums)) == checksums, label
    run(monitor, previous_result)
    print(f"{label} reported ${code:02x}, returned both loans and preserved the prior DLL", flush=True)


def monitor_prompt(connection, marker=b""):
    response = bytearray()
    while marker not in response or not search(rb"\([A-Za-z0-9]+:\$[0-9A-Fa-f]+\) $", response):
        chunk = connection.recv(4096)
        if not chunk:
            raise RuntimeError("VICE text monitor disconnected before its prompt")
        response.extend(chunk)
    return response.decode("ascii", errors="replace")


def attach_disk(monitor, port, disk):
    monitor.resume()
    with create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(b"r\n")
        monitor_prompt(connection, b"STOPWATCH")
        connection.sendall(f'attach "{disk}" 8\n'.encode())
        response = monitor_prompt(connection)
        if "error" in response.lower() or "failed" in response.lower():
            raise RuntimeError(response)
        connection.sendall(b"x\n")


def exercise(monitor, symbols, stock_disks, port):
    enter(monitor, symbols)
    build_sample(monitor, symbols, b"RECROOT.PAS")
    build_sample(monitor, symbols, b"PLAIN.PAS")
    for name, (_, expected) in SOURCES.items():
        verify_graph(monitor, symbols, name, expected)

    for name, label in ((b"BROKEN.PAS", "Invalid graph source"), (b"BROKECAS.PAS", "Invalid expanded graph")):
        disk_action(monitor, symbols, 0x89, name, "SOURCE LOADED")
        verify_rejection(monitor, symbols, label, "err_syntax")
    disk_action(monitor, symbols, 0x89, b"UPDATE.PAS", "SOURCE LOADED")
    for (name, error), disk in stock_disks.items():
        attach_disk(monitor, port, disk)
        if error:
            verify_rejection(monitor, symbols, name, error)
    monitor.keyboard(b"\x85")
    monitor.wait_for("UNIT OWNSTATE", last_line=True)
    release(monitor, symbols)
    run(monitor, "2345")
    print("The same source replaced its DLL after restoring stock and ran from REU", flush=True)


def graph_stock_file(symbols):
    return "rpscnr,s" if "asm_graph_host_stock" in symbols else "rpscan,s"


def stock_variants(folder, disk, packet, filename):
    bad = bytes([packet[0] ^ 1]) + packet[1:]
    resealed = checked_header(bad[:-2], len(packet), 0)
    assert resealed[-2:] != packet[-2:]
    variants = {}
    for name, data, error in (
        ("Missing stock", None, "err_source_io"), ("Short stock", packet[:-1], "err_source_io"),
        ("Long stock", packet + b"\0", "err_source_io"), ("Damaged stock", bad, "err_reu"),
        ("Resealed stock", resealed, "err_reu"), ("Good stock", packet, None),
    ):
        variant = folder / (name + ".d81")
        copyfile(disk, variant)
        disk_command(variant, "-delete", filename)
        if data is not None:
            path = folder / "stock-variant.bin"
            path.write_bytes(data)
            disk_command(variant, "-write", path, filename)
        variants[name, error] = variant
    return variants


def install_stock(folder, disk, packet, symbols):
    stock = folder / "rpscan.bin"
    stock.write_bytes(packet)
    disk_command(disk, "-write", stock, graph_stock_file(symbols))
    library = folder / "scan.mac"
    library.write_bytes(LIBRARY.replace("\n", "\r").encode("ascii"))
    disk_command(disk, "-write", library, "scan.mac,s")


def signed_buffer_pressure_sources(slots):
    sources = qualified_pressure_sources(slots)
    sources["keep0"] = sources["keep0"].replace(
        "data: word end;\n", "data: word end;\n     Ptr = ^Part;\n",
    ).replace("implementation\n", "function Check(p: Ptr): word;\nimplementation\n").replace(
        "end.\n", "function Check(p: Ptr): word;\nbegin Exit($552a) end;\nend.\n",
    )
    sources["slotqual"] = sources["slotqual"].replace(
        ".macro Read1 1\n        .loadref Values, \\1", ".macro Read1 1\n        .call Keep0.Check, nil",
    )
    return sources


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("--reu", type=int, default=128, choices=(128, 1024))
    parser.add_argument("--pressure", action="store_true", help="check the ReadyOS graph with eight live Buffers")
    args = parser.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    readyos = "readyos_token" in symbols
    signed_readyos = "asm_graph_qualify_readyos" in symbols
    if args.pressure and not readyos:
        parser.error("--pressure requires a ReadyOS checked graph build")
    if not args.pressure and "asm_graph_qualify_gates" in symbols:
        parser.error("use handoff_probe.py for signed calls, or --pressure for ReadyOS Buffers")
    companion = frame_companion(symbols) if readyos else standalone_record_companion(symbols)
    standard = environ.get("RP_TEST_STANDARD", "pal")
    with probe_disk(args.products, readyos, companion) as (folder, disk):
        if not readyos:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        packet = (args.products / "graph-stock.bin").read_bytes()
        install_stock(folder, disk, packet, symbols)
        if signed_readyos:
            disk_command(disk, "-write", args.products / "native-qualifier.bin", "rpsign,s")
        if args.pressure:
            build_sources = signed_buffer_pressure_sources if signed_readyos else qualified_pressure_sources
            sources = build_sources(symbols["max_modules"])
        else:
            sources = {name: fixture for name, (fixture, _) in SOURCES.items()}
            sources.update(recroot=root, plain=provider, broken=BROKEN, brokecas=BROKEN_MACRO,
                           update=STATE.replace("$1234", "$2345"))
        install_sources(folder, disk, sources)
        if args.pressure:
            def pressure_workflow(monitor, layout):
                qualified_buffer_pressure(monitor, layout, expected="552A" if signed_readyos else "002A")

            pressure_workflow.__name__ += f"_graph_stock_{standard}_{args.reu}"
            run_monitor(disk, None, symbols, pressure_workflow, reu_kib=args.reu)
            return
        stock_disks = stock_variants(folder, disk, packet, graph_stock_file(symbols))
        with socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]

        def workflow(monitor, layout):
            exercise(monitor, layout, stock_disks, port)

        workflow.__name__ += f"_graph_stock_{standard}_{args.reu}"
        run_monitor(disk, None, symbols, workflow, reu_kib=args.reu,
                    vice_args=("-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{port}"))


if __name__ == "__main__":
    main()
