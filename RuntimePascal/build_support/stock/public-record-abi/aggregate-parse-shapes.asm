; Compile-only side table. The last fixed-array signature row ends at
; $fedf. Reading this table with KERNAL mapped requires a banked loan.
record_schema_parse_aggregate_shapes = $ff00
record_schema_parse_aggregate_shapes_end = record_schema_parse_aggregate_shapes+$40
!if record_schema_parse_aggregate_shapes_end > $fffa { !error "Record shape table overlaps the interrupt vectors" }

; Permanent decoded qualifier tail below CIA I/O. Run's Record worker
; ends before this interval and Link's checked cache ends at $da00.
aggregate_qualifier_materializer_ram = $dc10
aggregate_qualifier_materializer_limit = $df00
