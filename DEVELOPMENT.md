# Development and building

## Stable v40

The [v40 release notes](RELEASE_NOTES_v40.md) list the exact hashes. Use Python 3.10+ and the local [40t09](docs/reverse-engineering/TEST_40T09.md) image for the desired system. Each command is independent. This step only needs the standard library and refuses to replace an existing file.

```text
python -B v40/release.py /private/Cyber-Cop_v40_test09.bin build/Cyber-Cop_v40.bin
python -B v40/release.py /private/Cyber-Cop_40t09_32X_09.32x build/Cyber-Cop_v40_32X.32x
```

For the optional test, provide both results, NumPy, Windows with .NET Framework and an x86 PicoDrive libretro core on PATH. Use a new directory outside the repository for captures. The reference frames use the same local core as the [40t09 checks](docs/reverse-engineering/TEST_40T09.md).

```text
python -B v40/verify_release.py build ../private/v40/check-release
```

Earlier steps require additional local inputs. See the [development index](docs/reverse-engineering/README.md) for individual builds and tools.

## Previous release v38

The [v38 release notes](RELEASE_NOTES_v38.md) list input and output hashes and the optional scrolling logo. Game data, computer disk images and saved games remain local. The historical v38/build.py produces **38t13**. Use **v38/release.py** for the release.

With a standard 38t32 cartridge, Python 3.10+ and its standard library are enough. Use a new output filename.

```sh
python3 v38/release.py /private/38t32.bin build/Cyber-Cop_v38.bin
python3 v38/release.py /private/38t32.bin build/Cyber-Cop_v38_logo.bin --logo
```

For the longer build install NumPy, Unicorn 2 and GNU m68k binutils (prefix `m68k-linux-gnu-`). Use normal Python with assertions enabled. Start from verified 38t13 or supply both resource inputs for the earlier v37 step.

```sh
python3 v38/release.py /private/38t13.bin build/from13.bin

export CYBER_ILGL=/private/ILGL.bin
export CYBER_MISSION_ADF=/private/mission.adf
python3 v38/release.py /private/v37.bin build/from37.bin
```

The v37 route needs the unpacked Atari ST ILGL sheet (22,016 bytes, validated by v38/psi_graphics.py) and Amiga Mission Disk resource 24 (validated by v38/robot_shading.py). From 38t13 the builder runs Lab 07, Lab 09 in both mode, Lab 10 Max, then 38t14 through 38t32 in a temporary directory. It verifies standard 38t32 before labeling, checks the output hash and refuses to replace an existing file. See [verification](DEVELOPMENT_STATE.md) for the exact inputs used on release day.

### Historical reproducible v35c builder

To build v35c, use Python 3 (the builder itself only requires the standard library):

```sh
python3 sources/build_v35.py /path/to/Cyber-Cop.bin /path/to/Corporation.bin build/v35c
```

Both inputs must be your own correct original, uncompressed ROMs. The build scripts verify their SHA-256 values:

- Cyber-Cop: `98838ed8d69349ab64a99e4a4e0ea72843d47b175b69fda36957283932f0aba9`
- Corporation: `226368b1693af2db21bb1cc640b94d5b021c9ff20fcb86207d2b76590503cc98`

The build reconstructs v34, applies the MouseLab Direct integration and v35c changes, and generates a BIN, IPS patch and symbol JSON. The patched ROM is a **local output, not a project distribution file**.

Expected v35c ROM SHA-256: `fc4ac6984e0499d5bfbf7c18df0c3a153e077c9f67973b57edb1981b14b2fde4`.

See [detailed build notes](sources/BUILD_RU.md), [release notes](RELEASE_NOTES_v35c.md) and [test results](docs/v35c_TEST_RESULTS.txt).

**Precomputed source inputs:** `sources/v35/boot_vram.bin` is a VRAM snapshot used by the current build process; `sources/v34/easter_tiles.bin` contains custom tiles. The VRAM snapshot may incorporate original game graphics; the project's Apache 2.0 license does **not** grant rights to third-party material within any generated data. A self-contained ROM-driven asset extractor is a possible future improvement.

## Why older source directories are retained

A source-dependency review was done when v36a was merged into `main`:

- `sources/build_v35.py` rebuilds v35c using **`sources/v13/` → `sources/v34/` → `sources/mouse_lab/` → `sources/v35/`** in that order. These are build dependencies, not redundant leftovers.
- The v37 builder remains at `v36/build.py`; it starts from a locally produced **`v35c/Cyber-Cop_v35c.bin`**, loads **`v35c/symbols.json`** and **`v34/symbols.json`**, and uses scripts/data from **`mission_port36/`**, **`amiga_research/`** and **`v36/`**. The prebuilt v35c BIN is intentionally not committed: build and runtime tests depending on it cannot be performed from a pristine source checkout alone.
- `atlas39/` (the source for Atlas 40) also reads files produced by **`atlas37/`** and the v36 ROM research/build environment. A directory's older number therefore does **not** prove it is safe to remove.
- Root `v13/`, `v33/`, earlier atlas revisions and historical tests preserve alternative build/test paths and reverse-engineering evidence. Some are not on the latest build path, but that is **not sufficient justification for deleting archival research**.

No historical directories were removed **during** the v36a merge. A later focused Atlas cleanup removed obsolete Atlas outputs and the no-longer-referenced `atlas35/` and `atlas38/` trees, retaining `atlas37/` because it is used by `atlas39/`. All removed material remains recoverable from Git history; game build directories were not changed.

## Historical builds and research

Older build scripts remain in `v13/`, `v33/` and `v34/` to preserve the development history. The previous v34 build is:

```sh
python3 v34/build_v34.py /path/to/Cyber-Cop.bin /path/to/Corporation.bin build/v34
```

Some earlier test scripts require original ROMs, intermediate historical builds, Fusion GST snapshots or local fixtures not shipped in this repository. Testing under Unicorn/Capstone/Pillow is a targeted research technique, not a substitute for complete playthrough testing or real hardware verification.

## Offline atlas: Atlas 43 and historical r37

**Atlas 40** adds both campaigns (32 maps), bilingual UI, preserved view settings and richer map markers. Its source tools and [current Russian documentation](atlas39/README_RU.md) are retained under `atlas39/`; fully generated HTML/image packages are separate from source-only files. The directory name is historical and the companion site now includes the [PSI guide](https://valetos2.github.io/cyber-cop-atlas/).

Retained `atlas37/` scripts are required by the atlas generator in `atlas39/`. Old generated r37 HTML, map images, CSV and JSON under `atlas/`, and superseded `atlas35/` and `atlas38/` source trees, were removed from the current branch. Their contents can still be recovered from Git history. Atlas revisions are independent of game versions.

**Rights note:** HTML embeds game imagery, and PNG/JSON/CSV outputs contain material extracted from the original game. These resources are acknowledged for their original copyright owners; they are **not** relicensed under Apache 2.0. Publishing them does not establish that redistribution rights have been cleared.

A future alternative would import a user-provided ROM and extract visual resources locally in the browser.

## Repository policy

- **Never commit original or fully modified commercial ROM files.**
- Release approved standalone IPS patch files in `patches/` and script/tool sources in `sources/`.
- Include supporting documentation and tests, with limitations stated clearly.
- Store Atlas 43 builder sources under `atlas39/` and its required legacy generator sources under `atlas37/`. Distribute fully generated image-containing Atlas packages separately.
- Historic files and experiments should not be deleted merely because they are absent from later update packages.
- Keep user-supplied save data, credentials, emulator states, full ROMs and temporary builds out of commits.

See [CONTRIBUTING.md](CONTRIBUTING.md), [NOTICE](NOTICE), and [ORIGINAL_GAME_CREDITS.md](ORIGINAL_GAME_CREDITS.md).
