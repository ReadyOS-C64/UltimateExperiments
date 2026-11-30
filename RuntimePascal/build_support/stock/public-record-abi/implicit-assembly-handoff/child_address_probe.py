"""Check whole child record addresses through the native typed Assembly ABI."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path

from acceptance_vice import enter, release, run
from array_var_probe import install_sources, select_slot
from assembly_record_calls_probe import remove_compiler_stock
from assembly_record_frame_probe import reject_source
from borrowed_field_probe import run_from_reu
from forwarding_probe import load, save
from graph_stock_probe import graph_stock_file, install_stock
from probe import frame_companion, probe_disk, standalone_record_companion
from qualified_probe import build_sample
from readyos_vice import disk_command, run_monitor, symbols_for


OWNER = """unit ChildOwn;
interface
type Child = record tag: byte; data: word end;
     Parent = record lead: byte; inside: Child end;
     Ptr = ^Child;
function Read(p: Ptr): word;
function Pair(first, second: Ptr): word;
implementation
function Read(p: Ptr): word;
begin Exit(p^.data) end;
function Pair(first, second: Ptr): word;
begin Exit(first^.data + second^.data) end;
end.
"""
DIRECT = """assembly unit ChildAsm;
interface function Value: word;
implementation
type Parent = ChildOwn.Parent;
var item: Parent = (1, (2, $6319));
function Value: word;
    .call ChildOwn.Read, @item.inside
    .return
.endroutine
end.
"""
ORIGINAL = DIRECT.replace("    .call ChildOwn.Read, @item.inside", "    lda #$34\n    ldx #$12")
CALLER = """unit ChildUse;
interface function Value: word;
implementation
function Value: word;
begin Exit(ChildAsm.Value()) end;
end.
"""
PREPARED = DIRECT.replace(
    "var item: Parent = (1, (2, $6319));",
    "var item: Parent = (1, (2, $6319));\n    side: Parent = (3, (4, $0627));",
).replace(
    "    .call ChildOwn.Read, @item.inside",
    "    .prepref @item.inside\n    .prepref @side.inside\n    .callprep ChildOwn.Pair",
)
ALIASED = DIRECT.replace(
    "type Parent = ChildOwn.Parent;",
    "type Child = ChildOwn.Child;\n     Parent = ChildOwn.Parent;\n     ChildPtr = ^Child;",
).replace(
    "function Value: word;\n    .call ChildOwn.Read, @item.inside",
    "function Read(p: ChildPtr): word; external ChildOwn.Read;\n"
    "function Value: word;\n    .prepref @item.inside\n    .callprep Read",
)
ROW = DIRECT.replace(
    "var item: Parent = (1, (2, $6319));",
    "var pad: array[0..248] of byte;\n"
    "    rows: array[0..2] of Parent = ((1,(2,$3478)), (3,(4,$ABCD)), (5,(6,$8100)));",
).replace(
    "    .call ChildOwn.Read, @item.inside",
    "    .loadref pad[#0]\n    .call ChildOwn.Read, @rows[#1].inside",
)
FOREIGN_OWNER = OWNER.replace("ChildOwn", "AlienOwn")
FOREIGN = DIRECT.replace("ChildOwn.Parent", "AlienOwn.Parent")
AGGREGATE = DIRECT.replace(".call ChildOwn.Read, @item.inside", ".loadref item.inside")
BAD_INDEX = ROW.replace("rows[#1]", "rows[#3]")
DYNAMIC_ROW = ROW.replace(
    "    .loadref pad[#0]",
    "    .local offset: word = 1\n    .loadref pad[#0]",
).replace("rows[#1]", "rows[offset]")
DYNAMIC_BOUND = DYNAMIC_ROW.replace("word = 1", "word = 3")
LOCAL = """assembly unit LocChild;
interface function Value: word;
implementation
type Leaf = record tag: byte; data: word end;
     Branch = record lead: byte; inside: Leaf end;
     Twig = ^Leaf;
var item: Branch = (1, (2, $6319));
function ReadIt(p: Twig): word;
    .loadref p^.data
    .return
.endroutine
function Value: word;
    .call ReadIt, @item.inside
    .return
.endroutine
end.
"""
LOCAL_WRONG = LOCAL.replace(".call ReadIt,", ".call ChildOwn.Read,")
HOP = """assembly unit ChildHop;
interface
type Parent = ChildOwn.Parent;
     ParentP = ^Parent;
function Value(p: ParentP): word;
implementation
function Value(p: ParentP): word;
    .prepref @p^.inside
    .callprep ChildOwn.Read
    .return
.endroutine
end.
"""
HOP_CALLER = """unit PipeUse;
interface function Value: word;
implementation
type Parent = ChildOwn.Parent;
var item: Parent = (2, (5, $D15E));
function Value: word;
begin Exit(ChildHop.Value(@item)) end;
end.
"""
HOP_NIL = HOP_CALLER.replace("PipeUse", "NilPipe").replace("Value(@item)", "Value(nil)")
WORD_SINK = """unit WordSink;
interface function Follow(p: ^word): word;
implementation
function Follow(p: ^word): word;
begin Exit(p^) end;
end.
"""
HOP_SCALAR = HOP.replace("    .prepref @p^.inside\n    .callprep ChildOwn.Read",
                         "    .call WordSink.Follow, @p^.inside.data")
HOP_ESCAPE = HOP.replace("    .prepref @p^.inside\n    .callprep ChildOwn.Read",
                         "    .local saved: ^word\n    .setptr saved, @p^.inside.data")

BASE_SOURCES = {"childown": OWNER, "childasm": ORIGINAL, "childuse": CALLER, "childat": DIRECT}
CHILD_ADDRESS_SOURCES = BASE_SOURCES | {
    "childpre": PREPARED, "childals": ALIASED, "childrow": ROW, "childidx": BAD_INDEX,
    "alienown": FOREIGN_OWNER, "childbad": FOREIGN, "childref": AGGREGATE,
    "childhop": HOP, "pipeuse": HOP_CALLER, "nilpipe": HOP_NIL, "wordsink": WORD_SINK,
    "hopword": HOP_SCALAR, "hopbad": HOP_ESCAPE,
    "localch": LOCAL, "localbad": LOCAL_WRONG, "chdyna": DYNAMIC_ROW, "chdout": DYNAMIC_BOUND,
}


def reject_runtime_reference(monitor, layout, error):
    monitor.keyboard(b"\x86")
    status = layout[error]
    monitor.wait_state(layout["last_error"], bytes([status]))
    monitor.wait_for(f"ERROR ${status:02X}")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--baseline", action="store_true", help="reproduce the missing child-address diagnostic")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    readyos = "readyos_token" in symbols
    companion = frame_companion(symbols) if readyos else standalone_record_companion(symbols)

    def child_address(monitor, layout):
        enter(monitor, layout)
        for name in (b"CHILDOWN.PAS", b"CHILDASM.PAS", b"CHILDUSE.PAS"):
            build_sample(monitor, layout, name)
        run(monitor, "1234")
        if args.baseline:
            reject_source(monitor, layout, "childat", DIRECT, "@item.inside")
            run(monitor, "1234")
            return
        for name, expected in ((b"CHILDAT.PAS", "6319"), (b"CHILDPRE.PAS", "6940"),
                               (b"CHILDALS.PAS", "6319"), (b"CHILDROW.PAS", "ABCD")):
            build_sample(monitor, layout, name)
            run_from_reu(monitor, layout, 2, expected)
            print(f"{name.decode()} ran the existing Pascal caller for ${expected}", flush=True)
        build_sample(monitor, layout, b"ALIENOWN.PAS")
        run_from_reu(monitor, layout, 2, "ABCD")
        reject_source(monitor, layout, "childbad", FOREIGN, "@item.inside")
        reject_source(monitor, layout, "childref", AGGREGATE, ".loadref item.inside")
        run(monitor, "ABCD")
        build_sample(monitor, layout, b"CHILDIDX.PAS")
        select_slot(monitor, layout, 2)
        reject_runtime_reference(monitor, layout, "err_array_range")
        print("An invalid row kept the first bounds error through the borrowed call", flush=True)
        build_sample(monitor, layout, b"CHILDROW.PAS")
        run_from_reu(monitor, layout, 2, "ABCD")
        for slot, name in enumerate((b"CHILDOWN", b"CHILDASM", b"CHILDUSE")):
            select_slot(monitor, layout, slot)
            save(monitor, layout, name)
        for name in (b"CHILDHOP.PAS", b"PIPEUSE.PAS"):
            build_sample(monitor, layout, name)
        run_from_reu(monitor, layout, 5, "D15E")
        print("A borrowed parent forwarded its child address through a prepared call", flush=True)
        build_sample(monitor, layout, b"WORDSINK.PAS")
        build_sample(monitor, layout, b"HOPWORD.PAS")
        run_from_reu(monitor, layout, 5, "D15E")
        reject_source(monitor, layout, "hopbad", HOP_ESCAPE, "@p^.inside.data")
        run(monitor, "D15E")
        print("The borrowed scalar pointer could be passed but could not be stored", flush=True)
        build_sample(monitor, layout, b"NILPIPE.PAS")
        reject_runtime_reference(monitor, layout, "err_pointer_range")
        build_sample(monitor, layout, b"CHILDHOP.PAS")
        select_slot(monitor, layout, 7)
        reject_runtime_reference(monitor, layout, "err_pointer_range")
        run_from_reu(monitor, layout, 5, "D15E")
        for slot, name in ((4, b"CHILDHOP"), (5, b"PIPEUSE")):
            select_slot(monitor, layout, slot)
            save(monitor, layout, name)

    def cold_child_address(monitor, layout):
        enter(monitor, layout)
        load(monitor, layout, b"CHILDUSE")
        assert monitor.memory(layout["module_count"]) == b"\x03"
        release(monitor, layout)
        run(monitor, "ABCD")
        print("The checked child capture ran from the saved DLLs without compiler stock or source", flush=True)
        load(monitor, layout, b"PIPEUSE")
        assert monitor.memory(layout["module_count"]) == b"\x05"
        release(monitor, layout)
        run(monitor, "D15E")
        print("A borrowed parent and its projected child also ran after source-free reload", flush=True)

    def local_child_address(monitor, layout):
        enter(monitor, layout)
        build_sample(monitor, layout, b"LOCALCH.PAS")
        run(monitor, "6319")
        print("A private Assembly routine read a locally declared child record", flush=True)
        for name in (b"CHILDOWN.PAS", b"CHILDASM.PAS", b"CHILDUSE.PAS"):
            build_sample(monitor, layout, name)
        build_sample(monitor, layout, b"CHDYNA.PAS")
        run_from_reu(monitor, layout, 3, "ABCD")
        reject_source(monitor, layout, "localbad", LOCAL_WRONG, "@item.inside")
        run(monitor, "ABCD")
        build_sample(monitor, layout, b"CHDOUT.PAS")
        select_slot(monitor, layout, 3)
        reject_runtime_reference(monitor, layout, "err_array_range")
        print("A runtime word index selected the correct child and rejected an invalid row", flush=True)

    standard = environ.get("RP_TEST_STANDARD", "pal")
    child_address.__name__ += f"_{standard}_{args.reu}"
    cold_child_address.__name__ += f"_{standard}_{args.reu}"
    local_child_address.__name__ += f"_{standard}_{args.reu}"
    sources = BASE_SOURCES if args.baseline else CHILD_ADDRESS_SOURCES
    with probe_disk(args.products, readyos, companion) as (folder, disk):
        if readyos:
            disk_command(disk, "-write", args.products / "native-qualifier.bin", "rpsign,s")
        else:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        install_stock(folder, disk, (args.products / "graph-stock.bin").read_bytes(), symbols)
        install_sources(folder, disk, sources)
        run_monitor(disk, None, symbols, child_address, reu_kib=args.reu)
        if not args.baseline:
            run_monitor(disk, None, symbols, local_child_address, reu_kib=args.reu)
            remove_compiler_stock(disk, symbols)
            disk_command(disk, "-delete", graph_stock_file(symbols))
            disk_command(disk, "-delete", "scan.mac,s")
            if readyos:
                disk_command(disk, "-delete", "rpsign,s")
            for name in sources:
                disk_command(disk, "-delete", f"{name}.pas,s")
            run_monitor(disk, None, symbols, cold_child_address, reu_kib=args.reu)


if __name__ == "__main__":
    main()
