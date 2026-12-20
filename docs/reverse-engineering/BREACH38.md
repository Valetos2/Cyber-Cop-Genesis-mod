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
