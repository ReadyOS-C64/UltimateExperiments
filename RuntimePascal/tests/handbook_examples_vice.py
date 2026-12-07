"""Exercise the complete handbook listings and linked compiler examples."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import re

from acceptance_vice import enter, release, run, run_export
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for
from workshop_vice import PROFILES, select


CODE_BLOCK = re.compile(r"^"+chr(96)*3+r"(?:pascal|asm)\n(.*?)^"+chr(96)*3, re.MULTILINE | re.DOTALL)
UNIT_HEADER = re.compile(r"^\s*(?:assembly\s+)?unit\s+([a-z0-9_]+)\s*;", re.IGNORECASE)


def handbook_listings():
    listings = {}
    for page in sorted((ROOT / "docs").rglob("*.md")):
        for listing in CODE_BLOCK.findall(page.read_text()):
            header = UNIT_HEADER.match(listing)
            if not header:
                continue
            if not listing.rstrip().lower().endswith("end."):
                raise ValueError(f"Incomplete unit listing in {page}: {header[1]}")
            key = (str(page.relative_to(ROOT / "docs")), header[1].upper())
            if key in listings:
                raise ValueError(f"Multiple complete listings for {key}")
            listings[key] = listing
    return listings


class Lab:
    def __init__(self, monitor, symbols, files):
        self.monitor = monitor
        self.symbols = symbols
        self.files = files
        self.checked = set()

    def build(self, filename, unit, *, error=None):
        disk_action(self.monitor, self.symbols, 0x89, filename.encode("ascii"), "SOURCE LOADED")
        self.monitor.keyboard(b"\x85")
        if error is None:
            self.monitor.wait_for(f"UNIT {unit}", last_line=True)
        else:
            self.monitor.wait_for(f"ERROR ${error:02X}")
        status = self.monitor.memory(self.symbols["last_error"])[0]
        assert status == (error or 0), (filename, status)

    def listing(self, page, unit, *, error=None):
        key = (page, unit)
        self.build(self.files[key], unit, error=error)
        self.checked.add(key)

    def sample(self, name, unit=None):
        self.build(name + ".PAS", unit or name)

    def run(self, value):
        run(self.monitor, value)

    def export(self, name, expected, *arguments):
        run_export(self.monitor, self.symbols, name.encode("ascii") + b"\r", expected,
                   arguments=tuple(argument.encode("ascii") + b"\r" for argument in arguments))

    def select(self, unit):
        select(self.monitor, self.symbols, unit)


def introduction(lab):
    lab.listing("tutorial/01-editor.md", "A")
    lab.run("0A")
    lab.listing("tutorial/03-pascal.md", "WIDTH")
    lab.run("0101")
    lab.listing("reference/pascal.md", "COUNTER")
    lab.run("0101")
    release(lab.monitor, lab.symbols)
    lab.run("0102")

    lab.listing("reference/pascal.md", "ACTIONS")
    lab.export("ADD", "PROCEDURE COMPLETE", "0100")
    lab.export("READ", "RESULT $0100")
    for page in ("reference/assembly.md", "guide.md", "tutorial/07-assembly.md"):
        lab.listing(page, "NATIVE")
        lab.run("2A")

    page = "reference/diagnostic-labs.md"
    lab.listing(page, "SHARELAB")
    lab.run("0019")
    lab.export("SHARE", "RESULT $0014", "5")
    lab.export("SHRAE", "ERROR $13 0000")
    lab.export("SHARE", "ERROR $08 0000", "G")
    lab.export("SHARE", "ERROR $10 0000", "0")
    lab.run("0019")

    lab.listing(page, "SCOPELAB")
    lab.run("0000")
    lab.build("AMBIG.PAS", "SCOPELAB", error=0x14)
    lab.run("0000")
    lab.build("NOUSELAB.PAS", "SCOPELAB", error=0x15)
    lab.run("0000")

    lab.listing(page, "STAIR", error=7)
    lab.build("STAIR2.PAS", "STAIR")
    lab.run("000A")


def calls(lab):
    for unit in ("A", "B", "C", "D", "CHECKD"):
        lab.build(f"{unit}.PAS", unit)
    lab.run("40")
    lab.listing("guide.md", "D")
    lab.run("21")
    lab.select("CHECKD")
    lab.run("42")

    page = "architecture/calling.md"
    lab.listing(page, "MATH")
    lab.listing(page, "BRIDGE")
    lab.run("FFEC")
    lab.build("ABICALL.PAS", "CALLER")
    lab.run("FFED")


def types(lab):
    page = "tutorial/05-contracts.md"
    lab.listing(page, "ARRLIB")
    lab.run("0041")
    lab.listing(page, "ARRUSE")
    lab.run("0042")
    lab.build("ARRLIB2.PAS", "ARRLIB")
    lab.select("ARRUSE")
    lab.run("0052")
    lab.build("ARRBAD.PAS", "ARRLIB", error=4)
    release(lab.monitor, lab.symbols)
    lab.run("0052")

    lab.listing(page, "MIXLIB")
    lab.listing(page, "MIXUSE")
    lab.run("0003")
    lab.build("MIXUSE2.PAS", "MIXUSE")
    lab.run("0002")
    lab.listing("architecture/calling.md", "ORDLOCAL")
    lab.run("0101")
    lab.listing("architecture/library.md", "BUFFER")
    lab.run("BEEF")
    lab.build("BUFBAD.PAS", "BUFFER")
    lab.monitor.keyboard(b"\x86")
    lab.monitor.wait_for("ERROR $0F 0000", last_line=True)
    lab.build("FRAME64.PAS", "BIGFRAME")
    lab.run("1234")
    lab.run("1234")
    lab.build("FRAME65.PAS", "BIGFRAME", error=3)
    lab.run("1234")


def project(lab):
    for unit in ("GRID", "ROWREAD", "VIEWGRID", "NATIVE", "ASMUSE"):
        lab.build(f"{unit}.PAS", unit)
    lab.listing("tutorial/09-capstone.md", "SESSION")
    lab.run("1255")


def signed_examples(lab):
    lab.build("CASERNG.PAS", "CASERNG")
    lab.run("0403")
    lab.build("HBCASE.PAS", "CASERNG", error=2)
    lab.run("0403")
    lab.build("RNGUSE.PAS", "RNGUSE")
    lab.run("0404")

    lab.build("INDEXLIB.PAS", "INDEXLIB")
    lab.build("INDEXUSE.PAS", "INDEXUSE")
    lab.run("246A")
    lab.build("INDEXV2.PAS", "INDEXLIB")
    lab.select("INDEXUSE")
    lab.run("346A")

    lab.build("TXTINDEX.PAS", "TXTINDEX")
    lab.run("0127")
    lab.build("IDXCALL.PAS", "IDXCALL")
    lab.run("0227")
    lab.build("SAVERES.PAS", "SAVERES")
    lab.run("0401")
    lab.build("SAVRUSE.PAS", "SAVRUSE")
    lab.run("0402")


def scalar_examples(lab):
    lab.sample("ORDLIB")
    for caller in ("ORDUSE", "ORDSWCH"):
        lab.sample(caller)
        lab.run("1234")
    lab.sample("ORDLIB2", "ORDLIB")
    for caller in ("ORDUSE", "ORDSWCH"):
        lab.select(caller)
        lab.run("00FF")

    lab.sample("ORDOWN")
    lab.export("PEEK", "RESULT $0101")
    lab.export("PUT", "RESULT $0102", "0102")
    lab.export("PUT", "ERROR $1A 0000", "0103")
    lab.export("PEEK", "RESULT $0102")
    lab.sample("ORDCALL")
    lab.run("2302")


def arithmetic_examples(lab):
    lab.listing("reference/pascal.md", "BATCH")
    lab.run("1F08")
    lab.export("FULL", "RESULT $001F", "20")
    lab.export("SPARE", "RESULT $0008", "20")
    lab.export("FULL", "ERROR $10 0000", "0")
    lab.export("SPARE", "ERROR $10 0000", "0")
    lab.export("ADJUST", "RESULT $FFFB", "C")

    for name, error in (("BZERO.PAS", 0x10), ("BRADIX.PAS", 2), ("BDIGIT.PAS", 2),
                        ("BHEX.PAS", 2), ("BWORD.PAS", 3), ("BHEXLIM.PAS", 3),
                        ("BBYTE.PAS", 3), ("BLONG.PAS", 3), ("BUNDER.PAS", 2), ("BSIGN.PAS", 2)):
        lab.build(name, "BATCH", error=error)
        lab.run("1F08")

    lab.sample("BRUNZERO", "BATCH")
    lab.export("FULL", "ERROR $10 0000", "20")
    lab.sample("BMODZERO", "BATCH")
    lab.export("SPARE", "ERROR $10 0000", "20")
    lab.sample("BGROUP", "BATCH")
    lab.export("ADJUST", "RESULT $7FFB", "C")
    lab.sample("BCHAIN", "BATCH")
    lab.export("ADJUST", "RESULT $000F", "C")
    lab.sample("BWRAP", "BATCH")
    lab.run("0001")


def named_text_examples(lab):
    for name, value in (("TXTCONST", "0306"), ("TXTCALL", "0306"),
                        ("TXTINIT", "0303"), ("INITCALL", "0303")):
        lab.sample(name)
        lab.run(value)


def retained_scalar_examples(lab):
    lab.sample("RESPTR")
    lab.sample("RESPUSE")
    lab.run("007B")
    release(lab.monitor, lab.symbols)
    lab.run("01C8")
    for name, value in (("RESOPS", "00C9"), ("PASSLOC", "004D")):
        lab.sample(name, "RESPTR")
        lab.select("RESPUSE")
        lab.run(value)
    lab.sample("PTRTAKE")
    lab.sample("PASSEXT", "RESPTR")
    lab.select("RESPUSE")
    lab.run("0058")


def retained_record_examples(lab):
    lab.sample("RECOPS")
    lab.sample("RECOPUSE")
    lab.run("1201")
    lab.sample("RECVAL", "RECOPS")
    lab.select("RECOPUSE")
    lab.run("4321")
    lab.sample("RECPCOPY")
    lab.run("5678")

    lab.sample("RECEQ")
    lab.sample("RECQUSE")
    lab.run("CAFE")
    lab.sample("RECQTWIN")
    lab.sample("RECQCALL")
    lab.run("D173")
    lab.sample("RECQNILP", "RECQTWIN")
    lab.select("RECQCALL")
    lab.run("0123")


def forward_record_examples(lab):
    lab.sample("RECVAL", "RECOPS")
    lab.sample("RECOPUSE")
    lab.run("4321")
    lab.sample("RECTAKE")
    lab.sample("RECPASS", "RECOPS")
    lab.select("RECOPUSE")
    lab.run("6543")


def offset_pointer_examples(lab):
    lab.sample("PTRARRAY")
    lab.run("1235")
    lab.sample("BADCAP", "PTRARRAY")
    lab.export("VALUE", "ERROR $16 0000")

    lab.sample("GRID")
    lab.sample("CALLIDX")
    lab.run("246A")

    lab.sample("IXREAD")
    lab.sample("ASMINDEX")
    lab.sample("IXUSE")
    lab.run("246A")
    lab.select("ASMINDEX")
    lab.export("NARROW", "RESULT $4D")
    lab.export("BOUNDS", "ERROR $17 0000")
    lab.export("KEEP", "RESULT $7654")


def diagnostic_examples(lab):
    monitor, symbols = lab.monitor, lab.symbols
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $05 0000", last_line=True)
    monitor.keyboard(b"\x87")
    monitor.wait_for("SOURCE CLEARED", last_line=True)
    monitor.keyboard(bytes([symbols["key_reload_source"]]))
    monitor.wait_for("ERROR $12 0000", last_line=True)
    disk_action(monitor, symbols, 0x8a, b"EMPTY.PAS", "ERROR $0D")
    disk_action(monitor, symbols, 0x89, b"A.PAS", "SOURCE LOADED")
    disk_action(monitor, symbols, 0x8a, b"A.PAS", "ERROR $0E")

    page = "reference/diagnostic-labs.md"
    lab.listing(page, "POOLLAB")
    lab.export("TAKE", "RESULT $0101", "0100")
    lab.run("1234")
    lab.export("PEEK", "RESULT $1234", "0101", "00FE")
    lab.export("PEEK", "ERROR $0B 0000", "0101", "00FF")
    lab.export("TAKE", "ERROR $0B 0000", "0")
    lab.run("1234")
    last_slot = 7 if "readyos_token" in symbols else 8
    for slot in range(2, last_slot + 1):
        lab.export("TAKE", f"RESULT ${0x100 + slot:04X}", "0100")
    lab.export("TAKE", "ERROR $09 0000", "0100")
    release(monitor, symbols)
    lab.export("PEEK", "RESULT $1234", "0101", "00FE")
    lab.export("DROP", "RESULT $0001", "0101")
    lab.export("PEEK", "ERROR $0A 0000", "0101", "00FE")
    lab.export("TAKE", "RESULT $0201", "0100")
    lab.export("PEEK", "RESULT $1234", "0201", "00FE")
    lab.export("PEEK", "ERROR $0A 0000", "0101", "00FE")

    lab.listing(page, "FRMCHECK")
    lab.run("0063")
    lab.export("BOUNDS", "ERROR $16 0000")
    lab.export("STACK", "ERROR $18 0000")
    lab.run("0063")

    lab.listing(page, "LOADLAB")
    lab.run("1234")
    lab.build("LOADBAD.PAS", "LOADLAB", error=0x19)
    monitor.wait_for("ERROR $19 0000", last_line=True)
    lab.run("1234")

    lab.listing("reference/providers.md", "BYTEGATE")
    lab.export("LAST", "RESULT $00")
    lab.run("A5")
    lab.export("NARROW", "ERROR $16 0000", "0100")
    lab.export("LAST", "RESULT $A5")
    lab.export("BADSHAPE", "ERROR $16 0000")
    release(monitor, symbols)
    lab.export("LAST", "RESULT $A5")


def edit(text, old, new):
    if old not in text:
        raise ValueError(f"Exercise edit no longer matches its handbook listing: {old!r}")
    return text.replace(old, new)


def variants(listings):
    scope = listings["reference/diagnostic-labs.md", "SCOPELAB"]
    stair = listings["reference/diagnostic-labs.md", "STAIR"]
    diagnostics = (ROOT / "docs/reference/diagnostic-labs.md").read_text()
    loop = next(block for block in CODE_BLOCK.findall(diagnostics) if block.startswith("function Total"))
    fixed_stair = re.sub(r"(?ms)^function Total\b.*?^end;\n", loop, stair, count=1)
    array = listings["tutorial/05-contracts.md", "ARRLIB"]
    changed = edit(array, "Arg[7] := 4", "Arg[7] := 5")
    shifted = edit(edit(changed, "[7..9]", "[6..8]"), "[7]", "[6]")
    frame = (ROOT / "examples/bigframe.pas").read_text()
    case_ranges = (ROOT / "examples/caserng.pas").read_text()
    pointer = (ROOT / "examples/ptrarray.pas").read_text()
    return {
        "AMBIG.PAS": edit(scope, "State.Read() + Far.Read()", "Read()"),
        "NOUSELAB.PAS": edit(scope, "uses State, Far;", "uses State, Missing;"),
        "STAIR2.PAS": fixed_stair,
        "ARRLIB2.PAS": changed,
        "ARRBAD.PAS": shifted,
        "MIXUSE2.PAS": edit(listings["tutorial/05-contracts.md", "MIXUSE"], " = (2)", " = (1)"),
        "BUFBAD.PAS": edit(listings["architecture/library.md", "BUFFER"], "Buf.Write(510, $BEEF)", "Buf.Write(511, $BEEF)"),
        "FRAME64.PAS": edit(edit(frame, "= 50", "= 64"), "..50]", "..64]"),
        "FRAME65.PAS": edit(edit(frame, "= 50", "= 65"), "..50]", "..65]"),
        "HBCASE.PAS": edit(case_ranges, "0..9:", "0..9, 256:"),
        "BADCAP.PAS": edit(pointer, "first: word = 4", "first: word = 7"),
    }


def arithmetic_variants(batch):
    return {
        "BZERO.PAS": edit(batch, "Chunk = %100000", "Chunk = 32 div 0"),
        "BRUNZERO.PAS": edit(batch, "Total div Size", "32 div 0"),
        "BMODZERO.PAS": edit(batch, "Total mod Size", "32 mod 0"),
        "BGROUP.PAS": edit(batch, "-N div 2 + 1", "(-N) div 2 + 1"),
        "BCHAIN.PAS": edit(batch, "-N div 2 + 1", "N - 3 - 2 + 4 * 2"),
        "BRADIX.PAS": edit(batch, "%100000", "% 100000"),
        "BDIGIT.PAS": edit(batch, "%100000", "%100002"),
        "BHEX.PAS": edit(batch, "%100000", "$20G"),
        "BWORD.PAS": edit(batch, "Total = 1000", "Total = 65536"),
        "BHEXLIM.PAS": edit(batch, "Total = 1000", "Total = $10000"),
        "BBYTE.PAS": edit(batch, "Chunk = %100000", "Chunk: byte = $100"),
        "BWRAP.PAS": edit(edit(batch, "Chunk = %100000", "Chunk: byte = $FF + 2"),
                         "Full(Chunk) * $100 + Spare(Chunk)", "Chunk"),
        "BLONG.PAS": edit(batch, "Chunk", "VeryLongX"),
        "BUNDER.PAS": edit(batch, "Chunk", "_Chunk"),
        "BSIGN.PAS": edit(batch, "-N div 2 + 1", "N + -1"),
    }


def stage_disk(seed_disk, folder, name, fixtures):
    disk = folder / name
    copyfile(seed_disk, disk)
    for filename, source in fixtures.items():
        file = folder / filename.lower()
        file.write_text(source)
        disk_command(disk, "-write", file, file.name + ",s")
    return disk


def replay(products, seed_disk, profile, standard, reu_kib, *, trap_iec=False):
    host, default_memory = PROFILES[profile]
    symbols = symbols_for(products / host / "probe.prg")
    cached = "stock_cache_enabled" in symbols
    memory = reu_kib if reu_kib is not None else (max(256, default_memory) if cached else default_memory)
    if cached and (profile == "bankless" or memory < 256):
        raise SystemExit("Select standalone or backed with at least 256 KiB for a boot-time cache disk.")
    log_dir = ROOT / "build/handbook-listings" / f"{'cache-' if cached else ''}{profile}-{standard}-{memory}"
    log_dir.mkdir(parents=True, exist_ok=True)
    vice_args = (f"-{standard}", "+drive8truedrive", "-trapdevice8") if trap_iec else (f"-{standard}",)

    listings = handbook_listings()
    filenames = {key: f"BOOK{index:02}.PAS" for index, key in enumerate(listings, start=1)}
    batch_key = ("reference/pascal.md", "BATCH")
    diagnostic_page = "reference/diagnostic-labs.md"
    diagnostic_keys = {(diagnostic_page, unit) for unit in ("POOLLAB", "FRMCHECK", "LOADLAB")}
    diagnostic_keys.add(("reference/providers.md", "BYTEGATE"))
    focused = diagnostic_keys | {batch_key}
    with TemporaryDirectory(prefix="rp-handbook-listings-") as directory:
        folder = Path(directory)
        fixtures = {filenames[key]: source for key, source in listings.items() if key not in focused}
        starter = stage_disk(seed_disk, folder, "starter.d81", fixtures | variants(listings))
        # Give sections with their own handwritten variants room in the demo disk directory.
        batch = listings[batch_key]
        arithmetic = stage_disk(seed_disk, folder, "arithmetic.d81",
                                {filenames[batch_key]: batch} | arithmetic_variants(batch))
        diag_fixtures = {filenames[key]: listings[key] for key in sorted(diagnostic_keys)}
        diag_fixtures["LOADBAD.PAS"] = edit(listings[diagnostic_page, "LOADLAB"],
                                           ".loadref Cells, #0", ".loadvar Cells")
        diagnostic = stage_disk(seed_disk, folder, "diagnostic.d81", diag_fixtures)

        def run_section(task):
            section, starter_disk = task

            def exercise(monitor, symbols):
                enter(monitor, symbols)
                lab = Lab(monitor, symbols, filenames)
                section(lab)
                checked.update(lab.checked)

            checked = set()
            exercise.__name__ = section.__name__
            disk = folder / f"{section.__name__}.d81"
            copyfile(starter_disk, disk)
            run_monitor(disk, None, symbols, exercise, reu_kib=memory,
                        vice_args=vice_args, log_directory=log_dir)
            return checked

        sections = (introduction, calls, types, project, signed_examples,
                    scalar_examples, named_text_examples, retained_scalar_examples,
                    retained_record_examples, forward_record_examples, offset_pointer_examples)
        tasks = [(section, starter) for section in sections]
        tasks.extend(((arithmetic_examples, arithmetic), (diagnostic_examples, diagnostic)))
        with ThreadPoolExecutor(max_workers=2) as executor:
            checked = set().union(*executor.map(run_section, tasks))
    missing = set(listings) - checked
    if missing:
        raise SystemExit("Untested complete handbook listings: " + repr(sorted(missing)))
    print(f"{profile} {standard.upper()} {memory} KiB passed all {len(checked)} complete handbook "
          "listings and the linked feature checks.", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--disk", type=Path)
    cli.add_argument("--profile", choices=PROFILES, default="standalone")
    cli.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    cli.add_argument("--reu-kib", type=int)
    cli.add_argument("--trap-iec", action="store_true", help="use VICE's accelerated disk channel")
    args = cli.parse_args()
    replay(args.products, args.disk or args.products / "runtimepascal.d81",
           args.profile, args.standard, args.reu_kib, trap_iec=args.trap_iec)
