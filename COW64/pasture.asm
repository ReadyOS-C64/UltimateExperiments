; Numeric COW input/output wired to the C64 display. This adapter reads the
; controls and VIC collision latch, then paints the six fields COW sends.
; It has no game state transitions, jump rules, or scoring rules.
asset_pointer = $fb
COW_X = 64
COW_Y = 198
SCREEN = $0400
COLOR = $d800
HUD = SCREEN+84
HUD_WIDTH = 30
HUD_FONT = $16              ; Screen at $0400, mixed-case character ROM at $1800.
PASTURE_FONT = $14          ; Same screen, graphics character ROM at $1000.
PROMPT = HUD+4*40
SCORE = HUD+3*40+6
CLOUD_TOP = SCREEN+400
CLOUD_BOTTOM = SCREEN+440
HILLS = SCREEN+480
FENCE = SCREEN+800
GRASS = SCREEN+840
SOIL = SCREEN+880

cow_device_init:
    lda #<cow_ink
    sta asset_pointer
    lda #>cow_ink
    sta asset_pointer+1
    lda #1
    sta loading_art
    lda #0
    sta packet_index
    sta input_index
    sta fire_latch
    rts

cow_print:
    stx tape_index
    lda cow_tape,x
    ldx loading_art
    beq packet_byte
    ldy #0
    sta (asset_pointer),y
    inc asset_pointer
    bne +
    inc asset_pointer+1
+
    lda asset_pointer
    cmp #<art_end
    bne print_done
    lda asset_pointer+1
    cmp #>art_end
    bne print_done
    dec loading_art
    jsr convert_art
    jsr setup_video
    jmp print_done
packet_byte:
    ldx packet_index
    sta state,x
    inx
    cpx #6
    bcc packet_pending
    ldx #0
    stx packet_index
    jsr render_frame
    jmp print_done
packet_pending:
    stx packet_index
print_done:
    ldx tape_index
    rts

; The numeric input stream yields two lines per frame: new press and collision.
cow_read:
    stx tape_index
    lda input_index
    bne read_collision
    inc input_index
wait_vblank:
    lda $d012
    cmp #249
    bne wait_vblank
    lda #0
    sta $d016              ; The fixed header has a zero pixel offset.
    lda #HUD_FONT
    sta $d018
    jsr read_button
    lda action
    jmp store_input
read_collision:
    dec input_index
    lda $d01f
    beq store_input
    lda #1
store_input:
    ldx tape_index
    sta cow_tape,x
    rts

render_frame:
    lda reset_screen
    beq +
    jsr reset_pasture
+
    ldx jump_remaining
    lda #COW_Y
    sec
    sbc jump_arc,x
    sta $d001
    sta $d003
    lda shift_screen
    beq +
    jsr shift_pasture
+
    jsr draw_prompt
    jsr draw_score
    lda phase
    asl
    sta fine
split:
    lda $d012
    cmp #114
    bne split
    lda #PASTURE_FONT
    sta $d018
    lda fine
    sta $d016
frame_drawn:
    rts

; The first art bytes are sprite masks and a height table. The remainder are
; printable PETSCII, converted once in place into VIC character indices.
convert_art:
    lda #<hud_art
    sta asset_pointer
    lda #>hud_art
    sta asset_pointer+1
    ldy #0
convert_byte:
    lda (asset_pointer),y
    cmp #$40
    bcc write_glyph
    cmp #$60
    bcc subtract_64
    cmp #$80
    bcs subtract_64
    sec
    sbc #$20
    jmp write_glyph
subtract_64:
    sec
    sbc #$40
write_glyph:
    sta (asset_pointer),y
    inc asset_pointer
    bne +
    inc asset_pointer+1
+
    lda asset_pointer
    cmp #<art_end
    bne convert_byte
    lda asset_pointer+1
    cmp #>art_end
    bne convert_byte
    rts

; Format the COW distance byte as three decimal digits, with leading zeroes.
draw_score:
    lda distance
    ldx #48
-
    cmp #100
    bcc +
    sbc #100
    inx
    bne -
+
    stx SCORE
    ldx #48
-
    cmp #10
    bcc +
    sbc #10
    inx
    bne -
+
    stx SCORE+1
    ora #48
    sta SCORE+2
    rts

setup_video:
    lda #$0b              ; Blank the display while setting up VIC bank zero.
    sta $d011
    lda $dd00
    ora #3
    sta $dd00
    lda #HUD_FONT
    sta $d018
    lda #11
    sta $d020
    lda #6
    sta $d021
    lda #64               ; Disable KERNAL key repeat.
    sta $028a
    lda #0
    sta $c6
    sta $d016
    sta $d015
    sta $d010
    sta $d017
    sta $d01b
    sta $d01c
    sta $d01d
    sta $d027
    sta state
    lda #1
    sta $d028
    lda #COW_X
    sta $d000
    sta $d002
    lda #COW_Y
    sta $d001
    sta $d003
    lda #cow_ink/64
    sta $07f8
    lda #cow_body/64
    sta $07f9
    ldx #0
clear_screen:
    lda #32
    sta SCREEN,x
    sta SCREEN+256,x
    sta SCREEN+512,x
    sta SCREEN+744,x      ; Stops before the sprite pointers.
    lda #1
    sta COLOR,x
    lda #3
    sta COLOR+256,x
    lda #14
    sta COLOR+512,x
    lda #13
    sta COLOR+744,x
    inx
    bne clear_screen
color_rows:
    lda #8
    sta COLOR+FENCE-SCREEN,x
    lda #5
    sta COLOR+SOIL-SCREEN,x
    inx
    cpx #40
    bne color_rows
    ldx #0
paint_hud:
    lda hud_art,x
    sta HUD,x
    lda hud_art+HUD_WIDTH,x
    sta HUD+40,x
    lda hud_art+2*HUD_WIDTH,x
    sta HUD+80,x
    lda hud_art+3*HUD_WIDTH,x
    sta HUD+120,x
    lda #7
    sta COLOR+HUD-SCREEN,x
    lda #1
    sta COLOR+HUD+40-SCREEN,x
    sta COLOR+HUD+80-SCREEN,x
    lda #15
    sta COLOR+HUD+120-SCREEN,x
    inx
    cpx #HUD_WIDTH
    bne paint_hud
    jsr reset_pasture
    jsr draw_prompt
    lda #3
    sta $d015
    lda #$1b
    sta $d011
    rts

read_button:
    lda #0
    sta action
    jsr $ffe4              ; KERNAL GETIN.
    cmp #32
    bne check_fire
    lda #1
    sta action
check_fire:
    lda $dc00
    and #16
    beq fire_down
    lda #0
    sta fire_latch
    rts
fire_down:
    lda fire_latch
    bne fire_done
    lda #1
    sta fire_latch
    sta action
fire_done:
    rts

reset_pasture:
    ldx #0
reset_columns:
    txa
    tay
    jsr draw_column
    inx
    cpx #40
    bne reset_columns
    stx next_column
    rts

draw_prompt:
    ldx #0
prompt_column:
    lda state
    beq ready_message
    cmp #2
    beq retry_message
    lda #32
    jmp put_prompt
ready_message:
    lda ready_art,x
    jmp put_prompt
retry_message:
    lda retry_art,x
put_prompt:
    sta PROMPT,x
    lda #14
    sta COLOR+PROMPT-SCREEN,x
    inx
    cpx #30
    bne prompt_column
    rts

shift_pasture:
    ldx #0
shift_column:
    lda CLOUD_TOP+1,x
    sta CLOUD_TOP,x
    lda CLOUD_BOTTOM+1,x
    sta CLOUD_BOTTOM,x
    lda HILLS+1,x
    sta HILLS,x
    lda FENCE+1,x
    sta FENCE,x
    lda GRASS+1,x
    sta GRASS,x
    lda SOIL+1,x
    sta SOIL,x
    inx
    cpx #39
    bne shift_column
    ldy next_column
    jsr draw_column
    iny
    tya
    and #63
    sta next_column
    rts

draw_column:
    lda cloud_top_art,y
    sta CLOUD_TOP,x
    lda cloud_bottom_art,y
    sta CLOUD_BOTTOM,x
    lda hills_art,y
    sta HILLS,x
    lda fence_art,y
    sta FENCE,x
    lda grass_art,y
    sta GRASS,x
    lda soil_art,y
    sta SOIL,x
    rts

; Packet fields in order. Rendering reads these values and does not advance them.
state: !byte 0
reset_screen: !byte 0
jump_remaining: !byte 0
phase: !byte 0
shift_screen: !byte 0
distance: !byte 0

input_index: !byte 0
packet_index: !byte 0
tape_index: !byte 0
loading_art: !byte 0
action: !byte 0
fire_latch: !byte 0
fine: !byte 0
next_column: !byte 0

!align 63, 0
cow_ink: !fill 64, 0
cow_body: !fill 64, 0
jump_arc: !fill 32, 0
hud_art: !fill 4*HUD_WIDTH, 0
ready_art: !fill 30, 0
retry_art: !fill 30, 0
cloud_top_art: !fill 64, 0
cloud_bottom_art: !fill 64, 0
hills_art: !fill 64, 0
fence_art: !fill 64, 0
grass_art: !fill 64, 0
soil_art: !fill 64, 0
art_end:
