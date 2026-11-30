"""Package a Runtime Pascal launch disk from ReadyOS Precog 0.5 boot files."""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_EXAMPLES = ("a", "b", "c", "d", "d2", "variables", "heapvars", "flow", "loopjump", "chars", "logic",
                   "arraymem", "indexed", "byteidx", "seeded", "wordpage", "pageinit",
                   "arrmath", "arrcall", "counted", "casedemo", "flagdemo", "guard", "gateuse", "bulk", "wide",
                   "actions", "actionrun", "exits", "exituse", "locals", "localuse",
                   "shared", "shareuse", "panel", "paneluse", "textdemo", "copydemo",
                   "strcmp", "joindemo", "strops", "usestr", "mailbox", "sendmail", "matchstr", "trymatch",
                   "wrapstr", "trywrap", "chrfmt", "chrrun", "ptrread", "ptrput", "ptrcheck", "ptrarray",
                   "ptrfield", "ptrrow", "ptralias",
                   "ptrsink", "ptrrelay", "ptrarg", "frameptr", "nestptr",
                   "typedemo", "typeuse",
                   "aliasarr", "records", "reccall", "recinit", "recordar", "rowseed", "callmany",
                   "subtract", "checkd", "termpage", "stmtpage", "native", "natpas", "asmuse", "asmaddr", "asmbranch", "asmnear", "asmmac", "asmctl", "asmlib", "asmdsp", "datatab", "triminit", "trimuse",
                   "asmframe", "abimath", "asmcall", "abicall", "asmstate", "asmxvar",
                   "asmrefs", "refuse", "asmptr", "asmagg", "refops", "ownpoint", "ownagg", "owncells", "asmbuf", "ownrec", "stackptr", "ownrows")
BASE = ROOT / "local" / "readyos-v0.5-d81.d81"


def package(base, output, app, standalone=None):
    base, output, app = (path.resolve() for path in (base, output, app))
    if standalone is not None:
        standalone = standalone.resolve()
    if output in (base, app, standalone):
        raise ValueError("Output must differ from the input disk and PRGs")
    if not base.is_file() or app.read_bytes()[:2] != b"\x00\x10":
        raise ValueError("Expected a Precog D81 and a PRG that loads at $1000")
    if standalone is not None and standalone.read_bytes()[:2] != b"\x01\x08":
        raise ValueError("Expected a standalone PRG that loads at $0801")

    def drive(*args):
        process = subprocess.run([os.environ.get("C1541", "c1541"), *map(str, args)],
                                 text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if process.returncode:
            raise RuntimeError(process.stdout)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="rp-d81-") as folder:
        stage = Path(folder)
        image = stage / "launch.d81"
        catalog = stage / "apps.cfg"
        drive(base, "-read", "apps.cfg,s", catalog)
        system, marker, _ = catalog.read_bytes().partition(b"[APPS]\r")
        if not marker or b"RUNAPPFIRST=\r" not in system:
            raise ValueError("Base disk does not have the expected Precog launch catalog")
        system = system.replace(b"RUNAPPFIRST=\r", b"RUNAPPFIRST=RTPASCAL\r")
        catalog.write_bytes(system + marker + b"8:RTPASCAL:RUNTIME PASCAL\r"
                            b"NATIVE PASCAL COMPILER AND LIBRARY\r")
        drive("-format", "runtimepascal,rp", "d81", image)
        for name in ("preboot", "showcfg", "boot", "launcher"):
            staged = stage / name
            drive(base, "-read", f"{name},p", staged)
            drive(image, "-write", staged, name)
        drive(image, "-write", catalog, "apps.cfg,s")
        source_files = [f"{name}.pas" for name in SOURCE_EXAMPLES] + ["sample.mac"]
        for filename in source_files:
            source = stage / filename
            source.write_bytes((ROOT / "examples" / filename).read_bytes().replace(b"\n", b"\r"))
            drive(image, "-write", source, filename + ",s")
        drive(image, "-write", app, "rtpascal")
        if standalone is not None:
            drive(image, "-write", standalone, "rpstand")
        image.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--app", type=Path, default=ROOT / "build/runtimepascal-readyos.prg")
    parser.add_argument("--output", type=Path, default=ROOT / "build/runtimepascal-readyos.d81")
    parser.add_argument("--standalone", type=Path)
    args = parser.parse_args()
    package(args.base, args.output, args.app, args.standalone)
    print(args.output)
