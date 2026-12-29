# brazuca-nx

**2014 FIFA World Cup Brazil** (Xbox 360) on the Nintendo Switch, as native homebrew: no emulator. The game's code is
statically recompiled with [ReXGlue](https://github.com/rexglue/rexglue-sdk) and compiled for the Switch. Its graphics go
through the renderer of [reNut](https://github.com/masterspike52/reNut), a PC port of another Xbox 360 game, which takes the
game's Direct3D calls; [ChanseyIsTheBest](https://github.com/ChanseyIsTheBest)'s ports adapted it to draw with
[deko3d](https://github.com/devkitPro/deko3d), devkitPro's graphics library for the Switch. No overclock is needed.

> [!IMPORTANT]
> This repository contains **no game data**. You need your own copy of the Xbox 360 disc and its title update 1. The four
> editions of the disc hold the same program, so one build serves them all; each has its own title update:
>
> | Disc | Media ID | SHA-256 of `default.xex` |
> | --- | --- | --- |
> | USA (English, French, Latin American Spanish): the most tested | `290A9ADA` | `894e552f…5fa9` |
> | Brazil (English, Portuguese) | `553FCC9A` | `63e6ebaf…14bd` |
> | Europe (French, Spanish, Dutch) | `12BDAEFA` | `27b3244c…1c37` |
> | Europe (English, German, Italian) | `5D31A745` | `cb394773…e2bf` |

> [!TIP]
> **Install it with the [installer page](https://xsaja.github.io/brazuca-nx-installer/)**: it makes the folder below from
> your disc image and its title update, in your browser. Your files never leave your computer.

## On the SD card

```text
/switch/brazuca-nx/
  brazuca-nx.nro
  brazuca.toml          (your settings; written at the first start when it is missing)
  game_root/            (the files of your disc)
  update/               (title update 1 of that disc, as it comes: default.xexp, patch.bh, patch.big, dlc/)
  deko3d_shaders.bin, deko3d_shaders.bin.idx, pipeline_list.bin   (optional: the shaders ready made, so the first match
                        does not stop to compile them)
```

Logs, saves (`renut/`) and the shaders the console compiles are kept in the same folder. A folder from the builds before the
project had this name can simply be renamed from `wc14-nx` to `brazuca-nx`: the saves stay, and the options in its
`wc14.toml` are copied to `brazuca.toml` once.

The game's last squads (optional: the Xbox 360 packages `Squads 20140715100426` and `Assets 20140715100353A`) are saved data:
unpacked, each goes to `renut/B13EBABEBABEBABE/454109D4/00000001/<name>/<name>`, and the game opens them by itself at its
start. The installer page does it.

> [!CAUTION]
> **Launch it through a forwarder made with [Sphaira](https://github.com/NaGaa95/sphaira)**, from the HOME menu, with a
> **39-bit address space** and **4 CPU cores** (Sphaira's defaults are 36-bit and 3), so the game gets what it needs. If you rename the folder or the NRO, make the forwarder again: it
> keeps the old path.

## Controls

In the menus the face buttons work **by letter**, as on the Switch: A accepts, B goes back. In the match the **Classic**
controls work **by place**, as on the Xbox 360 pad, and the game's own button prompts say so:

| Button | Attack | Defence |
| --- | --- | --- |
| **B** (below) | Short pass | Contain |
| **A** (right) | Shoot | Tackle |
| **Y** (left) | Lob pass, cross | Sliding tackle |
| **X** (above) | Through ball | Goalkeeper rush |

ZR / ZL are the triggers, R / L the bumpers, + is Start and − is Back. Up to four players: a pair of Joy-Con, single Joy-Con
held sideways, Pro Controllers. **+** or **A** skips the walk-in before a match, on any controller, once the teams are on
screen; the short stadium film before it cannot be skipped with +.

**L3 + R3** (both sticks pressed) opens the port's own menu: picture, frame rate, sound, unlocks, controllers, log.

## Settings

Everything in the menu is saved in `brazuca.toml`. The ones worth knowing:

| Setting | What it does |
| --- | --- |
| `frame_cap` | `"Auto"` (default): 60 frames a second in play, 30 in the scenes the game itself runs at 30. Also `"60"`, `"30"`, `"Off"` |
| `msaa_level` | Edge smoothing: 1 (off, default), 2 or 4 samples |
| `wc14_handheld_ram_1600` | Handheld: the memory at 1600 MHz, one of the console's own modes, so the match runs closer to full speed. On by default; it uses more battery |
| `wc14_audio_stereo` | The sound mixed in two channels from the start: less work, nearly the same sound. On by default (the menu's "Stereo sound mix"); off: the game's own six channels |
| `wc14_unlock_...` | What the game keeps locked, one switch for each kind: the match phases of Kick Off (a final), classic kits, the World Teams, balls, campaigns, goal celebrations. Off by default; nothing is written in your save |
| `log_level` | `"warn"` (default) writes only what goes wrong. `"info"` (**Log: Full** in the menu) writes everything a report needs |
| `cache_write_behind_mb` | The memory (32 MB) the replay recording goes through on its way to the SD card, so a slow card does not stop the match. `0`: straight to the card, as before 1.0.2 |
| `wc14_classic_switch` | On by default: the Classic controls by place in the match. `false`: by letter, as 1.0.0 had them |
| `input_xbox_layout` | `true`: every face button by position, the menus too, as on the Xbox 360 pad |
| `[input_p1]`, `[input_p2]` | Each player's buttons |

## Performance

At the console's stock clocks, 720p, measured on one console: 60 frames a second in play, with the match's own simulation (30
steps a second on the Xbox 360) at 29.96 docked and 29.84 in handheld. Short dips remain in crowded moments. The measurements,
run by run, are in [docs/wc14-notes.md](docs/wc14-notes.md).

## Reporting a problem

1. Press **L3 + R3**, set **Log** (*Registro*) to **Full (info)**, save, and open the game again.
2. Make the problem happen, then close the game.
3. Send the `logs` folder, with a screenshot if it can be seen. Then set **Log** back to **Normal**.

The logs of the last 20 runs are kept.

## Not available

What the game took from EA's servers is gone with them: online play and *Story of Finals*, whose matches were downloaded.

## Building and documentation

| Document | What it explains |
| --- | --- |
| [docs/building.md](docs/building.md) | How to build the PC test build and the Switch NRO |
| [docs/wc14-notes.md](docs/wc14-notes.md) | This game: its files, the renderer's layout, every finding and what the console measured |
| [docs/fifa-360-porting-guide.md](docs/fifa-360-porting-guide.md) ([español](docs/fifa-360-porting-guide.es.md)) | For porting another Xbox 360 FIFA: what this port learned, with its figures |
| [docs/base-readme.md](docs/base-readme.md) | The base this port started from, `renut_nx_ultimate_base` |

The settings and source files keep the prefix `wc14_`, from the project's first name.

## Credits

- **[ChanseyIsTheBest](https://github.com/ChanseyIsTheBest)** — `renut_nx_ultimate_base` and the ports it gathers.
- **[Tom Clay](https://github.com/rexglue/rexglue-sdk)** — the ReXGlue SDK, built on the work of the
  **[Xenia](https://xenia.jp)** team.
- **[masterspike52](https://github.com/masterspike52/reNut)** and reNut's contributors — the Direct3D-level renderer.
- **[JohnJames29](https://github.com/JohnJames29)** — PES18-NX (the handheld memory profile, among others) and the NX Controller
  Integration Guide.
- **[StevensND](https://github.com/StevensND/nfsmw-nx)**, **[nebadasSwifty](https://github.com/nebadasSwifty/masseffect-nx)**,
  **[hedge-dev](https://github.com/hedge-dev/XenosRecomp)**, **[plume](https://github.com/renderbag/plume)**,
  **[devkitPro](https://devkitpro.org)**, **[switchbrew](https://github.com/switchbrew/libnx)** and
  **[Kenney](https://www.kenney.nl)**.
- The full list, with the other ports whose fixes are here: [docs/base-readme.md](docs/base-readme.md#credits) and
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Legal

An unofficial fan project, with no affiliation with FIFA, Electronic Arts, adidas, Microsoft or Nintendo; all names and
trademarks belong to their owners. This repository contains no game files and no code generated from the game: everything
made from it is made on your own computer, from your own copy. Running homebrew needs custom firmware, which breaks
Nintendo's terms of service and can get a console banned.

GPL-3.0 (see [LICENSE](LICENSE)); the SDK keeps its BSD-3-Clause license.
