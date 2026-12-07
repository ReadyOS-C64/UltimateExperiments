"""Cross-check the handbook indexes against compiler tables and shipped sources."""

from pathlib import Path
import re

from audit_release import entries


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "docs/reference"
SOURCE = ROOT / "src"


def section(path, start, end):
    return path.read_text().split(start, 1)[1].split(end, 1)[0]


def require(expected, documented, description):
    missing = expected - documented
    if missing:
        raise SystemExit(f"Missing {description}: {', '.join(sorted(missing))}")
    print(f"{len(expected)} {description} covered")


def vocabulary():
    syntax = REFERENCE / "syntax.md"
    words = section(SOURCE / "parser.asm", "\nkeywords:\n", "\n!if *-keywords")
    parser_words = set(re.findall(r"(?m)^key_([a-z]+)[: ]", words))
    parser_words.update(("assembly", "exit", "length", "ord", "result", "step"))
    word_index = section(syntax, "## Pascal word index", "## Match punctuation")
    require(parser_words, set(re.findall(r"`([a-z]+)`", word_index.lower())), "Pascal words")

    abi = section(SOURCE / "asmabi.asm", "\n.names:\n", "\n.entries_lo:")
    macro = section(SOURCE / "asmmacrocontrol.asm", "\nmacro_control_names:\n", "\nmacro_control_names_end:")
    layout = (SOURCE / "asmlayout.asm").read_text()
    middle = re.search(r'\.branch_mid: !text "([a-z]+)"', layout)[1]
    end = re.search(r'\.branch_end: !text "([a-z]+)"', layout)[1]
    branches = {"bcc", "bcs", "beq", "bmi", "bne", "bpl", "bvc", "bvs"}
    if {"b" + a + b for a, b in zip(middle, end)} != branches:
        raise SystemExit("Relaxable branch table differs from the NMOS branch set")
    directives = set(re.findall(r'"([a-z]+)"', abi + macro)) | branches
    directives.update(("byte", "word", "endroutine", "enddata", "prepbool"))
    directive_index = section(syntax, "## Native Assembly directive index", "\0")
    require(directives, set(re.findall(r"`\.([a-z]+)`", directive_index)), "Assembly directives")


def controls_and_diagnostics():
    editor = (REFERENCE / "editor.md").read_text()
    main = (SOURCE / "main.asm").read_text()
    controls = {
        f"Ctrl-{chr(64 + int(code))}" for code in re.findall(r"(?m)^key_\w+ = (\d+)$", main)
    }
    controls.update(f"F{number}" for number in range(1, 9))
    controls.add("Ctrl-B")
    table_keys = set(re.findall(r"(?m)^\| (F[1-8]|Ctrl-[A-Z]) (?:\||or)", editor))
    require(controls, table_keys, "shell and editor shortcut names")

    statuses = {f"{int(code):02X}" for code in re.findall(r"(?m)^err_\w+ = (\d+)", main)}
    statuses.add("1A")  # The signed ordinal build appends err_ordinal_range.
    exercise_row = r"(?m)^\| `\$([0-9A-F]{2})` \| [^|]+ \| \[[^\]\n]+\]\(([^()\n]+)\) \|$"
    exercise_rows = re.findall(exercise_row, editor)
    exercises = dict(exercise_rows)
    if len(exercise_rows) != len(exercises):
        raise SystemExit("Duplicate status code exercise")
    for code, target in exercises.items():
        if not (REFERENCE / target.partition("#")[0]).is_file():
            raise SystemExit(f"Missing exercise page for status ${code}: {target}")
    require(statuses, set(exercises), "status codes with linked exercises")


def opcode_forms():
    modes = ("Implied", "A", "#", "zp", "zp,X", "zp,Y", "abs", "abs,X", "abs,Y",
             "(abs)", "(zp,X)", "(zp),Y", "rel")
    source = (SOURCE / "asmopcodes.asm").read_text()
    expected = set()
    for count, mnemonic, entries in re.findall(r'!byte (\d+) : !text "([a-z]{3})" : !byte ([^\n]+)', source):
        fields = entries.split(",")
        if len(fields) != int(count) * 2:
            raise SystemExit(f"Invalid opcode row for {mnemonic}")
        expected.update((mnemonic.upper(), modes[int(mode)], value.upper())
                        for mode, value in zip(fields[::2], fields[1::2]))

    table = section(REFERENCE / "instruction-set.md", "## Opcode bytes by mnemonic",
                    "## Follow an opcode in an existing DLL")
    documented = []
    for mnemonic, entries in re.findall(r"(?m)^\| `([A-Z]{3})` \| (.+) \|$", table):
        for entry in entries.split(" · "):
            mode, value = entry.rsplit(" ", 1)
            documented.append((mnemonic, mode, value.strip("`")))
    if len(documented) != len(set(documented)):
        raise SystemExit("Duplicate documented opcode form")
    missing, extra = expected - set(documented), set(documented) - expected
    if missing or extra:
        raise SystemExit(f"Opcode table differs from encoder. Missing {sorted(missing)}, extra {sorted(extra)}")
    print(f"{len(expected)} opcode forms and bytes match the encoder")


def provider_entries():
    groups = (SOURCE / "providernames.asm").read_text()
    names = section(SOURCE / "providernames.asm", "\nprovider_names:\n", "\n!if *-provider_names")
    namespaces = re.findall(r"(?:!byte '([a-z])'\s+)?!text \"([a-z]+)\"", names)
    sizes = [int(size) for size in re.search(r"provider_group_count: !byte ([0-9,]+)", groups)[1].split(",")]
    functions = section(SOURCE / "providers.asm", "\nprovider_functions:\n", "\n!if *-provider_functions")
    entries = re.findall(r'"([a-z]+)"', functions)
    if len(namespaces) != len(sizes) or sum(sizes) != len(entries):
        raise SystemExit("Provider names and group sizes disagree")

    entries = iter(entries)
    names = [f"{first}{tail}.{next(entries)}"
             for (first, tail), size in zip(namespaces, sizes) for _ in range(size)]
    signatures = section(SOURCE / "providernames.asm", "\nprovider_signature:\n", "\nprovider_heap_bit:")
    values = re.findall(r"(?:(\d+)\+)?type_(byte|word)", signatures)
    if len(values) != len(names):
        raise SystemExit("Provider names and signature counts disagree")
    expected = {name: (int(size or 0) // 4, width) for name, (size, width) in zip(names, values)}

    text = (REFERENCE / "providers.md").read_text().lower()
    calls = re.findall(r"(?m)^\| `([a-z]+\.[a-z]+)\(([^)]*)\): (byte|word)` \|", text)
    internal = re.findall(r"(?m)^\| `([a-z]+\.[a-z]+)` \| (\d+) \| `(byte|word)` \|$", text)
    rows = [(name, (len(args.split(",")) if args else 0, width)) for name, args, width in calls]
    rows.extend((name, (int(words), width)) for name, words, width in internal)
    documented = dict(rows)
    if len(rows) != len(documented):
        raise SystemExit("Duplicate documented provider signature")
    if documented != expected:
        mismatch = {name for name in documented.keys() | expected.keys()
                    if documented.get(name) != expected.get(name)}
        raise SystemExit(f"Incorrect provider signatures: {', '.join(sorted(mismatch))}")
    print(f"{len(expected)} runtime provider signatures match the packed table")


def signed_families():
    stock = ROOT / "build_support/stock"
    expected = {folder.name for folder in stock.iterdir()
                if folder.is_dir() and not folder.name.startswith("__")}
    verification = (ROOT / "docs/verification.md").read_text()
    entries = set(re.findall(r"(?m)^\| `([a-z-]+)` \|", verification))
    require(expected, entries, "signed compiler feature families")


def example_location(label, target):
    page, _, anchor = target.partition("#")
    text = (REFERENCE / page).read_text()
    if anchor:
        headings = list(re.finditer(r"(?m)^(#{1,6}) (.+)$", text))
        for index, heading in enumerate(headings):
            slug = re.sub(r"[^a-z0-9\s-]", "", heading[2].lower())
            if re.sub(r"\s+", "-", slug) == anchor:
                end = next((later.start() for later in headings[index + 1:]
                            if len(later[1]) <= len(heading[1])), len(text))
                text = text[heading.start():end]
                break
        else:
            raise SystemExit(f"Example {label} links to a missing heading: {target}")
    if label.lower() not in text.lower():
        raise SystemExit(f"Example {label} is missing from its linked section: {target}")


def example_sources():
    examples = {path.name.lower(): path for path in (ROOT / "examples").iterdir() if path.is_file()}
    disk = entries((ROOT / "releases/module-session.d81").read_bytes())
    disk_sources = {name.lower() for name in disk if name.lower().endswith((".pas", ".mac"))}

    index = (REFERENCE / "example-files.md").read_text()
    example_row = (r"(?m)^\| \[([^\]]+)\]\(../../examples/([^\s)]+)\) \| ([^|]+) \| ([^|]+) \|"
                   r" \[[^\]\n]+\]\(([^()\n]+)\) \|$")
    rows = re.findall(example_row, index)
    indexed = {name.lower() for _, name, _, _, _ in rows}
    if len(rows) != len(indexed):
        raise SystemExit("Duplicate source row in example filename index")
    require(set(examples), indexed, "indexed repository source files")
    for label, name, unit, availability, target in rows:
        source = examples.get(name.lower())
        if source is None or name != source.name or label != name.upper():
            raise SystemExit(f"Incorrect example name or filename case for {label}")
        match = re.search(r"(?im)^\s*(?:assembly\s+)?unit\s+(\w+)\s*;", source.read_text())
        expected_unit = f"`{match[1]}`" if match else "Macro library"
        expected_availability = "Demo" if name.lower() in disk_sources else "Host copy"
        if unit.strip() != expected_unit or availability.strip() != expected_availability:
            raise SystemExit(f"Example unit or availability is incorrect for {name}")
        example_location(label, target)

    disk_index = (REFERENCE / "disk-examples.md").read_text().lower()
    result_row = (r"(?m)^\| `([a-z0-9_-]+\.(?:pas|mac))` \|"
                  r" ([^|]+) \| ([^|]+) \| ([^|]+) \|$")
    disk_rows = re.findall(result_row, disk_index)
    disk_indexed = {name for name, *_ in disk_rows}
    if len(disk_rows) != len(disk_indexed):
        raise SystemExit("Duplicate source row in the disk-only compatibility tables")
    if any(not detail.strip() for _, *details in disk_rows for detail in details):
        raise SystemExit("A disk-only source is missing its description or launcher result")
    disk_only = disk_sources - examples.keys()
    extra = disk_indexed - disk_only
    if extra:
        raise SystemExit(f"Unexpected source in the disk-only compatibility tables: {', '.join(sorted(extra))}")
    require(disk_only, disk_indexed, "disk-only compatibility rows")


def tutorial_routes():
    tutorial = ROOT / "docs/tutorial"
    chapters = sorted(tutorial.glob("[0-9][0-9]-*.md"))
    contents = (tutorial / "README.md").read_text()
    for index, chapter in enumerate(chapters):
        if int(chapter.name[:2]) != index + 1 or f"]({chapter.name})" not in contents:
            raise SystemExit(f"Chapter sequence or contents entry is missing for {chapter.name}")
        text = chapter.read_text()
        if index and f"[Previous chapter]({chapters[index - 1].name})" not in text:
            raise SystemExit(f"Previous chapter link is missing for {chapter.name}")
        if index + 1 < len(chapters) and f"[Next chapter]({chapters[index + 1].name})" not in text:
            raise SystemExit(f"Next chapter link is missing for {chapter.name}")
    print(f"{len(chapters)} tutorial chapters have ordered links in both directions and in the map")


if __name__ == "__main__":
    vocabulary()
    controls_and_diagnostics()
    opcode_forms()
    provider_entries()
    signed_families()
    example_sources()
    tutorial_routes()
