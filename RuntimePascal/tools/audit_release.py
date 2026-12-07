"""Validate the distributable D81s and the tracked publication paths."""

import hashlib
from pathlib import Path
import re
import subprocess


PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parent
DESKTOP_DISK = "runtimepascal-desktop-preview.d81"
DISKS = {
    "runtimepascal.d81": "75ee01091e49c24ee0ac9f7eea68138b68772def8450d8ec39c4d869a4b5b137",
    "module-session.d81": "ebb227266c8bfae20ec7c548c8e1de19d75a1d6d8a96bdcdbeac8bbfc145f5da",
    DESKTOP_DISK: "7c0d3c06918c7824d0e3a77d4c8eda27610c16d882e3a9202c9fe2ce3de50541",
}
PROGRAMS = set("PREBOOT SHOWCFG BOOT LAUNCHER RTPASCAL RPSTAND".split())
STOCK = set("""APPS.CFG RPTOOLS RPCMPZ RPNEST2 RPSCOMP RPSCOMN RPTYPE RPNABI RPRSTJ
RPSLINK RPCATS RPCATH RPMACR RPPARH RPVALH RPVALEH RPCLH RPSCAN RPSCNR RPSIGN RPAVS
RPAVH RPINDS RPINDH RPARRS RPARRH RPAGGS RPAGLS RPAGGH RPAGLH RPSAGH""".split())
DESKTOP_STOCK = set("""APPS.CFG RPCMPD RPTOOLS RPEDIT RPEDITH RPEXPH RPEXPS RPINPH RPINSH
RPMENH RPMENU RPPASCH RPPASCS RPPRJH RPPRJS RPREUBH RPREUBS RPREUHH RPREUHS RPWORKH RPWORKS""".split())
DLLS = set("A.RPD B.RPD C.RPD D.RPD CHECKD.RPD".split())
PRIVATE = re.compile(
    rb"/Users/[A-Za-z0-9_.-]+/|/home/[A-Za-z0-9_.-]+/|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    rb"|\bgh[pousr]_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{30,}\b"
    rb"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bxox[baprs]-[A-Za-z0-9-]{18,}\b"
    rb"|\bsk-(?:proj-)?[A-Za-z0-9_-]{30,}\b|\bAIza[A-Za-z0-9_-]{35}\b"
)
EXAMPLE_NAME = re.compile(r"[A-Z0-9_-]{1,12}\.(?:PAS|MAC)")
DESKTOP_EXAMPLE_NAME = re.compile(r"[A-Z0-9_-]{1,12}\.(?:PAS|MAC|ASM|RPA)")
SOURCE_SUFFIXES = {".asm", ".inc", ".py", ".patch", ".pas", ".mac", ".rpa", ".md", ".png", ".svg", ".txt"}
SOURCE_FOLDERS = {"src", "tools", "build_support", "tests", "examples", "screenshots", "docs", "third_party",
                  "appimage", "applib", "ui"}
BENCHMARK_DIR = Path("benchmarks/moddouble")
BENCHMARK_SUFFIXES = {".bas", ".c", ".h", ".ini", ".json", ".ras", ".tru", ".trse"}


def entries(image):
    def sector(track, number):
        if not (1 <= track <= 80 and 0 <= number < 40):
            raise ValueError(f"Invalid D81 sector {track}/{number}")
        start = ((track - 1) * 40 + number) * 256
        return image[start:start + 256]

    track, number = sector(40, 0)[:2]
    visited = set()
    files = {}
    while track:
        if (track, number) in visited:
            raise ValueError("D81 directory cycle")
        visited.add((track, number))
        directory = sector(track, number)
        for offset in range(0, 256, 32):
            file_type = directory[offset + 2]
            if not file_type & 7:
                continue
            name = directory[offset + 5:offset + 21].rstrip(b"\xa0").decode("ascii")
            if not file_type & 128 or name in files:
                raise ValueError(f"Unclosed or duplicate D81 entry {name}")
            files[name] = file_type & 7
        track, number = directory[:2]
    return files


def verify_disks():
    for name, checksum in DISKS.items():
        body = (PROJECT / "releases" / name).read_bytes()
        if len(body) != 819200 or hashlib.sha256(body).hexdigest() != checksum:
            raise ValueError(f"Release size or checksum differs for {name}")
        if PRIVATE.search(body):
            raise ValueError(f"Private path or credential pattern inside {name}")
        files = entries(body)
        stock = DESKTOP_STOCK if name == DESKTOP_DISK else STOCK
        example_name = DESKTOP_EXAMPLE_NAME if name == DESKTOP_DISK else EXAMPLE_NAME
        allowed_dlls = DLLS if name == "module-session.d81" else set()
        required = {**dict.fromkeys(PROGRAMS, 2), **dict.fromkeys(stock | allowed_dlls, 1)}
        if any(files.get(item) != kind for item, kind in required.items()):
            raise ValueError(f"Missing boot, stock or demo file in {name}")
        if any(not example_name.fullmatch(item) or files[item] != 1 for item in files.keys() - required.keys()):
            raise ValueError(f"Unexpected file in {name}")


def verify_publication():
    roots = ("RuntimePascal/", "DOCS/runtimepascal/", "DOCS/downloads/runtimepascal")
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO).decode().split("\0")
    for name in tracked:
        if not name.startswith(roots):
            continue
        path = Path(name)
        if {part.lower() for part in path.parts} & {"agentworking", "agentsworking", "build", "local", "__pycache__"}:
            raise ValueError(f"Non-public Runtime Pascal path {name}")
        if name.startswith("RuntimePascal/"):
            relative = path.relative_to("RuntimePascal")
            root_file = str(relative) in {"Makefile", "README.md", ".gitignore"}
            code_or_doc = relative.parts[0] in SOURCE_FOLDERS and path.suffix in SOURCE_SUFFIXES
            benchmark = relative.parent == BENCHMARK_DIR and (
                path.suffix in SOURCE_SUFFIXES | BENCHMARK_SUFFIXES or path.name == "moddouble.d64"
            )
            release = relative.parent == Path("releases") and path.name in DISKS
            if not (root_file or code_or_doc or benchmark or release):
                raise ValueError(f"Path outside the Runtime Pascal source/release allowlist: {name}")
        if PRIVATE.search((REPO / path).read_bytes()):
            raise ValueError(f"Private path or credential pattern in {name}")


if __name__ == "__main__":
    verify_disks()
    verify_publication()
    print("Runtime Pascal publication audit passed: approved disk directories, release hashes and tracked paths.")
