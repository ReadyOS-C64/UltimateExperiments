; The shape is the ordinary frame pointer term. The high byte of the
; extent identifies the operation because that term always emits $80.
; Its low bits select word width, write and string, respectively.
frame_record_index_bound = $d8
frame_record_index_string = 4
