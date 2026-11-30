; Both typed indexed imports use the calling module's slot.
pointer_catalog_runtime_only = 1
pointer_catalog_source = ptr
pointer_catalog_work = indexed_catalog_scratch

indexed_pointer_gates:
!for slot, 0, max_modules-1 {
    ldy #slot
    jmp array_indexed_enter
}
!if >(indexed_pointer_gates+max_modules*5-1) <> >indexed_pointer_gates { !error "indexed entry gates cross a page" }

!source "catalog.asm"
!source "linked.asm"
!source "indexgate.asm"
indexed_catalog_scratch: !fill pointer_catalog_work_bytes,0
indexed_worker_end:
!if indexed_worker_end > indexed_run_end { !error "indexed worker exceeds Run RAM" }
