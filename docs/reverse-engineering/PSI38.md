# Psionics research — 38t8, 2026-12-20

No ROM change. SHA-256 prefixes: Genesis 38t8 4d9ce5ee3a41d178,
Amiga d2 196078352d87e9c9, Mission 14c7f3a97dc3eb65, ST game.bin
6bf2063fc28f8dbd, DOS CORP.EXE 63dbd42ce299142e. 68k numbers
below are hex; DOS CS file offset 1CE30, DS file offset 400.
This is code behaviour, not a reconstruction from the manual.

## CONFIRMED — dispatch

- Amiga: $501E mode, $5024 -> $8C5A click dispatch every game step,
  $5028 -> $5B9A meters. Four 16-byte-record tables: $8CD6 base,
  $8CDA central view, $8CDE equipment/eyes, $8CE2 head. Inclusive
  rectangles; press +8, release +12. Head $8E8C, logical x153..160
  y60..69, not raw screen coordinates. $95D4 requires $87B0 and
  word $18118 >= 30. Switch $8CE6 to $8E9E; clear temporary selection
  $88D2 and reset eye offsets $9130/$9190/$91F0. Eye handlers
  $90D2/$9132/$9192. Confirm $91F2, table $9276, exit $922E.
  Mission uses the same layout: $914C gate, $18364 charge, $8DEE table.
- ST: $1776 -> $5490 (adds 7 to raw Y), same four tables at $550E,
  $5512, $5516, $551A. Head $56C4 same logical coordinates; $5D62
  checks $4FEE and $136CC. $551E -> $56D6, eyes $590A/$5944/$597E,
  offsets $5942/$597C/$59B6. Confirm $59B8, table $5A52.
- Both: repeated head click resets, does not close. Triangle x406..440
  y155..171 always restores Equipment. Any untouched eye cancels for
  free. Full selection empties PSI, even at a stat limit. Four states
  per eye 0/4/8/12 (closed/partial/open/partial), next wraps to 0.
  Only 8 sets the bit. Slot changes do not freeze the world.
  The central item view changes a separate table; $50D4 restores that
  table only. Sleep saves the view pointer ($9846/$5FCC) without
  replacing the head or eye table; sleep checks mouse buttons for
  wake-up. Death/capture/reinitialization can rebuild the HUD and reset
  $8CDE/$5516 ($57B4/$2054). No unconditional head toggle.
- DOS: $23D1 priority order [93D/93F/941/943]. Head DS:BA52 -> $9F2C
  checks sleep $91E, cooldown $3580, profile $1947 != 2,5 and inactive
  $357E. Same head bounds; $24A9 adds (128,48). Ignores repeated
  clicks. $941 B2FC -> BA60; eyes DS:3582..3584 cycle 0/1/2.
  $A046 triangle: zero in any eye goes directly to $A01C; even
  cancellation incurs 2048..4095 countdown ($A1 decrements each loop).
  $A01C restores Equipment; other callers include death $325 and
  $9F08. Sleep ($822) blocks head, eyes and confirm, retains state.
  $9D1F saves and restores all four tables. $6EFC takes active flag
  into account on rebuild. DOS IDs 2,5 are droids; 68k uses a human flag.

### Action index: top + 2 * screen-left + 4 * screen-right (open=1)

| Index | Amiga | ST | Genesis | DOS | Observed action |
|---|---|---|---|---|---|
|0|9296|5A72|6A54|A0A5|68k levitation flag; DOS 512 movement updates|
|1|929E|5A7A|6A5C|A098|body healing (DOS budget 16 + last skill)|
|2|92A4|5A80|6A62|A0AF|armour +1 up to 4|
|3|92BA|5A96|6A78|A0C5|armour -1 down to 0|
|4|92F4|5AD0|6AB2|A01C|68k enemy confusion; DOS exit only|
|5|92CC|5AA8|6A8A|A0D7|last skill +1 up to 9|
|6|92E2|5ABE|6AA0|A0EC|last skill -1 down to 0|
|7|9304|5AE0|6AC2|9F18|area attack, not a guaranteed kill on 68k|

Amiga $87A1 affects gravity at $D6E8, cleared by $C084 (down).
$A146 heals body parts via $A114, skips some bionics. $18108
is the armour rating, not a new purchased suit. $18107 is also tested
on Medi Kit use ($AEAA); DOS $195D participates in healing.
$87B4 suppresses some attacks, $DF32 randomizes target direction and
counts $87C8 down from $200 per call, NOT per frame. $A230 uses
the Eye (item 5, not Stun Bomb) routine with $CFB8 terrain processing and damage callback
$A2D0. Do not copy its tile loop blindly: D2 is overwritten and
$CFCC tests D1 again instead of D3. DOS $1FD1 clears eligible positive
actor records (ten slots, abs(dx),abs(dz) < $800). No separate free
camera or armour timer was found among the eight entries.

## CONFIRMED — charge, drawing and port remnants

Amiga $18118, ST $136CC and Mission $18364 start as $0020 in the
loaded data, not a per-agent capacity. Amiga $5AAC and ST $22D8 add 1
at counter multiples of 64, cap 32. Sleep exit adds recovery / 16
before saturation ($9936/$60BC). Narcotics item $16: Amiga $9FD4,
ST $678C, Genesis $73F2. DOS table file $B7F0 entry $16 points
straight at consume ($A15B), not a direct cooldown reset.

Amiga $5B9A/$5BC2 and ST $23C6/$23EE draw energy and power from
$1810E/$1810A and $136C2/$136BE even with eyes open. The PSI word
is not the right meter input. ST moves plane bits under the label;
the 32-pixel power meter remains driven by suit charge. DOS $9CCA
reads $195F for the right gauge; $3580 is a separate countdown.

Amiga $63D0 resource 10 (D2 ADF $3BC00), ST ILGL: skip 34 bytes,
PackBits, four 40-byte planes per 320-pixel scanline. First three
planes retained, bases $6AB60 and $6A540, strides 40 and 120 bytes.
Panel x256 y3 64x133 incl. PSIONICS. Top sprites x208 y64,80,96
32x16; paired lower x208/224 y0,16,32 16x16. Palette $1228C / $EB8A.
DOS VGA $2701 reads CORPRTN4.DAT into VRAM $4048; four bytes per
8 pixels at file (SI-$4048)*4. $69B2 64x130; $769A + 64*n top,
$759A/$761A + 32*n lower. Palette DS:3E8D. The 130 rows are identical
to rows 3..132 of the 68k panel. The separate eye frames match too.
These are resource extractions, not full emulator screenshots.

Genesis: startup $32A -> $221A -> $22DE sets $FFFF2A34 to 32.
$32E0 regen on ($FFFF29AC & 63) == 0. $70BE wake adds
min(31, counter >> 8), counter increments by 2 per sleep update.
$72AC Use -> $734E + 22*4 -> $73F2. Even counter and intact item:
set 32, sound $33, no consumption. Odd or broken: $7220 consumes,
$ACFE applies damage (2 in test with no invulnerability), sound $35.
$6DB0 gate; $68F6/$6930/$696A eyes; $69A4 selector, table $6A34.
DO NOT enter directly. Writes to ROM at $692E; $5018 blitter still
uses ST addresses including $6A708 and $78120, no safe restoration
table at $69E4. Values $FFFF2A24 armour / $FFFF2A23 healing skill.
The Eye item ($760A) calls $763C and costs 150 Power, while $6AC2 calls the same routine directly and clears PSI instead. Inventory UI $33F8 reads
$FFFF2A26; $3406 uses 512 units for 32 pixels at VRAM name $E944.
HUD CRAM indices 0..7 match the ST palette at 3 bits per component.

## Tests and design (not implemented)

- Unicorn M68000 and x86-16: injected clicks, graphics calls stubbed.
  64 68k states per system and 27 DOS states including cancellation;
  traced dispatch, not every effect in full gameplay. Tested 68k
  threshold, repeated head, right meter read; DOS sleep guard.
- `python v38/test_psi.py v37.bin test07.gs1` for the private 4F case:
  verified Use (good/broken x parity), boot word, regen and sleep math,
  password and SRAM comparison with 0,1,29,30,31,32 in both campaigns.
- Proposal: separate panel state, substitute PSI << 4 at $33F8 only
  while open, invalidate both gauges on transitions. Preserve all
  equipment, the current slot, unrelated windows and suit consumers.
  Save only 0..32 at odd bus $201FD7 (+$2000 Mission), extend X21
  $F7C -> $F7D with existing checksum. Default 32 on legacy loads,
  reject values >32, reset temporary UI. Lab stays excluded.
  Keep passwords unchanged: byte 10 bit 0 already selects campaign.
  $8FAA..$92BC has four apparent gaps (zero-based byte:bit).
  Test all 16 combinations in both campaigns with corrected checksums
  and decode at $E94..$124A. $F9C and $1010 consume 0:1 and 2:1
  via mask 3, changing the equipment list. Only 10:1 was neutral
  outside password scratch RAM for this fixture. Six bits needed for
  exact charge. Do not overload the saved campaign bit.
- CONFIRMED separate bug in 38t8, not patched: $923C..$924C counts
  Gas Mask ($0F) up to one, then masks with 2 (always zero). Decoder
  $11DA..$11E6 uses 9:2. In both campaigns adding an intact mask left
  the password unchanged; toggling 9:2 restored it. Future fix: encode
  (count & 1) << 2 and retest against Face Mask and existing passwords.
- OPEN: live changes during sleep/modal redraws, rendering in all
  Genesis palettes and modes, real hardware. Existing game unchanged.

## 38t9 — implemented, 2026-12-20

Supersedes "not implemented" above. Build from the repository root:
`CYBER_ILGL=/private/ILGL.bin python v38/build.py /private/v37.bin /private/test09.bin`.
Use the unpacked file from the Atari ST filesystem (still internally
PackBits-compressed); SHA-256 checked in psi_graphics.py. Requires NumPy,
GNU m68k binutils and Unicorn. Keep the inputs and generated ROM private.
Output SHA-256 9df1104e20d7b1a1c797f87c92fa58c206292ea22f3b187f44c5f5eced94a42f.

- Checked Gas Mask encoder fbe763c, PSI in X21 8f43307. Old X21 checkpoints
  and passwords start at 32. The extra byte is appended separately, not read
  from the first temporary actor slot in work RAM. Lab saves stay disabled.
- $4EB2 follows the sprite upload. $9220..$9FFF and $D400..$D77F
  contain 139 tiles. No CRAM change. $184118 after normal HUD VBlank,
  $33F8 and $67D4: suppress Power and equipment writes while open; publish
  a 7x18 map on changes, four meter entries for 0..32, restore the names
  from $38AE0 plus $6738 and current Power on close. Eye indices are
  written atomically, never expose 3 to the interrupt handler.
- RAM $FFFF0890 active, +1 focus, +2 return eye, +3..5 eyes, +6 displayed
  map word, +8 displayed charge word. Never replace the native node $202A.
  $18306A intercepts pad only in world/inventory, $183808 draws focus
  after hotkeys, $183528 uses the free mouse's fresh left edge before
  Equipment. Head x23..32 y15..24. $1F290E Start, $6FB2 sleep and $2F80
  death/capture/ending clear selection. Item windows keep it but own input.
- DOS eye cycle; only triangle invokes the native $6A34 table. Empty eye
  cancels at >=30, otherwise no cast or change to eyes below threshold.
  No shared confirmation sound in the Amiga/ST/DOS selector. Effect 222
  uses Amiga $A238 (sample $0E), ST $69F0 ($1A), Genesis $7644 ($2F).
  DOS $9F18 calls $3E0B and $1FD1, not a confirmed separate PSI sample.
  Reuse Genesis Sound Test 18 ($2F, only once for 222) and 23 ($35).
  Narcotics remains unchanged even for droids: good/even refills invisible
  charge, odd fails and consumes. No head access for droids.
- PASS Unicorn 2.1.4 test_psi_input.py (v37.bin arg), test_equipment.py,
  test_psi.py (v37.bin, test07.gs1, test08.bin), test_storage.py. Set
  CYBER_ILGL for the tests as for build. Input test includes 108 cases
  per campaign, blocked clicks, nine pad slots and repair B release.
- PASS Genesis Plus GX libretro (stable-retro 1.0.2) from cold boot,
  both campaigns. Six-button pad on port 1, Genesis mouse on port 2 for
  mouse run (injected pointer coordinates, actual button event). All
  eight effects via pad, 111 via mouse, refusal, Power Pack + Flying Lead.
  Verified flags/stats, energy and return, not damage to every enemy type.
  Also original: Start, Mode, forced autosleep, death, Scanman Y with
  injected items; Up reached $5A32 and exit restored the eye selection.
  Measured every column in the natural regen run from 0 to 32 on 5F.
- OPEN: console timing, all modal windows, full ending sequence, real mouse
  comfort. Re-test on hardware before merging. Do not reuse t8 savestates.

## 38t11 — left edge

The 38t10 HUD began at column 33. Column 32 contains the right edge
of the Genesis viewport: 76543200 on straight rows, not a free black cell.
Extract ST x256..265, keep deviations from 7654320000 and treat zero
as transparent over the original Genesis cells. Do this at build time.
No additional plane or sprites. For 54 states use 18 rows of 8 names
at E040 (288 bytes per state); restore from 38ADE with a stride of 128.
149 unique tiles including meter, with unmodified separator tiles reused:
9220..9FFF and D300..D7BF, after held overlays and before scroll.
GX: 194 pixels changed at x258..265, y8..93 vs t10 with focus on
triangle. After Start, x256..319 y0..143 matched Equipment before opening.
Both campaigns: eight pad actions, 33 meter widths and mouse through
Power Pack, Flying Lead and low charge. Unicorn test_psi_input.py PASS.
