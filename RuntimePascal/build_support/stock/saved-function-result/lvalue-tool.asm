!ifdef readyos_saved_results {
* = saved_result_aux_ram
    jmp find_saved_scalar_pointer_impl
}

!zone dispatch_saved_pointer_lvalue_impl
dispatch_saved_pointer_lvalue_impl:
    jsr lookup_unit_variable
    bcs .alias
    jmp saved_pointer_unit_lvalue
.alias:
    jsr find_saved_pointer_type_impl
    bcs .call
    cmp #pointer_result_record
    bne .scalar
    jmp parse_saved_record_lvalue
.scalar:
    jsr prepare_saved_scalar_pointer
    bcs .call
    jmp pointer_scalar_store
.call:
    jmp saved_pointer_call_lvalue

; The caller has already ruled out locals, parameters and unit variables.
!zone find_saved_scalar_pointer_impl
find_saved_scalar_pointer_impl:
    jsr find_saved_pointer_type_impl
    bcs .done
prepare_saved_scalar_pointer:
    jsr private_pointer_pointee
    bcs .done
    jmp prepare_saved_pointer
.done:
    rts

!zone find_saved_pointer_type_impl
find_saved_pointer_type_impl:
    jsr lookup_constant
    bcc .shadowed
    jmp implicit_result_type
.shadowed:
    sec
    rts

!ifdef readyos_saved_results {
    !if dispatch_saved_pointer_lvalue_impl <> dispatch_saved_pointer_lvalue {
        !error "saved-pointer lvalue entry moved"
    }
    !if find_saved_pointer_type_impl <> find_saved_pointer_type { !error "saved pointer type lookup entry moved" }
    !if * > case_range_worker_limit { !error "saved-pointer routes cross the shell loan" }
}
