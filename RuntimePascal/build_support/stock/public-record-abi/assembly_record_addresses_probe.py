"""Verify checked whole-record addresses in native Assembly calls."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path

from acceptance_vice import enter, release, run_export
from array_var_probe import install_sources, select_slot
from assembly_record_calls_probe import (MOVED, ROOT, check_relay_owner,
                                         remove_compiler_stock, run_both)
from assembly_record_frame_probe import reject_source
from export_probe import directory
from forwarding_probe import build_sample, load, save
from packed_array_vice import resume_launcher
from probe import (NATIVE_RECOVERY_FILE, QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE, frame_companion, probe_disk,
                   standalone_record_companion)
from readyos_vice import (disk_action, disk_command, run_monitor, symbols_for,
                          with_object_checksum)
from record_stock_probe import set_pc, switch_stock


RELAY = """assembly unit OwnRelay;
interface
type Part = RecRoot.Part;
     Ptr = ^Part;
function Direct(n: word): Ptr;
function Queued(n: word): Ptr;
implementation
var pad: array[0..254] of byte;
    item: Part = (1, $5a31);
function Bounce(p: Ptr): Ptr; external RecRoot.Bounce;
function Inner(p: Ptr): Ptr;
    .loadarg p
    .return
.endroutine
function Direct(n: word): Ptr;
    .call Inner, @item
    .return
.endroutine
function Queued(n: word): Ptr;
    .prepref @item
    .callprep Bounce
    .return
.endroutine
end.
"""
CALLER = """unit OwnUse;
interface
function First: word;
function Second: word;
implementation
function First: word;
begin Exit(OwnRelay.Direct(0)^.data) end;
function Second: word;
begin Exit(OwnRelay.Queued(0)^.data) end;
end.
"""
BUFFER = """unit KeepBuf;
interface
function Store: word;
function First: word;
function Last: word;
implementation
function Store: word;
begin
    if Buf.Write(0, $beef) = 0 then Exit(0);
    Exit(Buf.Write(510, $a77d))
end;
function First: word;
begin Exit(Buf.Read(0)) end;
function Last: word;
begin Exit(Buf.Read(510)) end;
end.
"""
TWIN = RELAY.replace("var pad", "type Twin = record tag: byte; data: word end;\nvar pad").replace(
    "item: Part", "item: Twin"
)
BAD_DIRECT = TWIN.replace(".prepref @item", ".prepref nil")
BAD_PREPARED = TWIN.replace(".call Inner, @item", ".call Inner, nil")
BAD_SCALAR = RELAY.replace(".call Inner, @item", ".loadref @item")
MACRO = RELAY.replace(
    "    .prepref @item\n    .callprep Bounce\n    .return",
    "    .mcall Forward, @item\n    .return\n"
    "    .macro Forward 1\n        .prepref \\1\n        .callprep Bounce\n    .endmacro",
)
SOURCES = {
    "keepbuf": BUFFER,
    "recroot": ROOT,
    "ownrelay": RELAY,
    "ownuse": CALLER,
    "owndirx": BAD_DIRECT,
    "ownprex": BAD_PREPARED,
    "ownrawx": BAD_SCALAR,
    "ownmac": MACRO,
    "rootmove": MOVED,
}
CHAIN = (b"RECROOT", b"OWNRELAY", b"OWNUSE")


def exercise(monitor, symbols):
    enter(monitor, symbols)
    build_sample(monitor, symbols, b"KEEPBUF.PAS")
    buffer_slot = monitor.memory(symbols["current_slot"])[0]
    run_export(monitor, symbols, b"STORE\r", "RESULT $A77D")
    for stem in CHAIN:
        build_sample(monitor, symbols, stem + b".PAS")
        save(monitor, symbols, stem)
    caller = monitor.memory(symbols["current_slot"])[0]
    run_both(monitor, symbols, "5A31")

    for name, target in (
        ("owndirx", ".call Inner, @item"),
        ("ownprex", ".callprep Bounce"),
        ("ownrawx", ".loadref @item"),
    ):
        reject_source(monitor, symbols, name, SOURCES[name], target)
    run_both(monitor, symbols, "5A31")
    build_sample(monitor, symbols, b"OWNMAC.PAS")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
        build_sample(monitor, symbols, b"OWNMAC.PAS")
    release(monitor, symbols)
    select_slot(monitor, symbols, caller)
    run_both(monitor, symbols, "5A31")

    build_sample(monitor, symbols, b"ROOTMOVE.PAS")
    select_slot(monitor, symbols, caller)
    for routine in (b"SECOND\r", b"FIRST\r"):
        run_export(monitor, symbols, routine, "RESULT $5A32")
    print("The Pascal replacement wrote back to the Assembly record across an arena page.", flush=True)

    select_slot(monitor, symbols, buffer_slot)
    run_export(monitor, symbols, b"FIRST\r", "RESULT $BEEF")
    run_export(monitor, symbols, b"LAST\r", "RESULT $A77D")
    print("Both pages of the live Buffer survived the reference overlay and failed builds.", flush=True)


def cold_load(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"OWNUSE")
    assert monitor.memory(symbols["module_count"]) == b"\3"
    run_both(monitor, symbols, "5A31")
    release(monitor, symbols)
    run_both(monitor, symbols, "5A31")
    print("The saved Assembly record and both Pascal modules ran without compiler stock.", flush=True)


def damaged_qualifier(monitor, symbols):
    enter(monitor, symbols)
    build_sample(monitor, symbols, b"KEEPBUF.PAS")
    buffer_slot = monitor.memory(symbols["current_slot"])[0]
    run_export(monitor, symbols, b"STORE\r", "RESULT $A77D")
    build_sample(monitor, symbols, b"RECROOT.PAS")
    live_fields = {"module_slots": 1, "current_slot": 1, "module_sum": 8, "module_sum_hi": 8}
    live = {name: monitor.memory(symbols[name], size) for name, size in live_fields.items()}
    disk_action(monitor, symbols, 0x89, b"OWNRELAY.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], bytes([symbols["err_source_io"]]), timeout=20)
    monitor.wait_for(f"ERROR ${symbols['err_source_io']:02X}")
    for name, size in live_fields.items():
        assert monitor.memory(symbols[name], size) == live[name], name
    release(monitor, symbols)
    select_slot(monitor, symbols, buffer_slot)
    run_export(monitor, symbols, b"LAST\r", "RESULT $A77D")
    print("A damaged qualifier was rejected and the live Buffer returned intact.", flush=True)


def native_buffer_replacement_source(slot):
    names = ("Store", "First", "Last")
    interface = "".join(f"function {name}: word;\n" for name in names)
    routines = "".join(
        f"function {name}: word;\n    .mcall Read{index}, #0\n    .return\n"
        f"    .macro Read{index} 1\n        .loadref Values, \\1\n    .endmacro\n.endroutine\n"
        for index, name in enumerate(names)
    )
    return (f"assembly unit Keep{slot};\ninterface\n{interface}implementation\n"
            f"var Values: array[0..1] of word = (42, 0);\n{routines}end.\n")


def verify_pressure_buffer(monitor, symbols, slot, address, pattern):
    select_slot(monitor, symbols, slot)
    run_export(monitor, symbols, b"FIRST\r", "RESULT $BEEF")
    run_export(monitor, symbols, b"LAST\r", "RESULT $A77D")
    assert monitor.memory(address, len(pattern)) == pattern, f"Buffer slot {slot} changed"


def occupy_pressure_buffers(monitor, symbols):
    bankless = monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
    base = symbols["buffer_ram"]
    size = symbols["buffer_bytes"]
    buffers = []
    for slot in range(symbols["max_modules"]):
        build_sample(monitor, symbols, f"KEEP{slot}.PAS".encode("ascii"))
        assert monitor.memory(symbols["current_slot"])[0] == slot
        run_export(monitor, symbols, b"STORE\r", "RESULT $A77D")
        address = base + slot * size if bankless else base
        if not bankless:
            assert monitor.memory(symbols["buffer_dirty"]) == b"\x01"
        middle = bytes((offset * 193 + (offset >> 8) * 137 + slot * 59) & 255
                       for offset in range(size - 4))
        pattern = b"\xef\xbe" + middle + b"\x7d\xa7"
        # The provider has selected and dirtied this Buffer. Fill its middle
        # directly so the probe can compare the entire extent after the loan.
        monitor.write_memory(address, pattern)
        buffers.append((address, pattern))
    assert monitor.memory(symbols["module_count"])[0] == symbols["max_modules"]
    return bankless, buffers


def full_buffer_pressure(monitor, symbols, *, resume=False, fileless=False):
    enter(monitor, symbols)
    bankless, buffers = occupy_pressure_buffers(monitor, symbols)
    if resume:
        source_length = int.from_bytes(monitor.memory(symbols["edit_length"], 2), "little")
        source = monitor.memory(symbols["source"], source_length + 1)
        if fileless:
            companion = frame_companion(symbols).split(",", 1)[0].upper().encode("ascii")
            switch_stock(monitor, (b"R0:STASHED=RPTOOLS", b"R0:STOCKOLD=" + companion))
            set_pc(monitor, symbols["shell_poll"])
        resume_launcher(monitor)
        assert monitor.memory(symbols["module_count"])[0] == symbols["max_modules"]
        assert monitor.memory(symbols["source"], len(source)) == source
        print("ReadyOS returned from the launcher with eight live slots and the same source.", flush=True)
    release(monitor, symbols)
    for slot, (address, pattern) in enumerate(buffers):
        verify_pressure_buffer(monitor, symbols, slot, address, pattern)
        print(f"Buffer slot {slot} retained all {len(pattern)} bytes through Build and Run.",
              flush=True)
    if (fileless and bankless) or (resume and "resume_asm_loader_ram" not in symbols):
        return

    build_sample(monitor, symbols, b"SLOTASM.PAS")
    count = symbols["max_modules"]
    assert monitor.memory(symbols["module_count"])[0] == count
    assert monitor.memory(symbols["current_slot"])[0] == count - 1
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    release(monitor, symbols)
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    for slot, (address, pattern) in enumerate(buffers[:-1]):
        verify_pressure_buffer(monitor, symbols, slot, address, pattern)
    print("An initialized Assembly replacement ran from the REU and preserved the seven other buffers.",
          flush=True)


def resume_buffer_pressure(monitor, symbols):
    full_buffer_pressure(monitor, symbols, resume=True)


def fileless_buffer_pressure(monitor, symbols):
    full_buffer_pressure(monitor, symbols, resume=True, fileless=True)


def qualified_pressure_sources(slots):
    sources = {f"keep{slot}": BUFFER.replace("KeepBuf", f"Keep{slot}")
               for slot in range(slots)}
    sources["keep0"] = sources["keep0"].replace(
        "interface\n", "interface\ntype Part = record tag: byte; data: word end;\n"
    )
    tail = sources[f"keep{slots - 1}"]
    sources["keepbad"] = tail.replace(
        "implementation\n", "implementation\nvar sample: Keep0.Part;\n    other: Absent.Part;\n"
    )
    qualification = "interface\ntype Peer = Keep0.Part;\n"
    sources["keepgood"] = tail.replace("interface\n", qualification)
    sources["slotqual"] = native_buffer_replacement_source(slots - 1).replace(
        "interface\n", qualification
    )
    return sources


def qualified_buffer_pressure(monitor, symbols, *, expected="002A"):
    enter(monitor, symbols)
    bankless, buffers = occupy_pressure_buffers(monitor, symbols)
    sources = qualified_pressure_sources(len(buffers))
    dirty = symbols["qualifier_native_dirty"]
    reject_source(monitor, symbols, "keepbad", sources["keepbad"], "Absent.Part")
    assert bool(monitor.memory(dirty)[0]) == bankless
    release(monitor, symbols)
    for slot, (address, pattern) in enumerate(buffers):
        verify_pressure_buffer(monitor, symbols, slot, address, pattern)
    print(f"The rejected qualified Build preserved all {sum(len(p) for _, p in buffers)} Buffer bytes.",
          flush=True)

    build_sample(monitor, symbols, b"KEEPGOOD.PAS")
    assert bool(monitor.memory(dirty)[0]) == bankless
    resume_launcher(monitor)
    assert bool(monitor.memory(dirty)[0]) == bankless
    for slot, (address, pattern) in enumerate(buffers[:-1]):
        verify_pressure_buffer(monitor, symbols, slot, address, pattern)
    print("The forwarded Pascal type and seven neighboring Buffers survived launcher return.",
          flush=True)

    build_sample(monitor, symbols, b"SLOTQUAL.PAS")
    assert monitor.memory(dirty) == b"\0"
    assert monitor.memory(symbols["module_count"])[0] == len(buffers)
    assert monitor.memory(symbols["current_slot"])[0] == len(buffers) - 1
    run_export(monitor, symbols, b"FIRST\r", f"RESULT ${expected}")
    release(monitor, symbols)
    run_export(monitor, symbols, b"FIRST\r", f"RESULT ${expected}")
    for slot, (address, pattern) in enumerate(buffers[:-1]):
        verify_pressure_buffer(monitor, symbols, slot, address, pattern)
    print("The qualified Assembly replacement ran from REU and preserved seven neighboring Buffers.",
          flush=True)


def recover_qualified_native_stock(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
    dirty = symbols["qualifier_native_dirty"]
    build_sample(monitor, symbols, b"KEEPBUF.PAS")
    slot = monitor.memory(symbols["current_slot"])[0]
    run_export(monitor, symbols, b"STORE\r", "RESULT $A77D")
    build_sample(monitor, symbols, b"RECROOT.PAS")
    build_sample(monitor, symbols, b"PRIVQUAL.PAS")
    run_export(monitor, symbols, b"VALUE\r", "RESULT $1111")
    assert monitor.memory(dirty) != b"\0"
    disk_action(monitor, symbols, 0x89, b"SLOTASM.PAS", "SOURCE LOADED")
    checksums = monitor.memory(symbols["module_sum"], 2 * symbols["max_modules"])
    split = "asm_split_recovery" in symbols
    recovery_file = NATIVE_RECOVERY_FILE if split else SCHEMA_COMPILER_FILE
    recovery = recovery_file.split(",")[0].upper().encode("ascii")
    swaps = [
        ((b"R0:GOODPUB=" + recovery,), "Missing"),
        ((b"R0:" + recovery + b"=BADPUB",), "Damaged"),
        ((b"R0:BADPUB=" + recovery, b"R0:" + recovery + b"=RESEALED"), "Resealed"),
    ]
    last = b"RESEALED"
    if split:
        for filename, label in ((b"BADHEAD", "Damaged reader"),
                                (b"SHORTREC", "Truncated"), (b"LONGREC", "Extended")):
            swaps.append(((b"R0:" + last + b"=" + recovery, b"R0:" + recovery + b"=" + filename), label))
            last = filename
    for commands, case in swaps:
        switch_stock(monitor, commands)
        set_pc(monitor, symbols["shell_poll"])
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([symbols["err_source_io"]]), timeout=25)
        monitor.wait_for(f"ERROR ${symbols['err_source_io']:02X}")
        assert monitor.memory(dirty) != b"\0"
        assert monitor.memory(symbols["module_sum"], len(checksums)) == checksums
        select_slot(monitor, symbols, slot)
        run_export(monitor, symbols, b"LAST\r", "RESULT $A77D")
        print(f"{case} native recovery stock was rejected and the previous DLL still ran.",
              flush=True)

    switch_stock(monitor, (b"R0:" + last + b"=" + recovery, b"R0:" + recovery + b"=GOODPUB"))
    if split:
        switch_stock(monitor, (b"R0:PUBOFF=RPSCOMP",))
    set_pc(monitor, symbols["shell_poll"])
    monitor.keyboard(b"\x85")
    monitor.wait_state(dirty, b"\0", timeout=25)
    monitor.wait_for("PUBLISHED")
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    print("The same source rebuilt after restoring the checked recovery stock.", flush=True)
    if split:
        print("Native recovery ran with the publisher file removed.", flush=True)
    switch_stock(monitor, (b"R0:GOODPUB=" + recovery,))
    set_pc(monitor, symbols["shell_poll"])
    build_sample(monitor, symbols, b"SLOTASM.PAS")
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    assert monitor.memory(dirty) == b"\0"
    print("A subsequent unqualified Assembly Build reused the repaired stock in REU.", flush=True)
    if split:
        switch_stock(monitor, (b"R0:RPSCOMP=PUBOFF",))
        set_pc(monitor, symbols["shell_poll"])
        build_sample(monitor, symbols, b"RECROOT.PAS")
        print("The Pascal publisher built with the recovery file removed.", flush=True)
        checksums = monitor.memory(symbols["module_sum"], len(checksums))
        switch_stock(monitor, (b"R0:PUBOK=RPSCOMP", b"R0:RPSCOMP=BADCOMP"))
        set_pc(monitor, symbols["shell_poll"])
        monitor.keyboard(b"\x85")
        status = symbols["err_source_io"]
        monitor.wait_state(symbols["last_error"], bytes([status]), timeout=25)
        monitor.wait_for(f"ERROR ${status:02X}")
        assert monitor.memory(symbols["module_sum"], len(checksums)) == checksums
        select_slot(monitor, symbols, slot)
        run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
        switch_stock(monitor, (b"R0:BADCOMP=RPSCOMP", b"R0:RPSCOMP=PUBOK"))
        set_pc(monitor, symbols["shell_poll"])
        build_sample(monitor, symbols, b"RECROOT.PAS")
        print("A damaged publisher body preserved the live DLLs and allowed a good retry.", flush=True)


def recover_native_resume_stock(monitor, symbols):
    enter(monitor, symbols)
    build_sample(monitor, symbols, b"KEEPBUF.PAS")
    run_export(monitor, symbols, b"STORE\r", "RESULT $A77D")
    build_sample(monitor, symbols, b"SLOTASM.PAS")
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    checksums = monitor.memory(symbols["module_sum"], 2 * symbols["max_modules"])
    switch_stock(monitor, (b"R0:STOCKOK=RPCMPZ", b"R0:RPCMPZ=STOCKBAD"))
    set_pc(monitor, symbols["shell_poll"])
    resume_launcher(monitor)
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    disk_action(monitor, symbols, 0x89, b"SLOTASM.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for(f"ERROR ${symbols['err_reu']:02X}")
    assert monitor.memory(symbols["module_sum"], len(checksums)) == checksums
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    print("The damaged native stock was rejected and the published DLL still ran.", flush=True)

    switch_stock(monitor, (b"S0:RPCMPZ", b"R0:RPCMPZ=STOCKOK"))
    set_pc(monitor, symbols["shell_poll"])
    resume_launcher(monitor)
    build_sample(monitor, symbols, b"SLOTASM.PAS")
    run_export(monitor, symbols, b"FIRST\r", "RESULT $002A")
    select_slot(monitor, symbols, 0)
    run_export(monitor, symbols, b"FIRST\r", "RESULT $BEEF")
    run_export(monitor, symbols, b"LAST\r", "RESULT $A77D")
    print("Restoring checked stock enabled native Build and retained the neighboring Buffer.", flush=True)


def later_buffer_slot(monitor, symbols):
    enter(monitor, symbols)
    bank = monitor.memory(symbols["parser_helpers_bank"])[0]
    print(f"Compiler REU bank ${bank:02X}", flush=True)
    slots = []
    for name in (b"KEEPBUF.PAS", b"KEEPTWO.PAS"):
        build_sample(monitor, symbols, name)
        slots.append(monitor.memory(symbols["current_slot"])[0])
        run_export(monitor, symbols, b"STORE\r", "RESULT $A77D")
    for name in (b"RECROOT.PAS", b"OWNRELAY.PAS"):
        build_sample(monitor, symbols, name)
    for slot in slots:
        select_slot(monitor, symbols, slot)
        run_export(monitor, symbols, b"LAST\r", "RESULT $A77D")
        print(f"Buffer slot {slot} preserved its final word.", flush=True)


def parse_retry_capacity(monitor, symbols):
    enter(monitor, symbols)
    bankless = monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
    fixtures = ((b"TERMPAGE.PAS", "010B"), (b"STMTPAGE.PAS", "002B"))
    if not bankless:
        for fixture, result in fixtures:
            build_sample(monitor, symbols, fixture)
            run_export(monitor, symbols, b"VALUE\r", f"RESULT ${result}")
            print(f"{fixture.decode()} retried with the compiler bank and returned ${result}.",
                  flush=True)
        return

    build_sample(monitor, symbols, b"A.PAS")
    checksums = monitor.memory(symbols["module_sum"], 2 * symbols["max_modules"])
    retry_entry = symbols["paged_parse"]
    assert retry_entry == symbols["buffer_ram"] + 7 * symbols["buffer_bytes"]
    # JAM would halt the CPU if Parse dispatched into the eighth Buffer.
    monitor.write_memory(retry_entry, b"\x02")
    for fixture, _ in fixtures:
        disk_action(monitor, symbols, 0x89, fixture, "SOURCE LOADED")
        assert monitor.memory(symbols["last_error"]) == b"\x00"
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([symbols["err_limit"]]))
        monitor.wait_for(f"ERROR ${symbols['err_limit']:02X}")
        assert monitor.memory(retry_entry) == b"\x02"
        assert monitor.memory(symbols["module_sum"], len(checksums)) == checksums
        assert monitor.memory(symbols["module_count"]) == b"\x01"
        run_export(monitor, symbols, b"VALUE\r", "RESULT $0A")
        print(f"{fixture.decode()} reported the bankless limit and kept the prior DLL callable.",
              flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path, help="Save the verified demonstration disk")
    buffer_check = cli.add_mutually_exclusive_group()
    buffer_check.add_argument("--later-buffer-slot", action="store_true",
                              help="Check two live ReadyOS Buffers during qualified type lookup")
    buffer_check.add_argument("--full-buffer-pressure", action="store_true",
                              help="Verify every byte across all eight live ReadyOS Buffers")
    buffer_check.add_argument("--resume-buffer-pressure", action="store_true",
                              help="Verify the eight live ReadyOS Buffers after launcher return")
    buffer_check.add_argument("--fileless-buffer-pressure", action="store_true",
                              help="Verify launcher return with Run and compiler stock removed")
    buffer_check.add_argument("--resume-stock-recovery", action="store_true",
                              help="Reject and recover damaged bankless native resume stock")
    buffer_check.add_argument("--parse-retry-capacity", action="store_true",
                              help="Exercise term and statement overflow with and without the compiler bank")
    buffer_check.add_argument("--qualified-buffer-pressure", action="store_true",
                              help="Qualify types and replace a DLL with eight Buffers live")
    buffer_check.add_argument("--qualified-stock-recovery", action="store_true",
                              help="Reject missing and damaged native stock after qualification")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    if "abi_match_owned_record" not in symbols:
        cli.error("Use an Assembly record build with owned record addresses")
    readyos = "readyos_token" in symbols
    platform = "readyos" if readyos else "standalone"
    tag = f"{platform}_{environ.get('RP_TEST_STANDARD', 'pal')}_{args.reu}"
    for workflow in (exercise, cold_load, damaged_qualifier, later_buffer_slot,
                     full_buffer_pressure, resume_buffer_pressure, fileless_buffer_pressure,
                     recover_native_resume_stock, parse_retry_capacity,
                     qualified_buffer_pressure, recover_qualified_native_stock):
        workflow.__name__ += "_" + tag
    companion = frame_companion(symbols) if readyos else standalone_record_companion(symbols)
    if args.qualified_buffer_pressure or args.qualified_stock_recovery:
        if "qualifier_native_dirty" not in symbols or args.output:
            cli.error("Use a ReadyOS build with separate qualifier backing")
        with probe_disk(args.products, True, companion) as (folder, disk):
            if args.qualified_buffer_pressure:
                install_sources(folder, disk, qualified_pressure_sources(symbols["max_modules"]))
                run_monitor(disk, None, symbols, qualified_buffer_pressure, reu_kib=args.reu)
            else:
                if args.reu != 128:
                    cli.error("Native stock recovery requires the bankless ReadyOS path")
                sources = {
                    "keepbuf": BUFFER,
                    "recroot": ROOT,
                    "privqual": """unit PrivQual;
interface
function Value: word;
implementation
var sample: RecRoot.Part = (1, $1111);
function Value: word;
begin Exit(sample.data) end;
end.
""",
                    "slotasm": native_buffer_replacement_source(0).replace("Keep0", "KeepBuf"),
                }
                install_sources(folder, disk, sources)
                split = "asm_split_recovery" in symbols
                graph_stock = args.products / "graph-stock.bin"
                if graph_stock.is_file():
                    graph_filename = "rpscnr,s" if "asm_graph_host_stock" in symbols else "rpscan,s"
                    disk_command(disk, "-write", graph_stock, graph_filename)
                if "asm_graph_qualify_readyos" in symbols:
                    disk_command(disk, "-write", args.products / "native-qualifier.bin", "rpsign,s")
                stock = "probe.recover" if split else "probe.publish"
                payload = bytearray((args.products / stock).read_bytes())
                offset = 256 if split else symbols["schema_publisher_stock_pages"] * 256
                if split:
                    publisher = bytearray((args.products / "probe.publish").read_bytes())
                    publisher[256 + 41] ^= 1
                    for name, contents in (
                        ("badhead", payload[:41] + bytes([payload[41] ^ 1]) + payload[42:]),
                        ("shortrec", payload[:-1]),
                        ("longrec", payload + b"\0"),
                        ("badcomp", publisher),
                    ):
                        variant = folder / name
                        variant.write_bytes(contents)
                        disk_command(disk, "-write", variant, f"{name},s")
                payload[offset + 41] ^= 1
                damaged = folder / "badpub"
                damaged.write_bytes(payload)
                disk_command(disk, "-write", damaged, "badpub,s")
                low, high = with_object_checksum(payload[offset:-2])[-2:]
                seal = bytes(((-low - high) & 255, high))
                assert seal != payload[-2:]
                payload[-2:] = seal
                resealed = folder / "resealed"
                resealed.write_bytes(payload)
                disk_command(disk, "-write", resealed, "resealed,s")
                run_monitor(disk, None, symbols, recover_qualified_native_stock, reu_kib=args.reu)
        return
    if args.parse_retry_capacity:
        if not readyos or args.output:
            cli.error("The Parse retry check requires ReadyOS and does not package a disk")
        with probe_disk(args.products, True, companion) as (_, disk):
            run_monitor(disk, None, symbols, parse_retry_capacity, reu_kib=args.reu)
        return
    if args.later_buffer_slot:
        if not readyos or args.output:
            cli.error("The two-slot check requires ReadyOS and does not package a disk")
        sources = {name: SOURCES[name] for name in ("keepbuf", "recroot", "ownrelay")}
        sources["keeptwo"] = BUFFER.replace("KeepBuf", "KeepTwo")
        with probe_disk(args.products, True, companion) as (folder, disk):
            install_sources(folder, disk, sources)
            run_monitor(disk, None, symbols, later_buffer_slot, reu_kib=args.reu)
        return
    if args.resume_stock_recovery:
        if "resume_asm_loader_ram" not in symbols or args.reu != 128 or args.output:
            cli.error("The damaged stock check requires the bankless resume build")
        with probe_disk(args.products, True, companion) as (folder, disk):
            install_sources(folder, disk, {"keepbuf": BUFFER, "slotasm": native_buffer_replacement_source(7)})
            stock = bytearray((args.products / "probe.compare").read_bytes())
            stock[symbols["comparison_disk_bytes"] + 41] ^= 1
            damaged = folder / "stockbad"
            damaged.write_bytes(stock)
            disk_command(disk, "-write", damaged, "stockbad,s")
            run_monitor(disk, None, symbols, recover_native_resume_stock, reu_kib=args.reu)
        return
    if args.full_buffer_pressure or args.resume_buffer_pressure or args.fileless_buffer_pressure:
        if not readyos or args.output:
            cli.error("The full Buffer check requires ReadyOS and does not package a disk")
        sources = {f"keep{slot}": BUFFER.replace("KeepBuf", f"Keep{slot}")
                   for slot in range(symbols["max_modules"])}
        if args.full_buffer_pressure or "resume_asm_loader_ram" in symbols:
            sources["slotasm"] = native_buffer_replacement_source(symbols["max_modules"] - 1)
        workflow = resume_buffer_pressure if args.resume_buffer_pressure else full_buffer_pressure
        if args.fileless_buffer_pressure:
            if "resume_asm_loader_ram" not in symbols:
                cli.error("Use a ReadyOS build with the independent Run snapshot")
            workflow = fileless_buffer_pressure
        with probe_disk(args.products, True, companion) as (folder, disk):
            install_sources(folder, disk, sources)
            run_monitor(disk, None, symbols, workflow, reu_kib=args.reu)
            if args.fileless_buffer_pressure:
                for renamed, suffix in (("stashed,s", "seed"), ("stockold,s", "compare")):
                    path = folder / suffix
                    disk_command(disk, "-read", renamed, path)
                    assert path.read_bytes() == (args.products / f"probe.{suffix}").read_bytes()
        return

    with probe_disk(args.products, readyos, companion) as (folder, disk):
        install_sources(folder, disk, SOURCES)
        if not readyos:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        run_monitor(disk, None, symbols, exercise, reu_kib=args.reu)
        for stem in CHAIN:
            path = folder / (stem.decode("ascii").lower() + ".rpd")
            disk_command(disk, "-read", path.name + ",s", path)
            image = path.read_bytes()
            assert image == with_object_checksum(image[:-2]), path
            if stem == b"OWNRELAY":
                _, _, _, annex, rows = directory(image, symbols)
                check_relay_owner(annex, rows)
        snapshot = disk.read_bytes() if args.output else None
        if readyos:
            damaged_path = folder / "damaged-qualifier"
            qualifier = bytearray((args.products / "probe.qualify").read_bytes())
            qualifier[41] ^= 1
            damaged_path.write_bytes(qualifier)
            disk_command(disk, "-delete", QUALIFIED_COMPILER_FILE)
            disk_command(disk, "-write", damaged_path, QUALIFIED_COMPILER_FILE)
            run_monitor(disk, None, symbols, damaged_qualifier, reu_kib=args.reu)
        remove_compiler_stock(disk, symbols)
        for name in SOURCES:
            disk_command(disk, "-delete", name + ".pas,s")
        run_monitor(disk, None, symbols, cold_load, reu_kib=args.reu)
        if args.output:
            args.output.write_bytes(snapshot)


if __name__ == "__main__":
    main()
