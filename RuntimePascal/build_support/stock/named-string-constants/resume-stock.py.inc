            worker_offset = symbols["named_string_seed_stage"] - symbols["resume_asm_disk_stage"]
            worker_capacity = symbols["named_string_seed_capacity"]
            worker_wire = struct.pack("<H", symbols["named_string_worker_ram"]) + pack_block(named_string_code)
            if (len(resume_stock) > worker_offset or len(worker_wire) > worker_capacity
                    or worker_offset + worker_capacity != resume_capacity - 2):
                raise ValueError("Named string worker overlaps the existing ReadyOS companion")
            if unpack_stream_block(worker_wire, 2) != (named_string_code, len(worker_wire)):
                raise ValueError("Named string resume block changes decoded bytes")
            resume_stock = resume_stock.ljust(worker_offset, b"\0") + worker_wire
