                                if "save_named_strings_for_launcher" in symbols:
                                    handoff = (Path(__file__).resolve().parent.parent /
                                               "named-string-handoff.bin").read_bytes()
                                    tail_offset = (symbols["save_named_strings_for_launcher"]
                                                   - symbols["public_compiler_tail_reu"] - 0x1000)
                                    offset = symbols["public_compiler_head_bytes"] + tail_offset
                                    if tail_offset < 0 or len(wire) > offset or offset + len(handoff) > limit:
                                        raise ValueError(f"Named string handoff crosses the packed shell pad "
                                                         f"({len(wire)}:{offset}+{len(handoff)}:{limit})")
                                    wire = wire.ljust(offset, b"\0") + handoff
