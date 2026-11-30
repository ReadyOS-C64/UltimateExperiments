; Compact lookup tables share the visible gate page.
provider_names:
    !byte 's'
    !text "tate",0,0,0
    !byte 'f'
    !text "ar",0,0,0,0,0
    !byte 'h'
    !text "eap",0,0,0,0
    !byte 'b'
    !text "uf",0,0,0,0,0
    !text "array",0,0,0
!if *-provider_names <> 40 { !error "provider namespace lookup expects five names" }
provider_group_start: !byte 0,2,4,10,12
provider_group_count: !byte 2,2,6,2,8

provider_signature:
    !byte type_word,type_word,type_word,type_word
    !byte 4+type_word,4+type_word,8+type_word,12+type_word
    !byte 12+type_word,12+type_word,4+type_word,8+type_word
    !byte 8+type_byte,8+type_word,12+type_byte,12+type_word
    !byte 16+type_byte,16+type_word,16+type_byte,16+type_word
provider_heap_bit:
    !byte 0,0,0,0,heap_provider_alloc,heap_provider_alloc
    !byte heap_provider_word+heap_provider_transfer,heap_provider_word+heap_provider_transfer
    !byte heap_provider_transfer,heap_provider_transfer,0,0
    !fill 4,0
    !fill 4,provider_array_wide
