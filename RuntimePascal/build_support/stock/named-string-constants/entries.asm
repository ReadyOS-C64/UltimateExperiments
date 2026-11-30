; The signed compiler uses the KERNAL tape buffer for its separate
; string helper. Disk and REU I/O never select the cassette device.
named_string_worker_ram = $033c
named_strings_available = named_string_worker_ram+190
named_string_worker_bytes = 191
parse_inferred_constant = named_string_worker_ram
lookup_string_operand = named_string_worker_ram+$44
finish_string_operand = named_string_worker_ram+$66
read_named_string_literal = named_string_worker_ram+$73
resolve_length_name = named_string_worker_ram+$96
read_named_type_kind = named_string_worker_ram+$b0
!if named_string_worker_ram+named_string_worker_bytes > $03fc { !error "named string worker crosses the tape buffer" }
