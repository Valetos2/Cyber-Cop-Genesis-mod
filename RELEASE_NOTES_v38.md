# Cyber-Cop v38 for Mega Drive and Genesis

26 December 2026 · 4 MiB · [Русский](RELEASE_NOTES_v38_RU.md)

This release consolidates 38t01–38t32. Compared with standard 38t32 it updates the menu version, version strings, cartridge titles and checksum. The starting equipment, including Drink, and the balance of 38t32 are preserved.

## Installation

1. Back up your game and SRAM. The full patch expects a raw 1 MiB Cyber-Cop dump without a copier header.
2. Apply one matching IPS to the original, v37 or either 38t32 variant. All four routes give the standard intro.
3. To scroll the logo with the text, apply `Cyber-Cop_v38_logo.ips` to standard v38. This option supports both logos.
4. Cold boot the new game. To resume, copy the SRAM under the new game's filename. Older emulator states may reference obsolete code.

| IPS | SHA-256 of input |
|---|---|
| `Original_Cyber-Cop_to_v38.ips` | `98838ed8d69349ab64a99e4a4e0ea72843d47b175b69fda36957283932f0aba9` |
| `v37_to_v38.ips` | `678c7b9f619fc4e345876362be1a24da57c1b6887234e90761124b322d78b311` |
| `38t32_to_v38.ips` | `d5cb59ab13e6cc065a86b48fe0d91e985965df2ce8310ad5f0bd9dfc69be018c` |
| `38t32_logo_to_v38.ips` | `08534043e7fb12198b9627973cf6b80e00b80727be337a092491b88589a4222a` |

| ROM | MD | SHA-256 |
|---|---|---|
| v38 | 4227 | `a3ee7e1bc7e8c56ab7f31a357e67fc09cecba59ebf5cb67e9b69301db1393016` |
| v38 + logo | D097 | `2751166bb3cba341189d7702e2ff8d9e09d107937f62eaea5be8a39afa721d55` |

## Changes since v37

### World and checkpoints

- Each floor remembers up to 64 items including the initial layout. If storage is full, the agent keeps the item.
- Bomb breaches survive lift trips and SRAM restores. Nearby doors, lift calls and the exits of both campaigns are protected against blast-related progression bugs.
- Defeated enemies from the initial floor layout stay dead after the floor timer expires. Temporary robot shutdowns, scenery recovery and ambient spawns remain separate.
- Both campaigns read v37 checkpoints. The original Cheat Mode blocks checkpoint writes on floor selection and lift travel, preserving the previous save.
- Sleep restores Energy twice as fast. Contact attacks and Mission biped pursuit have been corrected. Original uses revised floor schedules for slimes and ceiling robots.

### Agent and equipment

- The head panel provides eight PSI abilities with pad and mouse controls. Casting returns control to the world. The [atlas](https://valetos2.github.io/cyber-cop-atlas/) lists eye combinations and effects.
- Human agents have 32 PSI points and can cast from 30. The PSIONICS rating controls regeneration during play and sleep. Carter recovers at full speed, Allen at 25/32, Summer and Jaxxon at 20/32. Droids have no PSI.
- Click Equipment to cycle a group. Gun, Drink and Medi Kit show remaining charges after their names. Refill and Chemicals can top up partially used devices. Each Screen opens its image in Scanman with the controls available.
- Terminals charge the suit and gun together. Manual gun charging returns to the terminal and ignores buffered fire on exit. Repairs leave a working item selected.
- Nearby pickup selection stays within its nine entries. Passwords preserve the Gas Mask. Eye, grenades and Stun Bomb cannot trigger over unrelated panels.
- Agents can land on reachable supports and jump again under the ceiling. The grey robot uses a narrower collision area against the agent, preserving its original dimensions for projectiles, walls and other enemies.

### Rendering and input

- PAN is the startup mode. TILT is experimental. Draw distance ranges from 16 to 32 cells in steps of four, with a default of 24. Stripes and lamps start enabled, dithering disabled. These four preferences persist independently of campaign saves.
- Wall projection, sorting, sprite scaling and overlap handling are faster. Precomputed visibility for intact walls is suspended when a breach could be seen. Debug HUD is available under Cheats.
- Corrected door seams, distant holograms, sprite edges, ground contact and lamp perspective. Parking shows stars through open doors and allows outdoor jumps above indoor ceiling height.
- Mouse cursor updates run between simulation ticks. Left and right clicks step forward and back in ordered lists. Sleep menu navigation and lift cursor locking are corrected. Above-ground floors now carry an F suffix.

## Verification and limitations

Genesis Plus GX checks covered both campaigns and both ROM variants. Additional standard-build checks covered repair, lift travel, terminals, mouse controls and sleep. CPU tests covered item labels, PSI and Parking geometry. Full playthroughs and physical console testing of v38 remain open. Looking over walls or through complex doorways may still reveal rendering artifacts.

[Build instructions](DEVELOPMENT.md) · [Version history](docs/ROM_VERSION_HISTORY_EN.md) · [Technical log](DEVELOPMENT_STATE.md)
