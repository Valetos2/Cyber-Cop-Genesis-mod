# Genesis 38t8 — vertical lock and pickup regression probe

SHA-256 test07: `933b69f1057c3fed5b9bef52032a21789df3784e39d04e4b85e95e6d816bb9de`.
SHA-256 test08: `4d9ce5ee3a41d1786f4786c343d615169eee6aa3c4450f45031be6974f14ac2c`.

CONFIRMED. $AC8C stores target pointer $FFFF2272. $ACC0 stores screen Y
at $FFFF29B0, $ACCA sets byte $FFFF2714. $A704 creates the shot;
$A7CE -> $1831EC adds pitch $FFFF01A8 to screen Y. Previously
$183202 clipped negative results to zero, limiting the angle to 40
(table $11456). This is in the extended look code; it does not prove a
bug in the unmodified game. $A808 uses the same lock byte to choose
$A9A6 vs $A9DA. The latter handles the stationary camera.

38t8: in non-pointer mode only, if locked and Y < -8, go to the
existing extended lookup at $183236, table $18DA00. -9 gives 42,
-8 gives 40. Leave the stock branch for the rest. No changes to
target selection, horizontal aim, collision boxes or shot origin.

PASS: `python v38/test_shot.py v37.bin test07.bin test07.gs1` with
private 4F case. Unicorn M68000 loads RAM only, not emulator timing.
Camera X2 Y2 ($FFFF30FC), $FFFF6BCC. Y = 39 - 93 = -54. Collision
requires center height >=392 (408 minus 16). Old angle 40: peak 365
in cell, tile $89. New 66: step 7, (668,405,12160), tile $49.
Also hits at pitch offsets ±4 and ±7 with same target Y. Compare
328 inputs x two cursor modes x two lock states. Only 92 steep locked
values differ. Run test_equipment.py separately for both campaigns.

OPEN: sudden upward view after pickup. For each of 10 items on saved
4F and 5 on fresh 5F, inject item pointer/ground selection then
press/hold/release (156,160) through the ROM mouse consumer. No
$FFFF01A8 writes or mode changes on either build. Does not simulate
movement onto a cell, VBlank timing, hardware packets or transitions
between pointer and look. Need a pre-click repro; inspect $FFFF01A0,
$FFFF0188 and writes to $FFFF01A8. Emulator cause not established.
