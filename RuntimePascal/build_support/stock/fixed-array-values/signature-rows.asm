; Compile-only shape rows beneath KERNAL. Each entry holds four logical
; lanes of four bytes. The current header has zeroed non-array lanes.
; A parked gate lane is live only for a qualified F position whose
; string capacity is zero. Other gate lanes may retain old bytes.
fixed_array_body_rows = $ef80
fixed_array_gate_rows = $fc00
fixed_array_alias_rows = $fe00
header_fixed_array_shapes = $fed0

!if fixed_array_body_rows < asm_bounded_gate_rows+4*max_modules*max_exports {
    !error "Fixed-array body rows overlap the string gate rows"
}
!if fixed_array_body_rows+16*max_bodies > asm_bounded_worker_ram {
    !error "Fixed-array body rows overlap the Assembly call worker"
}
!if fixed_array_gate_rows <> asm_bounded_stock_end {
    !error "Fixed-array gates must follow the Assembly call packet"
}
!if fixed_array_gate_rows+16*max_modules*max_exports > fixed_array_alias_rows {
    !error "Fixed-array gates overlap the alias rows"
}
!if fixed_array_alias_rows+16*max_imports > header_fixed_array_shapes {
    !error "Fixed-array aliases overlap the current header"
}
!if header_fixed_array_shapes+16 > $ff00 {
    !error "Fixed-array tables must end before the high RAM vectors"
}
