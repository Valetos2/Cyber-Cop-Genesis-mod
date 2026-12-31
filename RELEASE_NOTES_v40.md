# Cyber-Cop v40 for Mega Drive, Genesis and 32X

1 January 2027 · 4 MiB each · [Русский](RELEASE_NOTES_v40_RU.md)

The first release with a language selector and a separate 32X edition of the game. Both editions include the original campaign and the Amiga Mission Disk, with 16 floors each. This release brings together the v39 test series and the work on localization in 40t01–40t09.

## Getting started

1. Back up your SRAM. Cold boot the image for your system. Older emulator states may contain obsolete code addresses.
2. Wait three seconds for English or press **Start**, **A**, **B** or **C** to skip the countdown. For Russian, hold **Right** while pressing any of those buttons. Releasing Right before confirmation returns the cursor to ENG and restarts the countdown.
3. A normal return to the intro retains the language and starts at the Kevin Bulmer memorial. Reset the console to choose again.
4. For full 32X acceleration, use **PAN** with wall dithering off. TILT remains experimental.

## Changes since v38

- **Localization.** New Russian story, menu, equipment and ending text incorporates artwork recovered from Valet2’s 2003 translation. Updated lettering, agent cards, shop, HUD, terminals, hologram, sleep button, crate markings and credits.
- **World and combat.** Agents carry more weight before slowing down. Barrels respect extended draw distance. Bombs open the roof on both Parking maps. The expansion gains a blue robot variant. Enemy attacks check for obstructions, including closed doors. Elevator rides no longer carry door sounds from the previous floor.
- **Graphics.** Fixed a PAN wall edge, missing parts of distant robots and the appearance of a closed door. The 32X edition uses the SH-2s to accelerate walls and large sprites while retaining distance shading and wall markings.
- **32X audio.** PWM effects are available in the sound test. Updated filtering, packing and playback.

## Building and verification

The [release builder](v40/release.py) accepts the matching local [40t09](docs/reverse-engineering/TEST_40T09.md) image. Each platform requires one input. See [build and test commands](DEVELOPMENT.md). Game images remain local.

| Image | Checksum | SHA-256 |
|---|---|---|
| 40t09 Genesis | 1958 | `9bf6cd18c26abf09bab0af1463e8154937eac2406890e4e026f5cdae3a1308a5` |
| 40t09 32X 09 | A330 | `2c4e5d2ba4105c269d247e4490d7eea9abec8611ac54efc3acd09db502b6020e` |
| `Cyber-Cop_v40.bin` | 003C | `5621197b244363937ab5d75fe948b4cfac93494058f1f751295c892408f2c210` |
| `Cyber-Cop_v40_32X.32x` | 8A14 | `35907550f1a7a78e947d841de83a2bbfcac87136d825dcef32245893a8cf54e0` |

Only cartridge titles, version fields and the checksum changed between 40t09 and v40. The [v40 test](v40/verify_release.py) ran all 16 combinations of platform, region (US and Europe), language and campaign on Windows x86 PicoDrive. It checked the language screen, the v40 menu, campaign entry and the selector after reset. The final images still need testing on hardware.

See the detailed results for [combat](docs/reverse-engineering/MARS_GAME06.md), [audio](docs/reverse-engineering/TEST_40T07.md), [credits](docs/reverse-engineering/TEST_40T08.md) and [HUD](docs/reverse-engineering/TEST_40T09.md).
