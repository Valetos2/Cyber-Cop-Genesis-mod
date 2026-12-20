# Genesis v38 test01 — 64 pickups per floor

CONFIRMED (2026-12-20, M68000 Unicorn 2.1.4). Base: v37 SHA-256
`678c7b9f619fc4e345876362be1a24da57c1b6887234e90761124b322d78b311`.
Build from the repo root, writing the private ROM outside the checkout:

```
python v38/build.py /path/to/Cyber-Cop_v37.bin /path/to/Cyber-Cop_v38_test01.bin
python v38/test_storage.py /path/to/Cyber-Cop_v37.bin
```

Output SHA-256 `cfd1e71ea4f14d458f273245ae18a51058d34aa7399da0ba45c9da9785443181`.
The title shows 38t1. v36/symbols.json describes the v37 input. Added code
starts at $1F4000, below Z80 boot and the SRAM window. ROM size, bank
filler, SRAM header, campaign offsets and checkpoint triggers stay unchanged.

## Live state

- $2944 clears the extension then loads the two campaigns' respective v37
  starting rows. Each floor has its old 16 triplets at $FFFF2A3A + 48*f
  and another 48 at $FFFF1000 + 144*f ($FFFF1000..18FF inclusive).
  A record is X, 49-atlasY, map type including bit 6 (broken); zero type
  means unused. Existing items and player drops share the same 64 slots.
- $4A80 commits the departure ($FFFF2608): clear both rows, scan 80x50,
  switch destination at the 17th item, stop after 64. $4A40 builds the
  arrival ($FFFF2606) with two passes through the native placement loop.
  Empty visited floors remain empty. There is no respawn from the ROM table.
- $96BA checks the live grid before either $6CB2 (Drop) or $9652 (timed
  bomb) can remove an item. Every group of four bytes lacking bit 5 in
  every cell is skipped; remaining cells use the native (raw & 63) >= 37.
  At capacity return the stock no-space result. A 65th attempt cannot evict
  a late record even when the new item would sort first. The ordinary 3x3
  search, item mapping and pickup RNG are unchanged.

## SRAM

Bus addresses below are for Original. Add $2000 for Mission; odd bytes only.
CC17 and the first $3DA X21 payload bytes are unchanged. X21 now declares
$CDA logical bytes: the extra $900 follow B4, which is independently protected.
$200805..$200891 hold B4 (sound/fuse); $200893..$201A91 hold extra rows.
The last Mission write is $203A91, inside $203FFF. 695 usable bytes per
campaign remain after the extra rows. The write at $F848C extends the X21
sum (rotate word left one then add each extra byte) before publishing X21.
$F8546 accepts the new length, $F85A0 verifies the additional bytes before
restore. $F8630 restores them before the map is built. Short records retain
the prior X21 validation and v37 pickup migration. No writes on Continue.
v37 rejects $CDA: keep a copy before upgrading. No new airlock save; after
a visit to Parking or Warehouse use a normal elevator checkpoint.

## Tests and limits

v38/test_storage.py uses game routines on a fresh CPU with only SRAM passed
between sessions. It supplies inventory fixtures and player positions, stubs
audio and display refresh, and compares actual map offsets and values to
v37 stock maps plus expected drops. It tests full old rows, mixed banks,
0/1 cycles, both boundaries, 3x3 and 65th refusal, replacement, travel,
all 14 lift destinations, all 32 full floors, sidecars, lab write guards
and sample corruptions. These are CPU tests, not an end-to-end video run.
OPEN: real console / clone flash cart, long sessions and hardware timing.
Enemy persistence is separate and has not been implemented.
