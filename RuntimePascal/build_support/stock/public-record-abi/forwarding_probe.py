"""Build, run and reload native DLLs that forward public record layouts."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from struct import unpack_from

from acceptance_vice import enter, release, run
from array_var_probe import install_sources
from export_probe import SOURCES as PROVIDERS, directory
from probe import (QUALIFIED_COMPILER_FILE, SCHEMA_COMPILER_FILE, frame_companion,
                   nested_companion, probe_disk, resume_launcher, standalone_record_companion)
from qualified_probe import build_sample, reject
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for, with_object_checksum
from schema_probe import BASE, packet


SOURCES = {
    "facade": """unit Facade;
interface
type Piece = RecWire.Part;
  Copy = Piece;
  Parcel = record flag: byte; item: Piece end;
function Value: word;
implementation
var root: Parcel = (1,(2,$2345));
function Value: word;
begin root.item.data := root.item.data + 1; Exit(root.item.data) end;
end.
""",
    "leaf": """unit Leaf;
interface
type Part = RecWire.Part;
function Value: byte;
implementation
function Value: byte;
begin Exit($2f) end;
end.
""",
    "relay": """unit Relay;
interface
type Item = Facade.Copy;
  Alias = Leaf.Part;
  Parcel = Facade.Parcel;
""" + "".join(f"  Alias{index} = Parcel;\n" for index in range(11)) + """function Value: word;
implementation
var sample: Parcel = (2,(3,$4567));
function Value: word;
begin Exit(sample.item.data) end;
end.
""",
    "usefw": """unit UseFw;
interface function Value: word;
implementation
var a: Relay.Item = (1,$89ab);
  b: Facade.Piece;
function Value: word;
begin b := a; Exit(b.data) end;
end.
""",
    "private": """unit Private;
interface
type Name = RecWire.Hidden;
function Value: byte;
implementation
function Value: byte;
begin Exit(1) end;
end.
""",
    "rwshift": PROVIDERS["recwire"].replace("tag: byte", "mark: byte"),
    "fwstale": """unit FwStale;
interface function Value: byte;
implementation
var saved: Facade.Piece;
  changed: RecWire.Part;
function Value: byte;
begin Exit(1) end;
end.
""",
}


def load(monitor, symbols, name, status="DLL LOADED"):
    disk_action(monitor, symbols, symbols["key_load_library"], name + b".RPD", status)


def save(monitor, symbols, name):
    disk_action(monitor, symbols, symbols["key_save_dll"], name + b".RPD", "DLL SAVED")


def build_forwarders(monitor, symbols, full_source):
    enter(monitor, symbols)
    load(monitor, symbols, b"RECWIRE")
    release(monitor, symbols)
    for stem, value in ((b"FACADE", "2346"), (b"LEAF", "2F")):
        build_sample(monitor, symbols, stem + b".PAS")
        run(monitor, value)
        save(monitor, symbols, stem)
        if full_source and stem == b"FACADE":
            assert monitor.memory(symbols["edit_length"], 2) == symbols["source_limit"].to_bytes(2, "little")
            disk_action(monitor, symbols, 0x8A, b"FWSOURCE.PAS", "SOURCE SAVED")
        release(monitor, symbols)
    reject(monitor, symbols, "private")
    run(monitor, "2F")
    build_sample(monitor, symbols, b"RWSHIFT.PAS")
    run(monitor, "1234")
    reject(monitor, symbols, "fwstale")
    run(monitor, "1234")
    print("Native Parse published a qualified alias and a local record that contains it.", flush=True)


def use_forwarders(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"FACADE")
    assert monitor.memory(symbols["module_count"]) == b"\x01"
    run(monitor, "2346")
    release(monitor, symbols)
    run(monitor, "2347")
    load(monitor, symbols, b"LEAF")
    run(monitor, "2F")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
    for stem, value in ((b"RELAY", "4567"), (b"USEFW", "89AB")):
        release(monitor, symbols)
        build_sample(monitor, symbols, stem + b".PAS")
        run(monitor, value)
        save(monitor, symbols, stem)
    if "readyos_token" in symbols:
        resume_launcher(monitor)
    release(monitor, symbols)
    run(monitor, "89AB")
    print("Two-hop aliases compiled and copied with the defining DLL absent.", flush=True)


def cold_reload(monitor, symbols):
    enter(monitor, symbols)
    load(monitor, symbols, b"RELAY")
    assert monitor.memory(symbols["module_count"]) == b"\x01"
    run(monitor, "4567")
    release(monitor, symbols)
    run(monitor, "4567")
    stages = ("module_slots", "current_slot", "module_sum", "module_sum_hi")
    previous = {name: monitor.memory(symbols[name], 1 if i < 2 else 8)
                for i, name in enumerate(stages)}
    load(monitor, symbols, b"DOWNGRADE", "ERROR $06")
    for name, data in previous.items():
        assert monitor.memory(symbols[name], len(data)) == data
    run(monitor, "4567")
    save(monitor, symbols, b"ROUND")
    load(monitor, symbols, b"USEFW")
    run(monitor, "89AB")
    print("Stock-free reload and byte-exact save passed. A checksummed downgrade left the prior DLL live.", flush=True)


def check_wire(payload, symbols, owner):
    version, _, _, annex, rows = directory(payload, symbols)
    expected = {
        "facade": ([b"piece", b"copy", b"parcel"], b"facade"),
        "leaf": ([b"part"], None),
        "relay": ([b"item", b"alias", b"parcel"], b"facade"),
    }
    names, wrapper = expected[owner]
    if owner == "relay":
        names += [f"alias{index}".encode("ascii") for index in range(11)]
    assert [name for name, _ in rows] == names
    assert version in (symbols["object_record_forwarded"], symbols["object_record_forwarded"] + 1)
    if owner != "facade":
        assert version == symbols["object_record_forwarded"] + (owner == "relay"), (owner, version)
    assert rows[0][1] == 1 + 10 * len(names)
    if wrapper:
        assert rows[1][1] == rows[0][1]
        assert rows[2][1] == rows[0][1] + 2 + len(packet(BASE[:1]))
        assert all(offset == rows[2][1] for _, offset in rows[3:])
    for name, offset in rows:
        length = unpack_from("<H", annex, offset)[0]
        actual = annex[offset + 2:offset + 2 + length]
        records = BASE[:1]
        if wrapper and offset == rows[2][1]:
            records = records + [(wrapper.decode("ascii"), "parcel", [("flag", 0), ("item", 2)])]
        assert actual == packet(records), (owner, name, actual)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("provider_disk", type=Path)
    cli.add_argument("--reu", type=int, choices=(128, 1024), default=128)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--cross-products", type=Path, help="reload the objects on the other host")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    if "object_record_forwarded" not in symbols:
        cli.error("Use a --public-record-forwarding build")
    hosted = "readyos_token" in symbols
    sources = dict(SOURCES)
    full_source = hosted and args.reu == 1024
    if full_source:
        sources["facade"] = sources["facade"].rstrip().ljust(symbols["source_limit"])
    standard = environ.get("RP_TEST_STANDARD", "pal")
    tag = f"{'readyos' if hosted else 'standalone'}_{standard}_{args.reu}"

    def publish(monitor, layout):
        build_forwarders(monitor, layout, full_source)

    for test in (publish, use_forwarders, cold_reload):
        test.__name__ += "_" + tag
    companion = frame_companion(symbols) if hosted else standalone_record_companion(symbols)
    stock = [companion]
    if hosted:
        stock.extend([nested_companion(symbols), SCHEMA_COMPILER_FILE, QUALIFIED_COMPILER_FILE])

    with probe_disk(args.products, hosted, companion) as (folder, disk):
        provider = folder / "recwire.rpd"
        disk_command(args.provider_disk, "-read", "recwire.rpd,s", provider)
        disk_command(disk, "-write", provider, "recwire.rpd,s")
        if not hosted:
            disk_command(disk, "-write", args.products / "probe.record", companion)
        install_sources(folder, disk, sources)
        run_monitor(disk, None, symbols, publish, reu_kib=args.reu)
        if full_source:
            source = folder / "fwsource.pas"
            disk_command(disk, "-read", source.name + ",s", source)
            assert source.read_bytes().upper() == (folder / "facade.pas").read_bytes().upper()
            disk_command(disk, "-delete", source.name + ",s")
            print(f"The publisher preserved all {symbols['source_limit']:,} source bytes.", flush=True)
        if args.output:
            # Keep the defining unit on the demo disk for the editor workflow.
            package_disk = folder / "package.d81"
            copyfile(disk, package_disk)
        disk_command(disk, "-delete", "recwire.rpd,s")
        run_monitor(disk, None, symbols, use_forwarders, reu_kib=args.reu)
        files = {"recwire": provider.read_bytes()}
        for name in ("facade", "leaf", "relay"):
            path = folder / (name + ".rpd")
            disk_command(disk, "-read", path.name + ",s", path)
            data = path.read_bytes()
            assert with_object_checksum(data[:-2]) == data
            check_wire(data, symbols, name)
            files[name] = data
        usefw = folder / "usefw.rpd"
        disk_command(disk, "-read", "usefw.rpd,s", usefw)
        files["usefw"] = usefw.read_bytes()
        assert files["usefw"][262:270] == b"usefw\0\0\0"
        print("Compact and full native annexes preserve original unit/type keys and reuse alias offsets.", flush=True)
        for name in (*stock, *(name + ".pas,s" for name in sources), "facade.rpd,s", "leaf.rpd,s"):
            disk_command(disk, "-delete", name)
        invalid = bytearray(files["relay"][:-2])
        invalid[258] -= 2
        path = folder / "downgrade.rpd"
        path.write_bytes(with_object_checksum(invalid))
        disk_command(disk, "-write", path, path.name + ",s")
        run_monitor(disk, None, symbols, cold_reload, reu_kib=args.reu)
        roundtrip = folder / "round.rpd"
        disk_command(disk, "-read", "round.rpd,s", roundtrip)
        assert roundtrip.read_bytes() == files["relay"]
        if args.cross_products:
            other = symbols_for(args.cross_products / "probe.prg")
            other_hosted = "readyos_token" in other
            assert other_hosted != hosted and "object_record_forwarded" in other
            others = frame_companion(other) if other_hosted else standalone_record_companion(other)
            with probe_disk(args.cross_products, other_hosted, others) as (_, other_disk):
                if other_hosted:
                    for name in (others, nested_companion(other), SCHEMA_COMPILER_FILE, QUALIFIED_COMPILER_FILE):
                        disk_command(other_disk, "-delete", name)
                for filename in ("relay.rpd", "usefw.rpd", "downgrade.rpd"):
                    path = folder / filename
                    disk_command(disk, "-read", filename + ",s", path)
                    disk_command(other_disk, "-write", path, filename + ",s")
                cold_reload.__name__ += "_cross"
                run_monitor(other_disk, None, other, cold_reload, reu_kib=args.reu)
                disk_command(other_disk, "-read", "round.rpd,s", roundtrip)
                assert roundtrip.read_bytes() == files["relay"]
            print("The other host loaded and saved the same canonical bytes.", flush=True)
        if args.output:
            use_forwarders.__name__ += "_package"
            run_monitor(package_disk, None, symbols, use_forwarders, reu_kib=args.reu)
            for name, data in files.items():
                path = folder / f"package-{name}.rpd"
                disk_command(package_disk, "-read", name + ".rpd,s", path)
                assert path.read_bytes() == data, name
            copyfile(package_disk, args.output)
            print("Both source and canonical DLLs are available on the packaged disk.", flush=True)


if __name__ == "__main__":
    main()
