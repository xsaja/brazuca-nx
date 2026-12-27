# brazuca-nx

**2014 FIFA World Cup Brazil** (Xbox 360) on the Nintendo Switch, as native homebrew. The game's code is statically
recompiled with [ReXGlue](https://github.com/rexglue/rexglue-sdk) and compiled for the Switch, and its Direct3D calls are
drawn directly on the Switch GPU's own API, deko3d, by [reNut](https://github.com/masterspike52/reNut)'s Direct3D-level
renderer. No overclock is needed.

> [!IMPORTANT]
> This repository contains **no game data**. You need your own copy of the Xbox 360 disc and its title update 1. The port is
> made for the disc whose `default.xex` has the SHA-256
> `cb3947735a6f28579868151b040876ad75133b9688527eec65d3d529ed24e2bf` (media ID `5D31A745`). Other discs of the game do not
> work yet.

> [!NOTE]
> Version 1.0.0 is in preparation: there is no release to download yet.

## On the SD card

```text
/switch/brazuca-nx/
  brazuca-nx.nro
  brazuca.toml          (your settings; written at the first start when it is missing)
  game_root/            (the files of your disc)
  update/               (title update 1, as it comes: default.xexp, patch.bh, patch.big, dlc/)
```

Logs, saves (`renut/`) and the shaders the console compiles are kept in the same folder. A folder from the builds before the
project had this name can simply be renamed from `wc14-nx` to `brazuca-nx`: the saves stay, and the options in its
`wc14.toml` are copied to `brazuca.toml` once.

> [!CAUTION]
> **Launch it through a forwarder made with [Sphaira](https://github.com/ITotalJustice/sphaira)**, from the HOME menu, so the
> game gets the memory and the four CPU cores it needs. If you rename the folder or the NRO, make the forwarder again: it
> keeps the old path.

## Controls

The face buttons work **by letter**, as on the Switch: A is A, B is B. ZR / ZL are the triggers, R / L the bumpers, + is
Start and − is Back. Up to four players: a pair of Joy-Con, single Joy-Con held sideways, Pro Controllers. **A** skips the
walk-in before a match, on any controller.

**L3 + R3** (both sticks pressed) opens the port's own menu: picture, frame rate, sound, unlocks, controllers.

## Settings

Everything in the menu is saved in `brazuca.toml`. The ones worth knowing:

| Setting | What it does |
| --- | --- |
| `frame_cap` | `"Auto"` (default): 60 frames a second in play, 30 in the scenes the game itself runs at 30. Also `"60"`, `"30"`, `"Off"` |
| `msaa_level` | Edge smoothing: 1 (off, default), 2 or 4 samples |
| `wc14_handheld_ram_1600` | Handheld: the memory at 1600 MHz, one of the console's own modes, so the match runs closer to full speed. On by default; it uses more battery |
| `wc14_audio_stereo` | The sound mixed in two channels from the start: less work, nearly the same sound. Off by default |
| `wc14_unlock_...` | What the game keeps locked, one switch for each kind: the match phases of Kick Off (a final), classic kits, the World Teams, balls, campaigns, goal celebrations. Off by default; nothing is written in your save |
| `input_xbox_layout` | `true`: face buttons by position, as on the Xbox 360 pad |
| `[input_p1]`, `[input_p2]` | Each player's buttons |

## Performance

At the console's stock clocks, 720p, measured on one console: 60 frames a second in play, with the match's own simulation (30
steps a second on the Xbox 360) at 29.96 docked and 29.84 in handheld. Short dips remain in crowded moments. The measurements,
run by run, are in [docs/wc14-notes.md](docs/wc14-notes.md).

## Not available

What the game took from EA's servers is gone with them: online play and *Story of Finals*, whose matches were downloaded.

## Building and documentation

| Document | What it explains |
| --- | --- |
| [docs/building.md](docs/building.md) | How to build the PC test build and the Switch NRO |
| [docs/wc14-notes.md](docs/wc14-notes.md) | This game: its files, the renderer's layout, every finding and what the console measured |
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
