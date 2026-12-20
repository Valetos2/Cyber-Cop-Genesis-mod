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
