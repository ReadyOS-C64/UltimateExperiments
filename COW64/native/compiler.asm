!cpu 6510

; The bootstrap relocates this program before it reuses BASIC space to make
; the output PRG. The image on disk has no padding between bootstrap and code.
scan = $f7
table = $f9
cursor = $fb
out = $fd

OUT_BASE = $0801
OUT_LIMIT = $4000
TOKENS = $4000
TOKENS_LIMIT = $5ffe
ADDRESS_TABLE_HI = $20               ; Add to the high byte of a token pointer.
SOURCE_LFN = 2
STATUS_LFN = 15
DRIVE = 8
OP_VECTOR = $0820
EXIT_ENTRY = OP_VECTOR+12*3
ADD_ENTRY = OP_VECTOR+13*3
LEFT_RUN = OP_VECTOR+14*3
RIGHT_RUN = OP_VECTOR+15*3

SETMSG = $ff90
READST = $ffb7
SETLFS = $ffba
SETNAM = $ffbd
OPEN = $ffc0
CLOSE = $ffc3
CHKIN = $ffc6
CLRCHN = $ffcc
CHRIN = $ffcf
CHROUT = $ffd2
LOAD = $ffd5
SAVE = $ffd8
GETIN = $ffe4

!macro jcs .target {
    bcc +
    jmp .target
+
}
!macro jeq .target {
    bne +
    jmp .target
+
}
!macro say .message {
    lda #<.message
    ldy #>.message
    jsr print
}

* = $0801
!word $080b, 10
!byte $9e
!text "2061"
!byte 0
!word 0
    lda #<resident_image
    sta scan
    lda #>resident_image
    sta scan+1
    lda #<$8000
    sta out
    lda #>$8000
    sta out+1
    ldy #0
relocate:
    lda (scan),y
    sta (out),y
    inc scan
    bne +
    inc scan+1
+   inc out
    bne +
    inc out+1
+   lda out
    cmp #<resident_end
    bne relocate
    lda out+1
    cmp #>resident_end
    bne relocate
    jmp $8000

resident_image:
!pseudopc $8000 {
entry:
    cld
    lda #0
    jsr SETMSG
    +say banner
main_prompt:
    +say source_prompt
    jsr read_name
    lda name_length
    +jeq return_basic
    sta source_length
    tax
-   dex
    lda filename,x
    sta source_name,x
    txa
    bne -
    ldx source_length
    ldy #0
-   lda read_suffix,y
    sta source_name,x
    inx
    iny
    cpy #4
    bne -
    stx source_length

    +say result_prompt
    jsr read_name
    lda name_length
    beq main_prompt
    +say compiling
    jsr open_status
    +jcs device_failed
    jsr open_source
    +jcs disk_failed
    jsr tokenize
    php
    jsr close_source
    plp
    +jcs compile_failed
    lda token_end
    cmp #<TOKENS
    bne +
    lda token_end+1
    cmp #>TOKENS
    +jeq no_tokens
+
    jsr choose_template
    jsr measure_code
    +jcs too_large
    jsr generate_code
    +jcs bad_loop

    jsr save_result
    +jcs disk_failed
    jsr close_status
    +say saved
    +say run_prompt
-   jsr GETIN
    cmp #'Y'
    beq run_saved
    cmp #'N'
    beq skip_run
    cmp #13
    bne -
skip_run:
    lda #13
    jsr CHROUT
    jmp main_prompt
run_saved:
    +say running
    jsr name_output
    lda #1
    ldx #DRIVE
    ldy #1
    jsr SETLFS
    lda #0
    tax
    tay
    jsr LOAD
    bcs load_failed
    jsr $080d                 ; The target's SYS entry returns here on exit.
    lda #13
    jsr CHROUT
    jmp main_prompt
load_failed:
    +say unable_load
    jmp main_prompt
return_basic:
    lda #$80
    jsr SETMSG
    jmp $a474                 ; BASIC warm start and READY prompt.

no_tokens:
    +say empty_source
    jmp report_done
too_large:
    +say large_output
    jmp report_done
bad_loop:
    +say unmatched
    ; Report the zero-based record index. Runs may combine adjacent words.
    lda cursor+1
    sec
    sbc #>TOKENS
    ldx cursor
    lsr
    sta record_hi
    txa
    ror
    tax
    lda record_hi
    jsr $bdcd
    lda #13
    jsr CHROUT
    jmp report_done
compile_failed:
    lda lex_error
    beq disk_failed
    +say token_space
    jmp report_done
disk_failed:
    +say drive_error
    +say dos_line
    lda #13
    jsr CHROUT
    jmp report_done
device_failed:
    +say no_drive
report_done:
    jsr close_status
    jmp main_prompt

; Filename input uses the screen editor's keyboard queue, with local delete
; handling and a 16-character limit. Wildcards and drive commands are excluded.
read_name:
    lda #0
    sta name_length
next_key:
    jsr GETIN
    beq next_key
    cmp #13
    beq end_name
    cmp #20
    beq erase_key
    and #$7f
    cmp #'.'
    beq append_key
    cmp #'-'
    beq append_key
    cmp #' '
    beq append_key
    cmp #'0'
    bcc next_key
    cmp #'9'+1
    bcc append_key
    cmp #'A'
    bcc next_key
    cmp #'Z'+1
    bcs next_key
append_key:
    ldx name_length
    cpx #16
    bcs next_key
    sta filename,x
    inc name_length
    jsr CHROUT
    jmp next_key
erase_key:
    ldx name_length
    beq next_key
    dec name_length
    jsr CHROUT
    jmp next_key
end_name:
    jmp CHROUT

print:
    sta table
    sty table+1
    ldy #0
-   lda (table),y
    beq +
    sty text_index
    jsr CHROUT
    ldy text_index
    iny
    bne -
+   rts

open_status:
    lda #0
    ldx #0
    ldy #0
    jsr SETNAM
    lda #STATUS_LFN
    ldx #DRIVE
    ldy #15
    jsr SETLFS
    jmp OPEN
close_status:
    jsr CLRCHN
    lda #STATUS_LFN
    jmp CLOSE

open_source:
    lda source_length
    ldx #<source_name
    ldy #>source_name
    jsr SETNAM
    lda #SOURCE_LFN
    ldx #DRIVE
    ldy #2
    jsr SETLFS
    jsr OPEN
    jsr read_status
    bcc +
    jsr close_source
    sec
    rts
+   ldx #SOURCE_LFN
    jsr CHKIN
    bcc +
    jsr close_source
    sec
+   rts
close_source:
    jsr CLRCHN
    lda #SOURCE_LFN
    jmp CLOSE

; Read the complete drive DOS result, including errors KERNAL may not report.
; Carry is clear only for 00. CLRCHN makes any message go to the screen again.
read_status:
    jsr CLRCHN
    lda #0
    sta dos_length
    sta dos_line
    ldx #STATUS_LFN
    jsr CHKIN
    bcs status_failed
next_status:
    jsr CHRIN
    cmp #13
    beq status_done
    ldx dos_length
    sta dos_line,x
    inc dos_length
    cpx #38
    bne next_status
status_done:
    ldx dos_length
    lda #0
    sta dos_line,x
    jsr CLRCHN
    lda dos_line
    cmp #'0'
    bne status_failed
    lda dos_line+1
    cmp #'0'
    bne status_failed
    clc
    rts
status_failed:
    jsr CLRCHN
    sec
    rts

name_output:
    lda name_length
    ldx #<filename
    ldy #>filename
    jmp SETNAM
save_result:
    jsr name_output
    lda #1
    ldx #DRIVE
    ldy #1
    jsr SETLFS
    lda #<OUT_BASE
    sta scan
    lda #>OUT_BASE
    sta scan+1
    lda #scan
    ldx out
    ldy out+1
    jsr SAVE
    php
    jsr read_status
    bcc +
    plp
    sec
    rts
+   plp
    rts

; Stream raw ASCII from disk. Each record contains an opcode and a repeat
; count. Only runs of tape moves or increments/decrements may be combined.
tokenize:
    lda #<TOKENS
    sta cursor
    lda #>TOKENS
    sta cursor+1
    lda #0
    sta lex_error
    sta run_count
    sta prefix_count
    sta lex_first
    sta lex_second
next_source:
    jsr CHRIN
    sta lex_third
    jsr READST
    sta input_status
    and #$bf
    bne input_failed
    ldx prefix_count
    cpx #10
    bcs +
    lda lex_third
    sta prefix,x
    inc prefix_count
+   jsr scan_word
    bcs token_overflow
    lda input_status
    beq next_source
    jsr flush_run
    bcs token_overflow
    lda cursor
    sta token_end
    lda cursor+1
    sta token_end+1
    clc
    rts
input_failed:
    ; Preserve an explanation even if the drive no longer responds.
    ldx #text_read_error_end-text_read_error-1
-   lda text_read_error,x
    sta dos_line,x
    dex
    bpl -
    sec
    rts
token_overflow:
    inc lex_error
    sec
    rts

scan_word:
    lda lex_first
    cmp #'m'
    beq lookup_word
    cmp #'M'
    beq lookup_word
    cmp #'o'
    beq lookup_word
    cmp #'O'
    bne shift_window
lookup_word:
    ldx #0
-   lda lex_first
    cmp letters_first,x
    bne +
    lda lex_second
    cmp letters_second,x
    bne +
    lda lex_third
    cmp letters_third,x
    beq found_word
+   inx
    cpx #12
    bne -
shift_window:
    lda lex_second
    sta lex_first
    lda lex_third
    sta lex_second
    clc
    rts
found_word:
    stx incoming
    lda #0
    sta lex_first
    sta lex_second
    cpx run_opcode
    bne start_run
    lda run_count
    cmp #255
    beq start_run
    cpx #1
    beq extend_run
    cpx #2
    beq extend_run
    cpx #5
    beq extend_run
    cpx #6
    bne start_run
extend_run:
    inc run_count
    clc
    rts
start_run:
    jsr flush_run
    bcs +
    lda incoming
    sta run_opcode
    lda #1
    sta run_count
    clc
+   rts
flush_run:
    lda run_count
    beq flush_ok
    lda cursor+1
    cmp #>TOKENS_LIMIT
    bcc store_record
    lda cursor
    cmp #<TOKENS_LIMIT
    bcs flush_full
store_record:
    ldy #0
    lda run_opcode
    sta (cursor),y
    iny
    lda run_count
    sta (cursor),y
    jsr next_record
flush_ok:
    clc
    rts
flush_full:
    sec
    rts

; The original opcodes in numeric order, split into three columns.
letters_first: !text "mmmmMMMMOMOo"
letters_second: !text "oOoOoOoOOMOo"
letters_third: !text "ooOOooOOOMMm"

; Select the I/O peripheral from an optional comment at the top of the file.
choose_template:
    lda prefix_count
    cmp #10
    bcc try_hardware
    ldx #9
-   lda prefix,x
    cmp tag_pasture,x
    bne try_hardware
    dex
    bpl -
    lda #1
    bne copy_template
try_hardware:
    lda prefix_count
    cmp #6
    bcc console_template
    ldx #5
-   lda prefix,x
    cmp tag_hardware,x
    bne console_template
    dex
    bpl -
    lda #2
    bne copy_template
console_template:
    lda #0
copy_template:
    tax
    lda templates_lo,x
    sta scan
    lda templates_hi,x
    sta scan+1
    lda templates_end_lo,x
    sta copy_limit
    lda templates_end_hi,x
    sta copy_limit+1
    lda #<OUT_BASE
    sta out
    lda #>OUT_BASE
    sta out+1
    ldy #0
copy_next:
    lda (scan),y
    jsr emit_byte
    inc scan
    bne +
    inc scan+1
+   lda scan
    cmp copy_limit
    bne copy_next
    lda scan+1
    cmp copy_limit+1
    bne copy_next
    lda out
    sta code_start
    lda out+1
    sta code_start+1
    rts

; Pass 1 assigns a native address to every record and to the final exit.
measure_code:
    jsr first_record
measure_next:
    jsr address_cursor
    lda out
    sta (table),y
    iny
    lda out+1
    sta (table),y
    jsr at_end
    beq measure_exit
    ldy #1
    lda (cursor),y
    cmp #1
    bne measure_run
    dey
    lda (cursor),y
    tax
    lda op_sizes,x
    bne add_size
measure_run:
    lda #4
add_size:
    clc
    adc out
    sta out
    bcc +
    inc out+1
+   lda out+1
    cmp #>OUT_LIMIT
    bcs measure_full
    jsr next_record
    jmp measure_next
measure_exit:
    clc
    lda out
    adc #3
    lda out+1
    adc #0
    cmp #>OUT_LIMIT
    rts
measure_full:
    sec
    rts
op_sizes: !byte 3,3,3,5,3,3,3,8,3,3,3,3

; Pass 2 emits calls, immediate arguments, and absolute loop destinations.
generate_code:
    lda code_start
    sta out
    lda code_start+1
    sta out+1
    jsr first_record
compile_next:
    jsr at_end
    +jeq compile_exit
    ldy #0
    lda (cursor),y
    sta opcode
    beq emit_close
    cmp #7
    beq emit_open
    cmp #3
    beq emit_indirect
    iny
    lda (cursor),y
    cmp #1
    bne emit_run
    lda opcode
    jsr emit_call
    jmp compile_advance
emit_run:
    sta argument_byte
    lda opcode
    cmp #1
    beq emit_left
    cmp #2
    beq emit_right
    cmp #5
    bne emit_add
    lda #0
    sec
    sbc argument_byte
    sta argument_byte
emit_add:
    lda #13
    bne write_run
emit_left:
    lda #14
    bne write_run
emit_right:
    lda #15
write_run:
    jsr emit_call
    lda argument_byte
    jsr emit_byte
    jmp compile_advance
emit_close:
    jsr scan_back
    bcc +
    ; An adjacent MOO/moo may be skipped by COW's directional loop rules.
    jsr scan_previous
    bcs compile_error
    cmp #7
    bne compile_error
    jsr set_exit_target
+   jsr emit_jump
    jmp compile_advance
emit_open:
    jsr scan_forward
    bcs compile_error
    lda #7
    jsr emit_call
    lda #$d0                  ; BNE around the absolute JMP if the cell is set.
    jsr emit_byte
    lda #3
    jsr emit_byte
    jsr emit_jump
    jmp compile_advance
emit_indirect:
    jsr scan_back
    bcc +
    jsr set_exit_target
+   lda #3
    jsr emit_call
    jsr emit_target
compile_advance:
    jsr next_record
    jmp compile_next
compile_exit:
    jsr set_exit_target
    jsr emit_jump
    clc
    rts
compile_error:
    sec
    rts

emit_call:
    sta vector_opcode
    asl
    adc vector_opcode         ; Opcode is small, so ASL cleared carry.
    adc #<OP_VECTOR
    sta vector_address
    lda #$20
    jsr emit_byte
    lda vector_address
    jsr emit_byte
    lda #>OP_VECTOR
    jmp emit_byte
emit_jump:
    lda #$4c
    jsr emit_byte
emit_target:
    lda target
    jsr emit_byte
    lda target+1
emit_byte:
    ldy #0
    sta (out),y
    inc out
    bne +
    inc out+1
+   rts
set_exit_target:
    lda #<EXIT_ENTRY
    sta target
    lda #>EXIT_ENTRY
    sta target+1
    rts

first_record:
    lda #<TOKENS
    sta cursor
    lda #>TOKENS
    sta cursor+1
    rts
next_record:
    inc cursor
    inc cursor
    bne +
    inc cursor+1
+   rts
at_end:
    lda cursor
    cmp token_end
    bne +
    lda cursor+1
    cmp token_end+1
+   rts
address_cursor:
    lda cursor
    sta table
    lda cursor+1
    clc
    adc #ADDRESS_TABLE_HI
    sta table+1
    ldy #0
    rts

; Searches skip one adjacent original instruction. Coalesced records contain
; only repeated non-loop instructions, so they do not affect nesting.
scan_init:
    lda cursor
    sta scan
    lda cursor+1
    sta scan+1
    lda #1
    sta depth
    lda #0
    sta depth+1
    ldy #0
    rts
scan_next:
    inc scan
    inc scan
    bne +
    inc scan+1
+   lda scan
    cmp token_end
    bne +
    lda scan+1
    cmp token_end+1
+   rts
scan_prev:
    lda scan
    bne +
    dec scan+1
+   dec scan
    dec scan
    rts
scan_previous:
    jsr scan_init
    jsr scan_has_prev
    bcs +
    jsr scan_prev
    lda (scan),y
    clc
+   rts
scan_has_prev:
    lda scan+1
    cmp #>TOKENS
    bne +
    lda scan
    cmp #<TOKENS
    bne +
    sec
    rts
+   clc
    rts

scan_back:
    jsr scan_init
    jsr scan_has_prev
    bcs missing_target
    jsr scan_prev
back_next:
    jsr scan_has_prev
    bcs missing_target
    jsr scan_prev
    lda (scan),y
    beq back_nest
    cmp #7
    bne back_next
    jsr reduce_depth
    bne back_next
    beq read_target
back_nest:
    jsr add_depth
    jmp back_next

scan_forward:
    jsr scan_init
    jsr scan_next
    beq missing_target
    lda (scan),y
    sta previous
forward_next:
    jsr scan_next
    beq missing_target
    lda (scan),y
    beq forward_close
    cmp #7
    bne forward_continue
    jsr add_depth
    lda #7
forward_continue:
    sta previous
    jmp forward_next
forward_close:
    jsr reduce_depth
    beq forward_found
    lda previous
    cmp #7
    bne +
    jsr reduce_depth
    beq forward_found
+   lda #0
    beq forward_continue
forward_found:
    jsr scan_next              ; Forward jump resumes just past the closer.
read_target:
    lda scan
    sta table
    lda scan+1
    clc
    adc #ADDRESS_TABLE_HI
    sta table+1
    lda (table),y
    sta target
    iny
    lda (table),y
    sta target+1
    clc
    rts
missing_target:
    sec
    rts
add_depth:
    inc depth
    bne +
    inc depth+1
+   rts
reduce_depth:
    lda depth
    bne +
    dec depth+1
+   dec depth
    lda depth
    ora depth+1
    rts

banner: !byte 147, 5
    !text "            COW64 COMPILER"
    !byte 13, 155
    !text "========================================"
    !byte 13, 3
    !text "NATIVE 6510       DISK DRIVE 8"
    !byte 13, 13, 5
    !text "TRY ONE.MOO, COUNT.MOO OR PASTURE.MOO"
    !byte 13
    !text "C64 I/O: BORDER.MOO, KEY.MOO, JOY.MOO"
    !byte 13, 13, 0
source_prompt: !text "SOURCE .MOO (RETURN EXITS): "
    !byte 0
result_prompt: !text "OUTPUT PRG NAME: "
    !byte 0
compiling: !text "COMPILING..."
    !byte 13, 0
saved: !byte 153
    !text "PRG SAVED TO DRIVE 8."
    !byte 13, 5, 0
run_prompt: !text "LOAD AND RUN IT (Y/N)? "
    !byte 0
running: !text "Y"
    !byte 13, 0
unable_load: !text "ERROR: COULD NOT LOAD THE PRG."
    !byte 13, 0
empty_source: !text "ERROR: NO COW INSTRUCTIONS."
    !byte 13, 0
large_output: !text "ERROR: COMPILED CODE DOES NOT FIT."
    !byte 13, 0
unmatched: !text "ERROR: UNMATCHED LOOP AT RECORD "
    !byte 0
token_space: !text "ERROR: SOURCE HAS TOO MANY TOKEN RUNS."
    !byte 13, 0
drive_error: !text "DRIVE 8 ERROR: "
    !byte 0
no_drive: !text "ERROR: DRIVE 8 DID NOT RESPOND."
    !byte 13, 0
text_read_error: !text "COULD NOT READ SOURCE"
    !byte 0
text_read_error_end:
read_suffix: !text ",S,R"
tag_pasture: !text "; @PASTURE"
tag_hardware: !text "; @C64"

filename: !fill 16, 0
source_name: !fill 20, 0
prefix: !fill 10, 0
dos_line: !fill 40, 0
name_length: !byte 0
source_length: !byte 0
dos_length: !byte 0
text_index: !byte 0
prefix_count: !byte 0
lex_error: !byte 0
lex_first: !byte 0
lex_second: !byte 0
lex_third: !byte 0
input_status: !byte 0
run_opcode: !byte 0
run_count: !byte 0
incoming: !byte 0
opcode: !byte 0
argument_byte: !byte 0
vector_opcode: !byte 0
vector_address: !byte 0
previous: !byte 0
record_hi: !byte 0
depth: !word 0
target: !word 0
token_end: !word 0
code_start: !word 0
copy_limit: !word 0

templates_lo: !byte <console_image,<pasture_image,<hardware_image
templates_hi: !byte >console_image,>pasture_image,>hardware_image
templates_end_lo: !byte <console_end,<pasture_end,<hardware_end
templates_end_hi: !byte >console_end,>pasture_end,>hardware_end
console_image: !bin "build/target-0.bin"
console_end:
pasture_image: !bin "build/target-1.bin"
pasture_end:
hardware_image: !bin "build/target-2.bin"
hardware_end:
resident_end:
!if resident_end > $a000 { !error "resident compiler overlaps BASIC ROM" }
}
