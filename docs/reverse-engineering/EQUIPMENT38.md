# Genesis 38t7 — Equipment

ROM SHA-256 `933b69f1057c3fed5b9bef52032a21789df3784e39d04e4b85e95e6d816bb9de`.
CONFIRMED by v38/test_equipment.py (Unicorn M68000) and native tables.

- $FFFF2F50: 13 groups of four bytes. Negative byte = vacant; bit 6
  distinguishes broken copies. $6738 reads the first byte per group;
  $67D4 indexes the 6-byte records at $6810 (name address, on, off).
  Ten records have addresses, three are zero. $4EB2 loads the HUD map
  from $38A9E. Short red wrist and belt plates are baked into the tiles.
- $23C6 supplies the preset. Custom: $10852 copies $106CE to $FFFF4692
  (count, remaining capacity, four IDs). $FDB0/$FDFE allocates purchases
  by remaining capacity. $2C22 copies the IDs and $2C64 inserts extras.
  $6ACE/$6B52 takes the first free non-reserved position below 40;
  $6D84 repacks a four-byte group after dropping. Do not infer pockets
  from item type. Preset grenades are at both 2 and 4.
- DESIGN, screen left to right: head 0, upper arms 4/12, chest 8,
  forearms 16/24, wrists 20/28, outer legs 36/48, thighs 40/44.
  Wrist associations are new shortcuts, not native dynamic markers.
  Group 32 is reserved: $F8DC8/$374A draws a blank at index 32.
  Leave the belt alone. The lab puts Flying Lead in group 0.
- v38/equipment.py hooks v35c free_down+8 ($183528) after fresh LMB
  test D5 bit 0. Existing UI node $FFFF01B0 has priority. No action
  in sleep or outside free-pointer flow. No per-frame hover work.
  Compare live $FFFF21BA against distinct group bytes. Cycle locally
  but pass first global copy in D1 to $6E98: native scrolling coalesces
  identical copies. Reuses repair cancellation, name, icon, count and
  drop eligibility. No cursor move, item use or new persistent state.
- PASS both campaigns, real mouse consumer with injected packets, tile
  names, late pickup and removal, last slot, cold Continue, quick taps,
  held drag, old arrows, item windows, Power Pack with Flying Lead and
  Use (394 to 512). Panel waits/graphics omitted in charging test.
  OPEN: hardware pointer feel.

## 38t8 — reserved devices, supersedes 38t7 wrist/belt interpretation

CONFIRMED, Genesis intermediate SHA-256
`714fb8cb2c9383f1004abd0fee13e3bd268c82de193b333f93b0fc40688bddbb`.
Slot 32 is a watch, not an empty slot. The blank icon is its background.
$4DAC -> $3954 (also compass ID 31) -> $9978 advances BCD time and
services Bomb; $99DE tests the slot index and draws $FFFF219C as five
tiles at $EC36. Enter $99DE directly for immediate display without
advancing either counter. Do not remove $9978 or resequence inventory.
PASS test_equipment.py: two clicks at 12:59:59, no timer changes;
one real tick advances to 13:00:00 and Bomb 10 -> 09. Clock remains
accessible by normal scrolling. Lab lead shortcut finds the head copy.

CONFIRMED by device tables and disassembly, not live platform tests:
screen order is belt / viewer's left wrist / viewer's right wrist.
Group 5 is reserved for Flying Lead (ID 6); 7 uses Compass (31);
8 selects the watch by pointer even with a blank item byte.
Coordinates of the three 68k records are (417,102), (400,112), (434,112).
Each record is 16 bytes, last two longs are handlers. Entry 8 press
pointer low word, group select, watch select and clock check respectively:

- Amiga Disk 2 (SHA-256 prefix 196078352d87e9c9): $8D70, $96B4, $970A, $BCAA.
- Mission (14c7f3a97dc3eb65): $88E8, $922C, $9282, $B876.
- ST game.bin (6bf2063fc28f8dbd): $55A8, $5E42, $5E98, $85A8.
- DOS CORP.EXE (63dbd42ce299142e): table at file $3DA3, stride 12.
  Code relative to $1CE30: $24A9 hit test, $2454 press. Belt selects
  group 5 ($B6DB, DS:$2BB3, ID 6 at $2766); both wrist handlers
  return immediately ($2C61). This only establishes mouse behaviour.
