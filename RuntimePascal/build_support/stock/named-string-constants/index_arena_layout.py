"""Stage a page for the indexed-name worker ahead of the source aperture."""


def reserve_index_page(stage, readyos):
    source = stage / "src"
    patch = {
        "main.asm": {
            "parse_source_arena = array_upper_ram+$100": (
                "named_index_ram = array_upper_ram+$100\n"
                "parse_source_arena = named_index_ram+$100\n"
                "parse_arena_prefix_pages = (parse_source_arena-array_upper_ram)/$100"
            ),
            "parse_tail_logical_page = ": (
                '!if parse_direct_pages < 1 { !error "Parse needs a direct source page" }\n'
                "parse_tail_logical_page = "
            ),
        },
        "editarena.asm": {
            "sbc #source_cpu_pages-2": "sbc #source_cpu_pages-1-parse_arena_prefix_pages",
            "#parse_direct_pages+1": "#parse_direct_pages+parse_arena_prefix_pages",
        },
    }
    if readyos:
        patch["recordstockseed.asm"] = {
            "nested_record_ram+nested_record_pages*$100 <> parse_source_arena":
                "nested_record_ram+nested_record_pages*$100 <> named_index_ram",
        }
    else:
        # Only the direct mapping occupies CPU RAM. Higher logical pages
        # reuse parse_tail_ram and never extend into the record selector.
        patch["main.asm"][
            "parse_source_arena+source_extension_pages*$100 > record_external_select_ram"
        ] = "parse_source_arena+parse_direct_pages*$100 > record_external_select_ram"
    for file, replacements in patch.items():
        path = source / file
        code = path.read_text()
        for old, new in replacements.items():
            expected = 2 if old == "#parse_direct_pages+1" else 1
            if code.count(old) != expected:
                raise ValueError(f"{file} no longer has {expected} instances of {old!r}")
            code = code.replace(old, new)
        path.write_text(code)
