# 38t3 — permanent bomb breaches

Confirmed 2026-12-20. Builds on [temporary floor state](RESPAWN38.md)
and [64 pickups per floor](STORAGE38.md). Same build dependencies and v37 input.

## One detonation per normal campaign

- The equipment check at $FD84 takes the unique branch $FD8A for item
  $0B (Bomb). No pickup $38 supplies another Bomb on any of the 32 maps.
  Revisit this one-event design if adding new bomb sources.
- Placement ($95F0/$9652) stores the cell at $FFFF2192 and floor at
  $FFFF2196. The timer path $9990..$99C4 dispatches $96FA on that floor.
  Record A4 at $9784: terrain processing after effect allocation, not
  planting, a failed allocation, or the player's position.
- On load, finish_map at the call site $1F14FC lets $4966 resolve geometry
  first. For the matching floor remove only $81 walls at offsets -8..+7
  in both axes within X=1..78, Y=1..48. Never run blast damage again.
  Retry put_devices after clearing walls: a disruptor may have been
  installed in the new passage. Test maps skip recording and replay.

## Memory and compatibility

$FFFF1BA0 holds (native floor << 12) | cell offset (0..3999); $FFFF
means none. Temporary actor bindings now begin at $FFFF1BA2 (10 longs).
The word is outside the expiring floor rows. A new game clears it.
Normal save points include it; no save on detonation or password extension.

X21 length $0F7C. The two bytes at $201FD3/$201FD5 (+$2000 Mission)
leave 21 bytes per bank. Check both length bytes for checksum and restore:
test02 ($0F7A) omits this word, even if its padding looks valid. Old
v37/test01/test02 saves start with no breach. Keep backups for downgrade.

## Reproduction

```
python v38/build.py /path/to/v37.bin /path/to/Cyber-Cop_v38_test03.bin
python v38/test_breach.py /path/to/v37.bin /path/to/Cyber-Cop_v38_test02.bin
```

Output SHA-256: 1d5bc8bb7994c2cc657ec2ba2f51ca43bded3c386517fed63b75d70e2cca67fb.

PASS Unicorn M68000: 160 live wall-mask comparisons against test02 ($96FA,
before alarm/audio), nearest walkable center and four corners on each map.
Travel, expiry, cold Continue, independent banks, full warehouses, broken
pickup and disruptor in breaches, new game, lab guards, failed allocation,
old padding and upgrade. Storage and temporary-state suites also pass.
Hardware and full-system playthrough not tested here.

## CONFIRMED — blast limits and off-map camera (same 38t3 SHA)

- $9652/$96C0 need a zero cell (current or 3x3 fallback). A synthetic
  16x16 solid square minus center lost all 255 walls. Scanned zero cells
  on 32 fresh maps; confirmed maxima by $96FA. Original G (68,10) or
  (66,11): 95. Mission G (29,24): 90 in a walled pocket; (47,18): 89
  with a path to the lift. Atlas coordinates, 4-neighbor connectivity
  allowing doors; not a full traversal test. Original G (66,10) covers
  98 but $82 blocks placement. Counts exclude the protected outer rim.
- $97B2 via $F8DA6 masks to 6 bits, calls $7B12 for the fuse, clears
  types 0..8 and $23, otherwise uses $113E4 ($FF unchanged). The Mission
  projectile override at $AB78 is NOT used. $9C/$9D/$9E all become zero.
  $96 becomes $25. $4B is unchanged alone; emitter to $4A clears the next
  three bytes unconditionally, even beyond the square. Actors follow a
  separate overlap/damage path ($980A, $9F44, $9812 sound, damage 30).
- All 32 loads: $FFFF305A..$FFFF3FF9 = 80x50. All 256 border cells
  are normal $81. $FFFF300A..3059 and $FFFF3FFA..4049 are also $81
  (80 bytes each). $3BD2..3BE8 skips out-of-bounds cells, but $D18C
  tests raw neighbors at +/-80 and +/-1, suppressing shared faces.
  Horizontal neighbors wrap to adjoining rows. Guard rows are not rooms.
- Native capture: v36/compare_barrels_lamp04.py frame calls and decoder
  after normal $4832, no synthetic scene. Write both camera records
  (X, height, Z) in 1/256 units, height 270. Original 5F (39,54)
  angle 540 and Mission Warehouse (83,6) angle 890, intact map.
  First view unchanged if border removed; clearing guard rows instead
  changes 23613 of 24576 pixels. Original 5F (39.5,45.5) angle 0 with
  cell (39,0) cleared shows only the backdrop through the opening.
  This tests rendering only, not movement or collision outside the map.

## 38t4 — repeat hits on laser emitters (supersedes 38t3 above)

CONFIRMED 2026-12-20: both $97E0 (Bomb, A3) and $AB98 (damage, A2)
reach the same destructive case on a broken emitter: $4A & 63 is still
10, mapping to $4A. On 38t3 all 89 real emitters lost three test drops
placed after a first hit. Guard each of the next three bytes by exact
live beam value $4B; preserve native A5/A4 increments. No SRAM changes.
PASS Unicorn: python v38/test_beam.py /path/to/v37.bin (active beam,
repeat hit, blast, broken and intact items, disruptor, travel, Continue).

## 38t4 — lift safety

CONFIRMED 2026-12-20: $97B8 now preserves type $23 (interior panel)
and $08/$48 (open lift or keypad). Formerly $97C6 branched to the
same clear as walls. Losing bit 6 on an open door also breaks the
orientation restored by $9D00. $A4/$E4 and $0C already survived.
PASS Unicorn: python v38/test_lift_blast.py /path/to/v37.bin.
All 56 lift assemblies closed/open: nearby scan $9E4A and interaction
$727C for both panels, external call and door callbacks, level 7
destination acceptance, travel, cold Continue, return. The harness
sets interaction positions; it does not walk to inaccessible cabins.

## 38t4 — doors and recovering robot

CONFIRMED 2026-12-20. Same v37 input as above; use 38t4 output name.
SHA-256 edcb2ffc90f4cea272da10363455afd4c74eea0c5015138762a13b743d3e660a.
Same X21 length and location word as 38t3. Existing 38t3 breach records
also suppress ordinary doors. Keypad and lift doors remain intact.

- Before $4966 all 627 ordinary doors are $84. Clear only these inside
  the saved square before creating triggers $03/$43. After $4966 clear
  only $81 as before. $4A72 defers drops on original walls on this floor:
  otherwise a saved object above a surviving $C4 or $E2 can rotate it.
  Example: Original 5F, blast offset 3133, pickup 3693, door 3773.
  Replay devices and pickups after geometry; the saved object wins if
  an adjacent surviving door regenerated a trigger in the blast area.
- PASS test_doors.py v37.bin test03.bin: all 627 ordinary doors, expiry,
  travel, cold Continue, edge drops/devices, upgrade from both 38t3 banks.
  test_breach.py v37.bin test02.bin compares live maps allowing only the
  intended lift-panel difference in its 160 fresh-map cases.
- $980A's fourth update applies 30 damage via $983C..$984C. On initial
  $801C actors HP is 15. $C4B6 subtracts and branches on nonnegative:
  zero stays active. Negative HP enters $C4E0 unless already there;
  $38 = ($5054 result & 255) + 127. After 128..383 actor updates the
  counter goes negative, restores 30 HP and resumes $C2EA. The shutdown
  does not set the killed bit. No changes to robot code.
- PASS test_robot_blast.py v37.bin: all 30 initial instances, including
  injected repeat blasts to test the zero threshold, travel while asleep.
  PASS storage, respawn, lift and beam suites in Unicorn M68000.
  OPEN: hardware test; these checks do not time VBlank or emulate full VDP.

## 38t5 — Mission terrain parity

CONFIRMED 2026-12-20. Private Amiga Mission program SHA-256
14c7f3a97dc3eb65e2374c7b83fb5252acef8e9d0f7c0f9e2b88cdc8d1a0a7ff;
program bytes from $4000 match the decoded mission disk at $79000.
Executed $CBB6 (direct hit) and $B62E (Bomb terrain pass), both use
$13F32: $9C survives, $9D/$9E leave $5D/$5E, $95 becomes $D5.
Genesis 38t4 only used this table for direct hits. The 38t5 Bomb
hook selects the existing Mission table at destruction36c_table before
$97CE; only entries 28..30 differ. Original and lift safety unchanged.

PASS Unicorn: python v38/test_mission_blast.py v37.bin [mission.bin].
Both Amiga routines and 246 Genesis Mission objects incl. cold restore
and expiry. test_breach.py accounts for these three changes vs 38t2.

## 38t5 — robot and blast triggers

CONFIRMED 2026-12-20. Same v37 input as above, output 38t5 SHA-256
1b96e05d5f73447d0396fb1afead5a5a363deb467e51002ae326e485a1960cca.
No new RAM or SRAM fields.

- Supersedes 38t4 Bomb response only. Hook $983C inside the stock actor
  overlap loop ($9F44); the actor test includes collision extents, unlike
  the terrain square. For low ID $1C call Disruptor tail $AF1C with A0
  set to the victim, D4=$12. Bit 2 of the high ID byte starts the effect,
  $BD5E replaces the AI and $B426 replaces the damage handler. The draw
  routine $E6E4 decrements +$38 from 25 and releases via $68D8 on the
  26th submission. Snapshot counts disrupted initial robots immediately,
  including off-screen, but not ordinary reversible shutdowns. The same
  floor expiry rule as other defeated actors applies. Other damage unchanged.
- PASS test_robot_blast.py v37.bin: all 30 initial instances, 86-byte
  comparison to real device contact, rendering/release, cold Continue
  before first draw, expiry, inactive and recovered robots. Mixed probe:
  $811B still took 30, $801C at exact overlap limit was disrupted,
  one unit outside was not.
- Unchanged: timer $9990 checks floor, $96FA needs an effect slot.
  Every actual detonation ends at $977E -> $7D0E. Active $29BA blocks
  retrigger, no extension. Otherwise $1F1052 selects Original L3 or
  Mission L8: if $26F2 clear set gas (sound $23), else use normal alarm
  (sound $1F, countdown $29BC=500), also used elsewhere.
- $ADB4/$ADC0: $18 sensors survive, $4B beams disappear with their emitter.
  $8E spawn cells and $1B exits clear until reload. $AEC6 checks for
  inventory $1E, branches to $2EB0. Both Parking maps have two separate
  exit groups: at most 5/10 or 16/32 wiped by one Bomb.
  PASS test_blast_triggers.py v37.bin: all 128 alarm/gas combinations,
  130 sensors, 220 spawn cells, 42 exits, both ending entry points.
  PASS lift, doors, beam, Mission props, respawn, breach suites.
  OPEN: hardware test; these are M68000 procedure tests, not full games.

## 38t6 — Parking exits and False Alarm (2026-12-20)

Genesis SHA-256 `df65c72b09da4c594e311d697ffeefb82396d8ab82a387f19a210f2e643665d2`.

- SUPERSEDED: 38t5 exit erasure only. CONFIRMED: Bomb and direct cell
  damage ($AB72) use the same campaign-specific damage table. Set index
  $1B at $113FF and $257F11 to $FF (keep), formerly $00 (clear).
  No other gameplay bytes changed from 38t5. Of all 32 loaded maps only
  Parking has this low-six-bit type: 10 Original and 32 Mission, all $1B.
  At $AD82 height +$0A above +$2E still skips the floor check.
- PASS Unicorn M68000 test_blast_triggers.py: blast and cell hit at each
  exit followed by $AEC6 -> $2EB0 with embryo; no win without it or above
  the threshold. Both campaigns retain the exits after a blast covering
  one whole group, travel to G, SRAM save, cold Continue and return.
- CONFIRMED: no access terminal $A1 on Original L3 / Mission L8. Invoked
  False Alarm ($7CE4 -> $7CF8, stop before redraw $7DC2, audio stubbed)
  after each of two $7D0E calls. Clears $FFFF29BA and $FFFF29BC, leaves
  gas $FFFF26F2 and dose $FFFF272A intact. $32D2 -> $32DA still increments
  dose (72 -> 73 -> 74). Travel to G clears gas but keeps dose 74.
  No new terminal, sound change or alarm patch.
- PASS test_breach.py, test_respawn.py, test_mission_blast.py (Genesis),
  test_beam.py. OPEN: real hardware.
