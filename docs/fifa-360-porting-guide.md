# Porting an Xbox 360 FIFA to the Switch: what this port learned

*[Español](fifa-360-porting-guide.es.md)*

This guide is for anyone who wants to bring another Xbox 360 FIFA to the Nintendo Switch, from zero or with a port already
started. It gathers what brazuca-nx (*2014 FIFA World Cup Brazil*) found between 2026-12-05 and 2026-12-27: 72 numbered
tests, most of them on a real console, with the figures their logs kept.

It is about what is special in a FIFA. The general steps are in other documents, linked where they are needed:

| For | Read |
| --- | --- |
| Starting any Xbox 360 port on this base | [porting-a-360-game-prompt.md](porting-a-360-game-prompt.md) |
| Moving an existing port onto this base | [rebasing-a-port-prompt.md](rebasing-a-port-prompt.md) |
| Building for PC and Switch | [building.md](building.md) |
| Every finding of this game, day by day | [wc14-notes.md](wc14-notes.md) |

**How sure each thing is.** Only one FIFA was ported here, so every piece of advice carries a label:

- **[console]** measured or seen on a real Switch;
- **[PC]** seen or tested on the PC build only;
- **[likely]** expected in other FIFA games, not checked.

Guest addresses (`sub_8236F1C0`) are those of this game with title update 1. They are here so the source can be followed.
**They are wrong in any other game**; section 11 says how to find the same functions.

## Contents

0. [Start here](#0-start-here)
1. [How a FIFA works inside](#1-how-a-fifa-works-inside)
2. [Before touching code](#2-before-touching-code)
3. [From the first boot to a match](#3-from-the-first-boot-to-a-match)
4. [Picture faults: what you see, why, and the fix](#4-picture-faults-what-you-see-why-and-the-fix)
5. [Measuring well](#5-measuring-well)
6. [Performance](#6-performance)
7. [Sound](#7-sound)
8. [GPU, docked and handheld](#8-gpu-docked-and-handheld)
9. [Hangs and crashes](#9-hangs-and-crashes)
10. [What did not work](#10-what-did-not-work)
11. [Taking it to another FIFA](#11-taking-it-to-another-fifa)
12. [Controllers, saves, languages and locked content](#12-controllers-saves-languages-and-locked-content)
13. [Releasing it](#13-releasing-it)
14. [Appendices](#14-appendices)

---

## 0. Start here

### The result, in one table

Stock clocks (CPU 1020 MHz), 720p, one console. The match runs 30 steps a second on the Xbox 360; 30 is full speed.

| | Session 57 (24 Dec) | Session 66 (26 Dec) | Session 70 (27 Dec) | Session 69 (27 Dec) |
| --- | --- | --- | --- | --- |
| Mode | handheld | handheld | handheld, fast memory | docked |
| Picture | 60.0 fps | 59.4 fps | 60.0 fps | 59.7 fps |
| **Match steps a second** | **25.25** | **29.51** | **29.84** | **29.96** |
| Steps over 33 ms | 86 % | 24 % | 11 % | 8 % |

Look at the second and the third row together: **the picture was at 60 fps from the start and the match was not at full speed.**
That is the most important thing in this guide (section 5).

### Which way to read it

**Starting from zero:** sections 1 and 2, then 3 with your build beside you. Read 4 the first time something is black. Set up
the measurements of section 5 *before* optimising anything.

**With a port already running:** go to your symptom.

| What you see | Go to |
| --- | --- |
| It dies or stays black before the menus | [3](#3-from-the-first-boot-to-a-match) |
| Black pitch, black or empty stands, black or wrong kits, missing letters | [4](#4-picture-faults-what-you-see-why-and-the-fix) |
| 60 fps, but it feels like slow motion | [5](#5-measuring-well), then [6](#6-performance) |
| Slow only in close-ups of the stands | [6.6](#66-the-stands-in-slow-motion-an-input-delay) |
| Crackles or cuts in the sound | [7](#7-sound) |
| Slower after a clean install than on your own card | [13](#13-releasing-it) |
| It freezes after minutes; the music goes on | [9](#9-hangs-and-crashes) |

### What it costs

On one desktop PC. Take them as an order of magnitude.

| Step | Time |
| --- | --- |
| Build the code generator | about 10 min |
| Generate the game's code (about 114,000 functions) | 30 to 50 s |
| Post-processing the generated code (`tools/post_codegen.py`) | 48 to 88 min |
| First full PC build | about 60 min |
| First Switch build | 32 min |
| Instrumented build for a PGO session | 37 min |
| Final PGO + LTO build | 29 to 45 min |

The finished NRO is 145 MB. The biggest generated files take 2.4 GB of memory each to compile, so build two of those at a time,
not eight. Run one heavy job at a time.

**A console test is the most expensive step**, because it needs a person to play for twenty minutes. Put several changes in one
build, give each its own switch and its own line in the log, and compare them inside one session (section 5).

---

## 1. How a FIFA works inside

### Two clocks

| What | Rate | Who does it |
| --- | --- | --- |
| The match (players, ball, rules) | **30 steps a second** | the main guest thread |
| The picture in play | 60 frames a second, drawn between two steps | another thread |
| Cutscenes, replays, wide shots | 30 frames a second, by the game's own request | the same |
| The match clock | follows the steps, not real time | |

The game's own settings say so: `AI_RUN_AT_30HZ = 1`. A thread asks for a step every 33.3 ms. If the step before is still running
when its time has passed, **the match loses time; the picture does not**. Players move at 60 fps in slow motion.

So the budget that matters is not 16.7 ms a frame. It is **33.3 ms for a step of the match**.

### The threads

From the profiler, in points of a core (100 = one whole core), docked, in play. The game may use cores 0 to 2; core 3 is shared
with the system.

| Thread | Load | Notes |
| --- | --- | --- |
| Main thread: the match | 67 | the limit; its time is spread over hundreds of functions |
| Frame thread: builds the picture | 46 | calls the frame limiter and Swap; **it is not the main thread** |
| Two workers | 36 + 36 | player movement, animation |
| The game's sound thread | 28 to 33 | mixes in blocks of 256 samples, 187.5 a second |
| Render thread (ours) | 21 | |
| Front end: score and messages | 9 | runs on its own clock |
| Command stage (ours), XMA decoder | 8 + 7 | core 3 |

The three game cores are nearly full during a match. That is why priorities matter as much as speed.

### The files

- `data0.big` to `data7.big`: EA BIG4 archives, readable as they are.
- `datax.big`: the shaders, the renderer's Lua scripts and the settings. The only encrypted archive;
  [tools/wc14_datax.py](../tools/wc14_datax.py) unpacks it from your own copy of the game, if you have its key: that
  is the game's and is not included here. You can build without it, since a run on the PC collects the shaders too.
- One archive a language for the commentary (592 MB for English).
- Movies in VP6, not WMV: fixes made for WMV games do not apply.
- Two extra code modules (`.xex.dll`), loaded while the game runs.

---

## 2. Before touching code

Write down these six things on the first day. Each one saved or cost us days.

1. **Every edition of the disc.** This game has four, with different media IDs and versions. Decrypted, their `default.xex` are
   *byte for byte the same*: one build serves them all. Compare the decrypted images, never the files. Two of the four have run on
   the console; the other two were only compared.
2. **The title update, and decide it now.** TU1 is not a small patch: it is a relink. **99 % of the words of code changed place.**
   Every address, hook and profile has to be made again. Moving later cost us new tools, about a day and a new training session.
   Start from the updated executable.
3. **Each disc needs its own `default.xexp`.** The four give the same final image, but the patch is signed for one disc. With the
   wrong one the loader says "XEX patch signature hash doesn't match base".
4. **The XDK version** (here 2.0.21250). It decides the layout of the Direct3D device, which the renderer reads by hand.
   [xdk-versions.md](xdk-versions.md) and [xdk-notes.md](xdk-notes.md) list the known ones.
5. **Extra modules.** The Switch cannot load a DLL at run time. Each one needs its own code generation and is linked into the NRO.
6. **Where the shaders are.** In this game there are none in the executable: `tools/renut_shader_dump.py` finds 0. All 455 (154
   vertex, 301 pixel) are inside `datax.big`, and the 455 that play sessions captured were the same. Reading them from the archive
   saves the capture runs, but needs its key; the runs do not.

Two more things to know before planning space: the game makes a **1 GB** replay file on its cache drive at the first start, and it
is a real gigabyte on the SD card. The disc's files are 5.6 GB.

---

## 3. From the first boot to a match

The obstacles, in the order they came. The dates show how fast this part can go: the first PC boot was on 6 December and the first
match on the Switch on the 7th. The slow part came later.

| # | Symptom | Cause | Fix |
| --- | --- | --- | --- |
| 1 | It dies about 15 s after starting, calling an address outside the program | A module with no recompiled code | Generate each `.xex.dll` as a module of its own **[PC]** |
| 2 | The same call fails later, at another address | Functions that only a table of pointers in the module names | `tools/dll_pointer_scan.py` found 17 **[PC]** |
| 3 | A virtual call through an object with no table | The `cache:` drive did not exist | Mount a folder as `cache:` before the game starts ([wc14_cache_drive.cpp](../app/src/wc14_cache_drive.cpp)) **[PC]** |
| 4 | Crash in the first texture lock | At this XDK the lock functions take one more, unused, argument | Bind the hook forms with the extra argument **[console]** |
| 5 | Everything black, no crash | The shader table in the Switch build was empty | Make it again from the dump and stop the build unless it has every shader (455) **[console]** |
| 6 | No players in the menus, crash loading a drill | The post-processing had been run twice over the same code and removed a live value | Always start from fresh generated code, or restore first **[console]** |
| 7 | Frozen after a skill game | The game waits for a batch of occlusion queries that nobody answers | Answer every block of the batch, with its stride **[console]** |
| 8 | Kits, stands or pitch black | The CPU reads a picture the GPU made | Section 4 |

**Advice that would have saved time:**

- Prove the whole build chain with an NRO that cannot draw yet. Ours was built on the second day.
- Use the emulated GPU on the PC to reach the menus before your own renderer works. It shows which faults are the CPU's and which
  the renderer's.
- Write a script that presses the buttons up to a match. **Check that it got there**: one of ours spent 15 minutes in a training
  drill while we believed it was comparing a match. The clock of the half going up is the proof.
- After any change in the lists of functions, make sure the calls really reach the new code. A function that is called directly
  does not go through its hook until its callers are generated again: `tools/hooks_bypassed.py` lists those calls.

---

## 4. Picture faults: what you see, why, and the fix

**The rule first: when something is black, check whether the CPU is reading a picture the GPU made.** This engine does it with the
kits, the crowd and the stadium's light. The Xbox 360 shares its memory between both, so it costs nothing there. A renderer that
keeps those pictures on the GPU leaves zeros for the CPU, and the game builds a black texture from them.

"Resolve" below is the Xbox 360's step that copies a picture from the GPU's own memory to the main memory.

### On the Switch, with this renderer

| What you see | Why | Fix |
| --- | --- | --- |
| **Black pitch and dark stadium**, players well lit | The game draws light samples while the match loads and the CPU makes the stadium's light map from them. It read zeros | Write the resolved picture to the game's memory when the CPU locks that texture: `wc14_resolve_writeback` **[console]** |
| **Black kits** | Each kit is put together in a 1024x1024 target, resolved, and compressed by the CPU | Read that size back: `wc14_resolve_readback_sizes` (`1024x1024,256x256`) **[console]** |
| **Black stands** where the crowd should be | The same with the crowd's 256x256 picture | The second size of the same setting **[console]** |
| **Purple kits** | Red and blue exchanged in that copy | Exchange them again when the target was made with a swapped view **[console]** |
| **The wrong team's kit** | The copy of a kit looked at earlier was used again | Never hand over a target of that size, and read it again when it was skipped **[console]** |
| **A half-size copy of the name on the shirt, broken collar** | The small versions of the texture (its mip levels) were not copied to their own place | Copy each level to its place, with its own layout **[console]** |
| **Seats and a few fans, but no crowd** | A fix made for another game cut every triangle past the first card. 6 indices were left of 1,254 | `ssasr_oob_triangles = false` **[console]** |

The write-back at the texture lock came from Street12-NX, a port of *FIFA Street*, whose engine is the same family. It worked here
unchanged. It is the best evidence we have that these faults, and their fixes, are shared by other FIFA games.

### On the PC, with the emulated GPU

| What you see | Why | Fix |
| --- | --- | --- |
| **Black kits or stands** | The same readback | `readback_resolve = "full"` with `readback_resolve_filter = "k_8_8_8_8:0x400000,k_8_8_8_8:0x40000"` **[PC]** |
| **The rival in your kit** | The "fast" readback gives the frame before | Use "full" with the filter **[PC]** |
| **Beige veil** when everything is read back | Some other picture gives the game a wrong exposure | Read back only what the filter names **[PC]** |
| **Beige veil** over every 3D scene | Two variables mixed in the shader translator | Fixed in the SDK here **[PC]** |
| **Black background** when choosing the kit | Lost between the layouts of the GPU's memory | `render_target_path_vulkan = "fsi"` **[PC]** |
| **Letters missing**, different ones each time | The font texture was uploaded while the CPU was still writing it | A texture written during its own load stays out of date and is loaded again. Fixed in the SDK here **[PC]** |

### How to find yours

The size and format of these pictures may change in another FIFA. The method does not:

1. **Read everything back once.** If the black part appears, it is this family of fault. Do not leave it so: it is slow, and it
   may break the exposure.
2. **List what is resolved.** `readback_resolve_log` (PC) and the "[wc14] resolve destination kind" lines (Switch) name each size
   and format once.
3. **Halve the list** until one entry is left. That one goes in the filter.
4. **Count what is drawn at both ends.** For the empty stands, `wc14_crowd_diag` counted 1,254 indices where the game asked for
   them and 6 where they were drawn. A frame capture had shown nothing strange.
5. **Suspect inherited fixes.** A base that serves many games carries fixes that break others. [off-by-default.md](off-by-default.md)
   sorts them.

---

## 5. Measuring well

### Frames a second are not enough

In session 56 the log said 59.9 fps and the player said "slow motion". Both were right. The match was making about **22 of its 30
steps a second** (worked out later, from an indirect count; that build had no meter).

So the first tool to write is a **counter of match steps**: a hook on the function that makes one, which only counts.
[wc14_match_speed.cpp](../app/src/wc14_match_speed.cpp) writes this every 10 s of play:

```text
[wc14] match speed: 28.5 steps a second of 30 (95 %) in 10.0 s of play, slowest second 21.3; a step 32.2 ms, 26.7 of them on
a core, longest 56, 34 % over 33 ms; the half's clock 44:08
```

How to read it:

| Figure | What it tells |
| --- | --- |
| Steps a second | the match's real speed |
| Slowest second | what the player notices |
| A step's length | the budget is 33.3 ms |
| ... of them on a core | the work; the rest is waiting for a free core |
| The half's clock | lets you find the moment the player tells you about |

The match clock is the best meeting point with whoever plays: "minute 89, a low pass across the goal" was found at once in the log
above, although their watch and the console's clock were six minutes apart.

### Comparing two builds

- **Same filter for both.** Ours: lines of 10 s in which the half's clock moved at least 60 s and the picture was over 50 fps. It
  leaves out cutscenes, corners being prepared and menus.
- **Same mode and same settings.** Docked and handheld are two different machines (section 8).
- **Look at the draws a frame.** It says how heavy the match was. Two matches of the same build can differ in more than your change
  gives.
- **Know your noise.** With 60 to 70 lines the mean is good to about ±0.07 steps a second. With 11 lines, ±0.5: that says nothing.
- **Turns inside one session are better than two sessions.** Switch the change on and off every 10 to 60 seconds and add up each half
  apart. It is how the two clearest results of section 6 were found.
- **Say it when it is not shown.** Several of our changes gave nothing that could be measured. They are in section 10.

### Every session, with one filter

Worked out again from the saved logs for this guide, except the two marked *, which are from the notes made at the time.

| Session | Mode | Lines | Steps a second | Step (ms) | On a core | Waiting | Steps over 33 ms | Draws a frame |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 57 | handheld | 22 | 25.25 ± 0.28 | 38.8 | 27.6 | 11.3 | 86 % | 438 |
| 58 | handheld | 11 | 25.55 ± 0.50 | 38.3 | 28.6 | 9.7 | 81 % | 528 |
| 59 | handheld | 73 | 25.63 ± 0.14 | 38.4 | 29.1 | 9.3 | 83 % | 657 |
| 60 | handheld | 66 | 27.39 ± 0.17 | 35.3 | 27.5 | 7.8 | 61 % | 436 |
| 62 | handheld | 69 | 28.13 ± 0.12 | 33.9 | 26.9 | 7.0 | 52 % | 446 |
| 63 * | handheld | | 27.20 | 35.7 | 28.1 | 7.7 | | 512 |
| 64 * | handheld | | 29.17 | | 26.3 | | | 454 |
| 66 | handheld | 60 | 29.51 ± 0.07 | 30.0 | 25.6 | 4.4 | 24 % | 452 |
| 67 | handheld | 66 | 29.31 ± 0.08 | 30.9 | 25.6 | 5.3 | 30 % | 531 |
| 68 | handheld | 64 | 29.54 ± 0.07 | 29.6 | 25.1 | 4.5 | 22 % | 444 |
| 69 | docked | 65 | **29.96 ± 0.03** | 26.7 | 23.3 | 3.3 | 8 % | 444 |
| 70 | handheld | 17 | 28.91 ± 0.18 | 32.5 | 27.1 | 5.4 | 41 % | 627 |
| 70, fast memory | handheld | 25 | **29.84 ± 0.09** | 27.5 | 23.9 | 3.6 | 11 % | 632 |
| 72, clean install | docked | 58 | 29.74 ± 0.06 | 28.5 | 24.4 | 4.1 | 16 % | 448 |

---

## 6. Performance

### 6.1 What moves the match

In 214 stretches of ten seconds of three sessions, the match's speed went with **the main thread's own work** (correlation -0.84,
about -0.66 steps a second for each millisecond more). It hardly went with the GPU, the frame rate or the number of draws.

So there are three ways to gain, in this order:

1. let the main thread run when it is ready (priorities);
2. take other work off the three game cores;
3. make the main thread's own work shorter.

### 6.2 What each change gave

"Turns" means switched on and off within one session: the most reliable. "Two sessions" means two different matches.

| Change | Before | After | How it was compared |
| --- | --- | --- | --- |
| Handheld memory at 1600 MHz instead of 1331 (`wc14_handheld_ram_1600`) | 28.91 steps/s | **29.84** | same build, same evening |
| Match thread at the frame thread's priority (`wc14_match_priority = 58`) | 23.7 steps/s | **25.5** | turns, 17 against 19 |
| Part of the sound on core 3 (`wc14_core_balance`) | 28.80 steps/s | **29.52** | turns, 30 against 26 lines |
| Input delay off (`banjo_late_input = false`) | 25.0 steps/s in the stands' shots | **28.7** | two sessions |
| Front end on core 3, matrices by hand, panels closed | 25.63 steps/s | 27.39 | two sessions |
| Frame thread above the workers (`wc14_frame_priority = 58`) | 71 of 2,992 frames over 33 ms | **3 of 3,001** | turns |
| The limiter's thread raised only while it waits (`wc14_wake_priority`) | late in 40 % of the slowest frames | 10 % | two sessions |
| XMA decoder: repeated frames kept, direct decoding | 16.3 points of core 3 | **6.5** | two sessions |
| The sound thread's hot loops by hand | 47.4 points of a core | 32.6 | sessions 53 to 59 |
| Player movement plans by hand | 82.2 points (both workers) | 72.5 | two sessions |
| Skeleton poses by hand | 8.2 points | 4.4 | two sessions |
| CPU copies of texture levels kept in cached memory | 14.4 ms a frame on the render thread, wide shots | 8.7 | two sessions |

### 6.3 Priorities

On Horizon a lower number goes first, and a thread that is not first can wait for the 10 ms turn of another. With three full cores,
that is a third of a step. The order that worked, all of it in `app/wc14_switch_defaults.toml`:

| Priority | Who |
| --- | --- |
| 0x2A | the sound's output and XAudio's two mixer threads (core 3) |
| 0x2B, 0x2C | our command stage (core 3) and render thread (core 1) |
| 0x2E | the XMA decoder (core 3) |
| 0x38 | the limiter's thread, only while it waits |
| 0x39 | the game's sound thread |
| **0x3A** | **the frame thread and the match thread** |
| 0x3B | the workers and everything else |

**The order of the work matters.** Raising the main thread was tried early, in session 32, and was worse: 53 fps and 403 late
blocks of sound. The same idea gave +1.8 steps a second in session 57, after the sound had been fixed. An idea that fails once is
not always a bad idea.

### 6.4 Core 3, with care

Core 3 is the system's. With the game running, 50 to 55 points of it were not ours. What is safe **[console]**:

- Move there only what can wait and is small: XAudio's mixers, the decoder, the front end.
- For anything bigger, **decide while playing, not in advance**. The sound's share grows while the core has more than 6 % idle and
  goes back at once when it does not. Other people's consoles run other system modules; a fixed split made for yours may be wrong
  on theirs.
- Read back what really happened. The first time, the front end was only *preferred* on core 3 and mostly stayed on the others.

### 6.5 Natives: hand-written versions of hot functions

- Choose with the profile *of a match on the console*. Loads differ on the PC.
- **They must give the same bits.** Each native here is compared with the generated function, with real calls recorded from a match
  and with invented ones. Anything unusual is left to the original before a single write.
- Make each one count its calls and how many it left to the original. Our compressor's native was right and **never ran**: we had
  read one argument the other way round. The test made its own calls, so it could not see it. The log's count did.
- Look inside inlined copies too. 106 copies of other functions still carried the slow version of one that already had a native.
- The game's code computes 1/x with two rounds of Newton's method. On the Switch the second changes none of the 2^32 values, so it
  can go (`tools/newton_once.py`, 1,740 places). It cannot for square roots.

Expect less than you hope. A match is flat: the first 10 functions are 16 % of a long step, and it takes 200 to
reach 61 % **[PC]**.

### 6.6 The stands in slow motion: an input delay

Close-ups of the stands ran at 8 to 12 steps a second, with the match thread almost idle. The cause was ours: a feature that reads
the controller as late as possible to cut latency. In this game **the thread that reads the controller is the one that asks for the
match's steps**, so delaying it delays the match. **[console]** **[likely]** for any FIFA whose input thread keeps the match's clock.

### 6.7 PGO

- Train with a whole match, both halves, menus and minigames, on the console.
- Train last. Any new call in a function drops its profile.
- After changing a profile, clean the build folder: Ninja does not follow those files.
- A **new** profile over an older good one gave nothing by itself here (-0.15 steps a second, within the noise). Having one at all is
  what counts.

### 6.8 What is left

Crowded moments near a goal still go over the budget: the worst second of our two docked matches had 25 steps (69)
and 21 (72). Long steps are long everywhere at once; 40 % of what they add is the players' decisions **[PC]**. No single function is to blame.

---

## 7. Sound

### The pieces

The game mixes its sound with EA's own engine (EAAudioCore), in blocks of 256 samples, and gives it to XAudio, which has **two**
mixer threads: one leads, the other helps.

| Sounds | Format | Decoded by |
| --- | --- | --- |
| Crowd, chants, anthems, music, menus | EA-XMA | the emulated XMA decoder |
| Commentators, announcer, players' shouts | EASpeex, 32 kHz mono | the game's own code |

### Cuts all the time during a match

Session 51 had about 120 late blocks every 10 seconds of play. The leading mixer had a high priority; its helper had been left with the
lowest, although it needs only half a point of a core. The leader waited for a helper that never got its turn.

Giving the helper the leader's priority and core took them to **0**, with no new build **[console]**. If your sound cuts only when
the match is busy, look at the second thread first.

### Six channels or two

The game always mixes six channels. The Switch plays two, so they are folded at the end. Mixing in two from the start
(`wc14_audio_stereo`) costs less, and the player was happy with the sound in the sessions played with it (61 to 71):

| Docked | Two channels (69) | Six channels (72) |
| --- | --- | --- |
| A block's work | 1.20 ms | 1.42 ms |
| Sound's load on the match's cores | 12.7 points | 17.1, up to 21.3 late in the match |
| Match | 29.96 steps/s | 29.74 |

They were different matches, so not all of that difference is the sound's. It is not bit for bit the same mix: compressors and
reverbs hear two channels.

### Repeated frames

The crowd's loops come round again and again. Keeping the decoded frames answered 77 % of them in a match, with 0 different in
568,320 compared **[PC]**, and the decoder went from 16.3 to 6.5 points **[console]**. It uses up to 256 MB; with half of that it
still answered 75 % on the PC.

### Not solved

Very short silences remain in some sessions: 37 in session 67, 27 in 68, 7 in 72, but 4 in 66 and 1 in 69. We blamed our own thread
priorities and were wrong: fixing them stopped the lost rounds of the mixer and not the silences. The player heard
them in session 67 and not in others that had nearly as many.

---

## 8. GPU, docked and handheld

| | Docked | Handheld | Handheld, fast memory |
| --- | --- | --- | --- |
| CPU | 1020 MHz | 1020 MHz | 1020 MHz |
| GPU | 768 MHz | 460.8 MHz | 460.8 MHz |
| Memory | 1600 MHz | 1331 MHz | 1600 MHz |
| GPU time a frame, in play | 9.6 ms | 11.8 to 14.3 ms | 13.1 ms (14.3 without it, the same evening) |

- **The GPU is not the limit during play**: there are 16.7 ms. Lowering the resolution would not speed the match up.
- **Memory is what changes the CPU's speed.** With the same CPU clock, the main thread's work a step went from 27.1 to 23.9 ms with
  the faster memory. It is one of the console's own modes, not an overclock. It uses more battery; we did not measure how much.
- **Where the GPU is the limit:** close-ups of the stands and the walk-out, 33 to 47 ms a frame in handheld. Sixteen of the
  texture reads of those shaders were the soft shadow, one by one. Reading them in four groups gives the same texels, and the scenes
  before the match went from 38.4 to 33.0 ms a frame (two sessions, together with other changes).
- **60 and 30.** The game asks for 30 in its cutscenes and wide shots. Follow *its* request, not your own load: a cap that dropped to
  30 by itself stayed there after the camera came back. `frame_cap = "Auto"` does it.
- **Changing between docked and handheld during a match** works, with a pause of up to half a second in the one
  session that tried it.
- **Ready-made shaders.** Send them with the port: without them, the first match stops to compile. A session on a clean install
  still found 9 new ones among 1,234, and a later match 3 more. Take the console's own files back before a release.

---

## 9. Hangs and crashes

| What happened | How it looks | Cause | Fix |
| --- | --- | --- | --- |
| Hung in a minigame | The music goes on, no picture, nobody computes | The pool's only worker takes a job that waits for another job only it can run (the replay's compression). The game has that hole; the Xbox 360 is presumably always in time | Whoever waits there runs that job itself: `wc14_replay_wait_help`. It acted twice in the next session **[console]** |
| Crash after 26 minutes | A free list with a strange pointer | The Xbox 360 refuses a store after *any* write to that word; an ordinary compare-and-swap only looks at the value (the ABA problem) | Read the next element again inside the exclusive pair: `tools/list_pop.py` **[console]** |
| Jobs that could be lost | Would look like the first one | The job library counts on the order of writes of the Xbox 360's cores. ARM does not keep it; a PC does, so a PC never shows it | Order added to that library: `tools/guest_order.py`. A real hole, but we have no proof that it ever struck |
| Crash at the start, on a loaded PC | A call to address 0 after about 8 s | The game gives up waiting for a job after 8 seconds and goes on without it | Wait until it is done **[PC]** |
| Closes at the side selection, docked only | `Function not implemented` | `std::thread::detach()` throws on the Switch | No detached threads **[console]** |

**Before the first long session, turn a watchdog on.** `banjo_stall_watch_seconds = 8` writes where every thread is when no frame
comes. Our first hang happened with it off, and we explained it wrongly for a day. The second one was solved in an evening.

### The match that freezes for the SD card

A player's match froze for 2 to 8 seconds about once a half; ours never did, because our card is faster and has room. Players have every
kind of card, so expect this one from a report and not from your own tests.

**Why.** The game records every frame of a match for its replays in `cache:\replay0.bin`. It does not wait for each write, but it keeps
only **8** in flight (`sub_82F9FC30`): on the Xbox 360's hard disk that was plenty. The SDK completes a write on the thread that asks for
it, so a card that stops answering for about 0.3 s fills those 8, and the match waits for the card **[console]**.

**How to recognise it.** In the watchdog's stacks, the game's file thread is inside `NtWriteFile` and the main thread waits for a job that
waits for it. With `wc14_cache_drive = false` the freezes go: the game has its own way for a console without a hard disk. We have not
compared its replays, so we use it to diagnose and not as the fix. Log slow *writes* too: we only logged slow reads, so nothing showed.

**The fix.** The files of `cache:` are written in memory, and a thread takes them to the card in blocks of 256 KB
([write_behind.cpp](../sdk/src/filesystem/write_behind.cpp), `cache_write_behind_mb`):

- Memory for 32 MB is enough: about 70 seconds of a stopped card. A whole match is 394 MB, too much to keep in memory.
- A read must see what is not on the card yet, in the order it was written.
- If the card refuses a block (it is full), go back to direct writes, so the game sees the error itself.
- Only for data that may be lost at power off. **Never for saves.**

**Test it without a bad card.** `cache_write_test_stall_ms = 3000` makes any card stop for 3 seconds every 20. With our own card, over a whole
match: 45 stops, the game waited 0 times, 29.95 steps/s **[console]**. A card that stops while the game *reads* its own files can still
cause a hitch.

---

## 10. What did not work

So that nobody has to try them again without a new reason.

| Idea | Result |
| --- | --- |
| Overclocking the CPU to 1785 MHz | About 100 late blocks of sound every 10 s remained: it was not a lack of speed but the order of the threads |
| Capping the match at 30 fps | The sound got better (190 to 290 late blocks down to 3 to 21), but the game is a 60 fps one and the player did not want it |
| A new PGO profile alone | -0.15 steps/s, within the noise |
| Predicting memory reads | -1.9 % of the time *in a model*; not measured on the console. This game's waits are spread too thin |
| Remembering a late step to make it up | Fewer than 128 late ticks in a whole match: almost nothing to recover |
| Waking a waiting thread as soon as its job ends | +0.06 to +0.13 steps/s by the model |
| Copying hot functions together | 0 to 6 % of each function's cycles |
| Letting our command stage rest | Saved 1.9 points on core 3 and made the render thread go from 3.69 to 4.61 ms a frame |
| Tying the match thread to a core | No better than raising its priority, by the model; much worse if others may use that core |
| Opus instead of XMA | Saves space, not CPU |
| A variable time step | 110 functions use the constant 1/60 and 314 use 60: there is no single place to change |

**Models were useful and always kind.** Ours, of the cores and their queues, chose well *between* ideas, but promised about a step a
second more than the console gave.

---

## 11. Taking it to another FIFA

### What can be reused

| Piece | Serves as it is | What to do |
| --- | --- | --- |
| The base, the renderer, the build | yes | follow its guide |
| The order of thread priorities (6.3) | **[likely]** | find your threads; the names are addresses |
| The CPU readback of kits, crowd and light (4) | **[likely]** | check sizes and formats |
| The step counter, the limiter, the replay's wait | the idea | find the functions |
| Audio and match natives | only if the function is the same | compare the code; run their tests again on your game |
| Direct3D offsets | only with the same XDK | check them all |
| PGO profile, ready-made shaders | no | make your own |
| Hook addresses | **no** | see below |

FIFA games of nearby years share the engine and change it every year. The closer the year (*FIFA 14* came out for this console a few
months before this game), the more should match **[likely]**. Older ones may have other libraries, another XDK and other job code.

### Finding the same functions

1. **Direct3D and the system libraries:** by signature, with `tools/xdk_sigmatch.py`. With the same XDK they are usually the same
   code at another place.
2. **Between two versions of one game:** `tools/remap_by_image.py` (compares the code) and `tools/remap_by_refs.py` (compares who points
   to it). Use both and keep what they agree on: they did on over 1,100 addresses here. For twin functions, one alone can be wrong.
3. **Between two different FIFA games** (not tried by us), by what each function *does*:

| Function | How to recognise it |
| --- | --- |
| One step of the match (`sub_8236F1C0`) | Runs 30 times a second in play and never in the menus. The step is asked for under the name `Gameplay::Update` |
| The frame limiter (`sub_82359A38`) | A loop that reads the time base with nothing else in it |
| The frame thread | The one that calls Swap; do not trust its name |
| XAudio's two mixers (`sub_8396BE50`, `sub_8396BEB0`) | Two threads made one after the other; one wakes the other and waits for it |
| A block of the game's sound (`sub_83930700`) | Called 187.5 times a second on its own thread |
| The job library's wait (`sub_823FE2A0`) | Where the workers and the main thread meet in the profiler's stacks |
| The replay's wait (`sub_825A0210`) | Waits for a job called `ReplayDeltaCompress` |
| The replay's writes (`sub_82F9FC30`) | A ring of 8 overlapped writes to the file in `cache:` |

### The first day with a new FIFA

- [ ] Title ID, media ID and version of every edition you can check.
- [ ] Is there a title update? Start with it.
- [ ] XDK version, and whether its device layout is known.
- [ ] Extra modules (`.xex.dll`).
- [ ] Where the shaders are, and how many.
- [ ] Does it use `cache:`? How big a file does it make, and does it write there during a match (section 9)?
- [ ] Its settings files: `AI_RUN_AT_30HZ`, its MSAA, its presentation interval.
- [ ] Movie and sound formats.
- [ ] Is there another port on the same engine to read first?

If the XDK is known and the engine is close, the road to a first match should be short. If not, plan for the Direct3D layout first.

---

## 12. Controllers, saves, languages and locked content

**Controllers [console]**

- Four controllers at once were recognised, two players a side: single Joy-Con held sideways and Pro Controllers. A whole match
  with four people was not played.
- Starting with a controller other than the first asked for a "gamer profile". `xam_all_users_signed_in = true` makes every
  controller part of the same profile.
- Decide early whether buttons go **by letter or by position**, and make the on-screen buttons say the same. Here they go by letter
  and the game's button pictures are replaced while it runs (`wc14_switch_buttons`), from the player's own copy of the game.
  Reading by letter suits the menus but not the match: players expect the pass below and the shot on the right, so only the Classic
  layout is swapped (`wc14_classic_switch`), and the prompts follow because the game asks for them by action.
- Skipping the walk-in only works once its scene is ready: a press too early is lost. It is the game's own behaviour.

**Saves and downloads**

- An Xbox 360 package has a type. **Type 1 is saved data and type 2 is a real add-on.** This game's last squads are type 1: they go
  with the saves, unpacked, and the game opens them by itself. In the folder for add-ons nothing happens **[console]**.
- A tournament already begun may keep its old squads. Check new ones in a quick match.

**Languages**

- Each disc has its own. The European French/Spanish/Dutch one does not carry the English commentary's archive.
- The commentary's language is kept in the save. Changing discs can leave Spanish texts with English commentary; it is changed in
  the game's sound settings.

**Locked content**

- Parts of the game depended on a server or a date: match phases, classic kits, balls, campaigns. Look for the few functions that
  *answer whether something is open*, instead of changing the save.
- Give one switch to each kind, off by default. Players do not all want the same things open.
- What was downloaded every day is not on the disc and cannot come back.

---

## 13. Releasing it

**A clean install is a different test.** Our own card had weeks of settings that nobody else would have:

- 35 settings decided during the tests were only in our own file. A new player would have had no hand-written functions and the wrong
  thread priorities. They are built into the NRO now.
- One more got through. The first clean install had the stereo mix off, while every session from 61 to 71 had it on. It showed as
  29.74 steps a second where 69 had given 29.96.

So: delete everything, install as a player would, play a whole match, and **compare the settings file** as well as the speed.

| Item | What we did |
| --- | --- |
| Game files | None in the repository or in the release. An installer page builds the folder in the browser from the player's own disc image and update |
| Several discs | One NRO; the page checks which disc it is and asks for *its* update |
| Launching | From the HOME menu, through a forwarder, for the memory and the four cores |
| Log | `warn` by default: 98 KB in 29 minutes, against 3.7 MB in 22 with `info`. A menu row turns the full one on for a report |
| Menu defaults | A menu row must have the same default as the built-in settings; if not, turning it off is not saved |
| Shaders | Ready made, taken back from a console after its last test |

**Legal.** Share your code, never the game's: no executable, archive, key, decompiled source or picture of it. Ask for a copy the player
owns.

---

## 14. Appendices

### A. The settings named here

| Setting | Value here | Section |
| --- | --- | --- |
| `wc14_match_priority`, `wc14_frame_priority` | 58 | 6.3 |
| `wc14_wake_priority` | 56 | 6.3 |
| `wc14_core_balance`, `wc14_front_end_core3` | true | 6.4 |
| `banjo_late_input` | false | 6.6 |
| `wc14_audio_stereo` | true | 7 |
| `banjo_xma_frame_cache`, `audio_xma_direct_decode` | true | 7 |
| `wc14_handheld_ram_1600` | true | 8 |
| `frame_cap` | "Auto" | 8 |
| `ssasr_oob_triangles` | false | 4 |
| `wc14_resolve_writeback`, `wc14_resolve_readback_sizes` | on, `1024x1024,256x256` | 4 |
| `banjo_stall_watch_seconds` | 8 | 9 |
| `wc14_cache_drive`, `cache_write_behind_mb` | true, 32 | 9 |
| `cache_write_test_stall_ms` | 0 (only for tests) | 9 |
| `xam_all_users_signed_in` | true | 12 |

### B. Tools worth knowing

| Tool | For |
| --- | --- |
| `tools/post_codegen.py` | every step after generating the code |
| `tools/dll_pointer_scan.py`, `tools/pointer_fixpoint.py`, `tools/gap_sweep.py` | functions the generator did not see |
| `tools/switch_check.py`, `tools/override_labels_check.py` | checking jump tables and declared functions |
| `tools/xdk_sigmatch.py`, `tools/remap_by_image.py`, `tools/remap_by_refs.py` | finding functions again |
| `tools/renut_shader_dump.py`, `tools/switch_shaders.ps1` | shaders |
| `tools/wc14_datax.py` | reading `datax.big` |
| `tools/hooks_bypassed.py`, `tools/direct_calls_late.py` | calls that miss a hook or a copy |
| `tools/match_natives.py`, `tools/audio_natives.py` | putting natives in place |
| `tools/pgo_profile_check.py`, `tools/pgo_port.py` | keeping a profile |
| `tools/write_behind_test.sh` | testing the writes to `cache:` against a card that stops |

### C. Words

| Word | Meaning |
| --- | --- |
| Step | one calculation of the match, 30 a second |
| Point | 1 % of one core |
| Native | a function of the game written again by hand, with the same result |
| Resolve | copying a picture from the GPU's own memory to the main one |
| Readback | giving the CPU a picture the GPU made |
| Relink | the same program with its functions at other addresses |
| PGO | compiling with the counts of a real session |
| NRO | a homebrew program of the Switch |
| Late block | a piece of sound that was not ready in time |

### D. Credits

This port stands on the work of others: ChanseyIsTheBest's `renut_nx_ultimate_base`, the ReXGlue SDK and the Xenia team, reNut's
renderer, and the ports it learned from. For football games in particular,
[Street12-NX](https://github.com/JohnJames29/Street12-NX) (the write-back that brought the pitch's light back) and
[PES18-NX](https://github.com/JohnJames29/PES18-NX) (the handheld memory mode). The full list is in the [README](../README.md#credits)
and in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

If you port another FIFA with this guide, please write down what was the same and what was not. That is the part we could not measure.
