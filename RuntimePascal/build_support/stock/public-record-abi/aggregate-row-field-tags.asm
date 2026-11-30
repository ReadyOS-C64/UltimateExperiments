; Projection and indexing share the wide Array bound dispatcher.
; A row adds its inclusive stride in the low bits of the bound tag.
record_projection_bound = $e0
record_row_projection_mode = $80
record_pointer_projection_mode = $c0
record_arena_index_bound = $c8
record_arena_index_string = 4
record_field_array_copy = $d0
record_field_string_copy = $d1
record_field_packed_frame = $82
record_field_packed_word_frame = $84
