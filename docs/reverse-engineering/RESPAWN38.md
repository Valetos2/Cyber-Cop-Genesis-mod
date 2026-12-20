# 38t2 — temporary floor state

CONFIRMED 2026-12-20: v38/build.py, respawn.py, test_respawn.py, test_storage.py.
Base v37 and item logic: [STORAGE38](STORAGE38.md); test01 source b7dcd069.
Build dependency added: GNU binutils for m68k-linux-gnu (tested 2.44), Unicorn
2.1.4. Use the same private v37 input as test01. Never publish generated tables.

```
python v38/build.py /path/to/v37.bin /path/to/Cyber-Cop_v38_test02.bin
python v38/test_storage.py /path/to/v37.bin
python v38/test_respawn.py /path/to/v37.bin /path/to/Cyber-Cop_v38_test01.bin
```

SHA-256 a9ce253a36dbc39d24e2aeb711c85dfcee0690728d62c59fde26c623d7e8595a.
Extra code at $1F4400, per-map offset/normal/damaged lists at $1F5000
generated locally by executing v37 loaders. Ends before Z80 boot $1F8000.

## Hooks and state

- $3302 counts calls while the world callback is $2106. The original destroyed
  fuse routine attempts a random switch every 20 x 256 world updates. This is
  not a deterministic time to repair the entire panel. New counters run on
  the same updates, independently of fuse UI resets. Duration 4608..5631
  from floor, VBlank and existing RNG state (no extra RNG calls).
- $4A80 snapshots the old floor ($2608) before the item scan. First departure
  with changes arms a timer; later exits do not reset it. Accepted elevator
  checkpoint returns to $1F23F6 before the destination is assigned; consult
  $218E and $8E58 there. A password-only save snapshots without starting it.
  At zero mark expired ($FFFF), release device records but do not change the
  live map. On $4A40 reload clear the expired row; otherwise replay debris,
  devices, then pickups. $49F0 protects pickups in a destroyed beam's path.
- $3FC2: index the initial constructor list, skip killed ordinals. Live-only
  bindings of 10 pointers at $FFFF1BA0; $68D8 marks released bindings before
  reuse. Include negative HP during a death animation except the reversible
  $801C shutdown. Do not bind scripted reinforcements, ambient actors or
  projectiles. Initial lists: Original 56 (max 10), Mission 29 (max 6).
- 763 + 1075 scenery entries, maximum 140 per map. Include cameras, alarms,
  hologram projectors, emitters and beams, plants, chairs, desks, destructible
  barrels, empty capsules, crates, stools and physical fuse box. Fuse switch
  logic remains independent. Exclude quest capsules $96 (produce a pickup),
  scripted triggers/respawn cells and indestructible Mission barrels.
- $7FE8 reserves a device before consumption. The former call to $AB3E
  falls through to $AB72 damage; resolve the bounded position without damage
  or clobbering Z before the existing 3x3 fallback. Lab maps bypass persistence.

## SRAM

SUPERSEDED test01 length $CDA for writing only. $F7A includes 672 new bytes
under the same rolling check after the 2304 extra pickup bytes. Per campaign
$201A93..$201FD1 odd lane (+$2000 Mission), leaving 23 bytes. $FFFF1900:
16 x 22-byte rows (timer word, initial-kill mask word, 18 bytes prop bits).
$FFFF1A60: 160 shared words (floor << 12 | map offset; $FFFF = unused).
Older supported records initialize empty state. Do not downgrade upgraded slots.
No new airlock save. No test map writes. Store copies before upgrading.

PASS CPU: all 32 initial map and actor buffers match v37; native hits on all
listed scenery, alternating initial kills, real death callbacks, released slot
reuse, cold continue, concurrent timers and expiry on and off the floor, device
overflow/reuse, beam overlap, migration, both full warehouses and bank isolation.
Older SRAM/access, fuse, lights and disruptor checks used zero RAM in place of
a GST; disruptor fixture needs $2944 initialization. OPEN: real console timing,
long sessions, controls and screen transitions. No hardware run claimed.
