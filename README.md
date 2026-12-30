# Medal of Honor: Frontline (Recompiled)

A native Windows build of **Medal of Honor: Frontline** (GameCube, USA), made from your own disc.

> **New in v0.3.8:** **Aim down the sights** (a checkbox in the settings window, off by default): nine guns come up
> to their sights when you aim, and the crosshair is hidden. **Vulkan** is the default graphics option for new
> installs; yours is kept. EXIT TO DESKTOP asks "Are you sure?". No rebuild needed.
>
> **New in v0.3.0:** **ADVANCED VIDEO** in the game's own Options screen, **EXIT TO DESKTOP** in the
> pause menu, and [cheats](#cheats) (everything unlocked, invincibility, infinite ammo) in the settings window.
> The cheats are off until you tick them there. The menus show Xbox buttons. The first start after updating
> rebuilds the game once. The two menu entries and the Xbox buttons need a game set up from a disc image; setup doesn't change an extracted disc
> folder you linked in.
>
> **New in v0.2.6:** surround sound through [OpenAL Soft](#surround-sound-openal-soft): HRTF 3D surround on
> headphones, or 5.1/7.1 on speakers (**Sound output** in the settings window). On PCs with two GPUs (most
> gaming laptops, or a desktop with two cards) the game now runs on the high-performance GPU. In Operation Rapunzel, Gerritt now
> [waits for you](#game-data-fixes) instead of walking off to the balcony alone. No rebuild needed.
>
> **What's new in v0.2.4.** Thanks to everyone who left feedback. v0.2.4 is out and runs a lot better:
>
> - Much faster in missions: the opening mission went from about 73% to 93% speed on a 15 W laptop CPU
>   (Intel i7-1355U). The audio chip was being run on its own thread on CPUs with more than 4 cores, and the
>   game spent much of its time waiting on it. That's fixed.
> - Start-up takes seconds again (v0.2.2 and v0.2.3 re-checked every game file on every launch).
> - Fullscreen is real borderless fullscreen, with no border around the picture.
> - Sound keeps its pitch when the game runs below full speed.
> - Earlier updates added keyboard and mouse with smooth mouse look, a settings window, quick save (F5) and
>   load (F9), fixed movie stripes, and all sound effects.
>
> The first start after updating rebuilds the game from your disc once (20 to 60 minutes, progress shown);
> settings and saves are kept. If it still runs poorly for you, please say what CPU and GPU you have.

The game's program is statically recompiled to C with [DolRecomp](https://github.com/ExpansionPak/DolRecomp)
and compiled on your PC into a native module. That module runs on
[ModernGekko](https://github.com/ExpansionPak/ModernGekko), a runtime built on Dolphin's hardware emulation
(graphics, sound, input, disc access). This kit ships no game code or data. Setup reads everything from
your disc.

## What you need

- Windows 10 or 11, 64-bit. Linux with Proton may work too, see [Linux and Steam Deck](#linux-and-steam-deck-experimental).
- **Medal of Honor: Frontline, USA release (GMFE69)**. Either:
  - a disc image as **.iso**, **.gcm** or **.ciso**, or
  - a disc extracted with Dolphin (right-click the game > Properties > Filesystem > Extract Entire Disc).
    Setup then asks for the `files\Moh2RelGC.elf` inside it.

  Other formats (.rvz, .gcz, .nkit) must be converted to ISO first: in Dolphin, right-click the
  game > Convert File > Format: ISO. Other regions and revisions are refused, because the recompiled
  program and its tuning are for this exact file.
- About 3 GB of free space (2 GB if you point it at an extracted disc) and an internet connection the
  first time. Setup downloads a portable clang (llvm-mingw), pinned and checksum-verified.

## Playing

Run `MOHFrontline.exe`. The first run asks where to install the game files (about 3 GB; the default is
`%LOCALAPPDATA%\MOHFrontline-Recomp`), then opens a setup window that asks for your disc and builds the
game. **This takes 20 to 60 minutes** depending on your CPU (about 20 minutes on a plugged-in laptop with an
Intel i7-1355U), and the window shows progress and time estimates. Your disc is only read once. Updates to
this kit only rebuild the game when the build itself changed.

After that, a settings window opens before each start:

- **Resolution:** the game's own 640 x 528 (fastest), or 2x / 3x / 4x for a sharp picture on a 1080p, 1440p
  or 4K screen (5x to 8x for very strong GPUs). The window itself always fills your screen; this sets how detailed the 3D picture is.
- **Graphics:** Vulkan (recommended), Direct3D 11 or OpenGL.
- **Fullscreen** (borderless, the whole screen), **Widescreen** and **Show speed in the title bar**.
- **Accurate audio:** Dolphin's DSP LLE, on by default. The faster HLE drops sound effects in this game. Untick it for a few percent more speed.
- **Sound output** (v0.2.6): **Standard** (Windows' default output, as before), or
  [OpenAL Soft](https://github.com/kcat/openal-soft) for **headphones** (HRTF 3D surround) or
  **speakers** (stereo, 5.1 or 7.1, whatever Windows reports). See [Surround sound](#surround-sound-openal-soft).
- **Aim down the sights:** aiming raises the gun to its sights and hides the crosshair, instead of only zooming in.
  Off by default. The M1 Garand, Colt .45, Silenced Pistol,
  Walther P38, MP-40, Thompson, STG-44, B.A.R. and Shotgun have it. The scoped rifles keep their scope.
- **Mouse sensitivity:** how fast the mouse turns the view (1 to 10, default 5). Every step is 1.5 times
  faster than before, after players found the default sluggish; the old default is about 3 now.
- **Cheats:** see [Cheats](#cheats).
- **Reset controls:** puts the default controls below back.
- **Change disc**, **Rebuild** and **Open folder**.

Tick "Don't show this window" to start straight into the game; hold **Shift** while starting it to get the
window back. `MOHFrontline.exe --setup` and `--rebuild` still work too.

Your settings and saves stay in the folder you chose, so updating the app keeps them. To keep everything in
the app folder instead, put an empty `portable.txt` next to `MOHFrontline.exe`.

### Linux and Steam Deck (experimental)

Since v0.3.1 setup no longer needs PowerShell, which Wine and Proton only have as a placeholder, so it can also
build the game there. Run `MOHFrontline.exe` with Proton and choose your disc as on Windows; your Linux files are
under drive `Z:`. This was tested from setup to the first mission with GE-Proton11-18 on a PC without a graphics
card, **not on a real Steam Deck**. Please report how it runs for you. The first start prepares shaders and can take
several minutes.

### Controls

An Xbox-style (XInput) controller and keyboard and mouse both work out of the box. The game is set to its
**MOH Sharpshooter** layout (choose it when a new game asks):

| Action (GameCube) | Controller | Keyboard and mouse |
|---|---|---|
| Move (stick) | Left stick | W A S D (or the arrow keys) |
| Look (C-stick) | Right stick | Mouse |
| Fire (R) / Aim (L) | Right / left trigger | Left / right mouse button |
| Action (A) | A | E (Enter in menus) |
| Melee (B) | X | F (Backspace goes back in menus) |
| Crouch (X) / Jump (Y) | B / Y | C or Left Ctrl / Space |
| Reload (Z) | Right bumper | R |
| Weapons (D-pad left/right) | D-pad | Mouse wheel, or Z / X |
| D-pad up / down | D-pad | 1 / 2 |
| Pause (Start) | Start | Esc |

While the game window is in front, the mouse pointer is hidden and kept inside it. Press **Alt** (opens the
window's menu), **Alt+Tab** or minimize the game to get the pointer back.

Mouse look turns the view smoothly while the mouse moves and stops when it stops. Change **Mouse
sensitivity** in the settings window if it is too slow or too fast. The game itself has a top turning speed,
so very fast flicks turn no faster than the right stick pushed all the way.

| Key | Does |
|---|---|
| F5 (or F1) | Quick save (a new save each time, in `user\StateSaves`) |
| F9 | Quick load: loads the newest save. **File > Load State** lists them all |
| Tab (hold) | Fast-forward |
| F11 or Alt+Enter | Fullscreen on/off |

Quick saves are emulator snapshots, separate from the game's own saves on the memory card.

If you changed the controls in v0.1.0, press **Reset controls** in the settings window to get this layout.
The mapping is Dolphin's, in `user\Config\GCPadNew.ini` in the game folder. The launcher updates only the
four mouse-look lines, and only while they still use the mouse, so your own remapping is kept.

### Advanced Video (in the game)

Choose **ADVANCED VIDEO** in the Options screen: press right past the last entry, or left from the first. Up and
down choose a setting, left and right change it, B goes back.

Resolution (1x to 8x), anti-aliasing (MSAA or SSAA, what your GPU offers), anisotropic filtering, widescreen,
fullscreen, V-Sync, per-pixel lighting, fog and the FPS counter change at once; the renderer changes at the next
start. The choices are kept, in the same files the settings window uses.

Anti-aliasing, per-pixel lighting, anisotropic filtering and a resolution above the original need their own set of
shaders: the picture can stop for a moment when you change them, and after that an effect can appear a moment late the
first time you see it.

### Exit to Desktop

The pause menu has a third entry, **EXIT TO DESKTOP**, to the right of QUIT (below it in 3 and 4
player split screen). It asks "Are you sure?" first, and closes the game without
saving the current mission.

### Cheats

All three are off by default; tick them in the settings window. They apply at the next start.

- **Unlock everything:** every mission, gold stars, and all the bonus codes in the game's own menus. Only while
  the game runs, but progress the game saves with it on is saved as it is then.
- **Invincible** and **Infinite ammo:** the game's own debug flags, for the player only.

### Widescreen

Widescreen is the game's own: the recompiled game widens its camera's horizontal view (Hor+) and Dolphin shows the
picture at 16:9. Because the game itself knows the view is wider, it also draws everything at the sides. Until
v0.2.4 the kit used Dolphin's widescreen hack instead, which widened the picture without the game knowing, so the
game kept culling objects outside its old 4:3 view and they popped in and out at the edges. The fix lives in
`kit\inject.txt`. Menus and the HUD still come out stretched sideways. Untick **Widescreen** in the settings
window for the original 4:3 picture.

### Surround sound (OpenAL Soft)

Choose **OpenAL Soft: headphones** or **OpenAL Soft: speakers** under **Sound output** in the settings
window. The game's sound then plays through [OpenAL Soft](https://github.com/kcat/openal-soft) 1.25.2
(`runtime\OpenAL32.dll`) instead of Windows' default output, and Dolphin's Dolby Pro Logic II decoder
unfolds the game's stereo mix into 5.1 (front, centre, surround channels):

- **Headphones:** OpenAL Soft places the six channels as virtual speakers around you with its HRTF, so
  surround sounds come from behind rather than from inside your head. Use this with any headphones,
  whatever Windows calls the device.
- **Speakers:** the 5.1 mix plays on a 5.1 or 7.1 system, or is folded down on stereo speakers.

The surround decoding needs **Accurate audio** (Dolphin decodes Pro Logic II only with DSP LLE); with it
unticked the sound stays stereo. The game itself only mixes stereo (its sound menu offers Mono and Stereo),
so this is surround made from that mix, not per-sound 3D positioning: true positional 3D sound, reverb and
occlusion would need the game's own sound engine rerouted to OpenAL, which this kit doesn't do yet.

The launcher keeps OpenAL Soft's settings in `user\alsoft.ini` (passed with `ALSOFT_CONF`, so your other
OpenAL programs are not affected). It only sets `channels`, `stereo-mode` and `stereo-encoding`; anything
else you add there (see OpenAL Soft's `alsoftrc.sample`, for example `hrtf-mode` or a custom `.mhr` HRTF
file) is kept.

## Performance

How fast it runs depends on your CPU's single-core speed. On a 15 W laptop CPU (Intel i7-1355U), plugged in,
menus run at full speed and the opening mission at about **70 to 85%**. On battery it is much slower. Faster
desktop CPUs do better. The kit raises the game's priority and turns off Windows power throttling
for it. Direct3D 11 at the native resolution is the fastest setting.

**The very first start pauses for a few minutes.** Before the first picture, Dolphin compiles its ubershaders
(the ones that draw while the game's own shaders are built). With Direct3D 11 this took about 4.5 minutes on
a desktop Intel i5-12600KF, with the window black, `0.0 FPS` in the title and every CPU core busy. It is not
a hang, and it happens once: the result is kept in `user\Cache\Shaders`, and later starts skip it.
With **Vulkan** the same first start reached full speed after about 15 seconds on that PC.

**Two GPUs:** on a PC with two GPUs (a laptop with integrated and discrete graphics, or a desktop with two
cards) the launcher sets the game to Windows' **high-performance GPU** the first time it starts the game
(the same as Settings > System > Display > Graphics > the game > High performance). Without this, Windows
may pick the slower GPU for an app it doesn't know. It is only set if the game has no entry there yet,
so a choice you make in that Settings page is kept. To choose a GPU yourself, add
`runtime\moderngekko-run.exe` there.

Shaders are compiled in the background (Dolphin's ubershaders draw in the meantime), so an effect that appears
for the first time doesn't freeze the game, and shaders the game has used before are built while it loads. When the game runs below full speed, the sound keeps its pitch instead of
dropping. The game's frame rate is the GameCube game's own (it can't be raised).

At some view angles the game itself drops from 60 to 30 fps: its emulated CPU can't finish a frame in one
screen refresh, as on a real GameCube (issue #12). The kit runs the emulated CPU at 2x clock and skips the
game's wait-for-frame spin, which keeps those views near 60 fps (53–59 fps measured on an i5-12600KF, against
36–45 at stock). The clock is adaptive: every launch starts at the stock clock and switches to 2x once your PC has
spare time, then switches back if the game would fall below full speed. On a fast CPU it sits at 2x; on a slower
one it stays at the stock clock instead of running in slow motion. The window title shows `CPU 2.00x` while the
clock is raised. Under `[Core]` in `user\GameSettings\GMFE69.ini`, `OverclockAdaptive = False` keeps a fixed
`Overclock`, and `Overclock = 1.0` always uses the stock clock.

The game's movies use the VP6 codec, which Dolphin draws with vertical stripes unless "Manual Texture
Sampling" is on. The kit turns it on for this game (`user\GameSettings\GMFE69.ini`). Stock Dolphin has no
anisotropic filtering in that mode; this runtime adds it for 3D scenes and leaves movies and menus exact.

Two choices trade exactness for speed:

- **Fast floating point:** float math runs as plain host math, the same trade Dolphin's JIT makes. It doesn't
  keep the GameCube's FPSCR status flags or its 25-bit multiply rounding. This made gameplay about 20% faster
  and no difference has been seen.
- **Profile-guided optimization:** the shipped profile (`kit\profile`) was recorded in the first mission. It
  makes the compiled game about 20% faster.

Other speed work, none of which changes what the game does:

- **Fewer ways into each block of code:** DolRecomp writes the game as large C functions with a `switch`
  that lets execution start at any instruction. The kit now keeps only real entry points (branch and call
  targets, return addresses, and code addresses found in the game's data), so the compiler can keep values
  in registers across instructions. Any other address still works: it runs one instruction in Dolphin's
  interpreter and carries on. About 5 points faster in the first mission (v0.2.4).
- **Audio DSP on the game's CPU thread:** Dolphin put the DSP on its own thread by itself on CPUs with more
  than 4 cores, and with Accurate audio the game then waited on and woke that thread thousands of times a
  second. Running it inline measured **93% vs 73%** in the first mission (v0.2.4). The setting is
  `[DSP] DSPThread` in `user\Config\Dolphin.ini`, which the runtime now honours.
- **No mod lookups without mods**, a leaner path for the game's graphics commands, and a runtime built with
  whole-program optimization.

## Reporting a problem

Please attach `game.log` from the data folder (the one with `game`, `module` and `user`). Since v0.3.7 it records the
version, your PC and settings, shader preparation, the speed and any sound gaps while you play, whether the picture
stopped, and how the game ended. It covers the last session only, and holds no user name or folder path.

## Known issues

- **Speed:** see above. It is the main open issue.
- **Sound:** with Dolphin's faster DSP HLE this game drops sound effects (a player report, and Dolphin's wiki).
  The kit uses DSP LLE by default (**Accurate audio** in the settings window), which costs a few percent of speed.
- Menus and the HUD are stretched in widescreen.

### Game-data fixes

Setup also applies small fixes to the extracted disc files (`kit\patch_data.py`). It changes a file only
if it matches the original disc, keeps the original in `game\data-patch-backup\`, and never touches an
extracted disc you linked in. To undo, open a
Command Prompt in the app folder (the one with `MOHFrontline.exe`) and give the full path of `game\files` in the
folder you installed to (**Open folder** in the settings window shows it), for example
`kit\python\python.exe -I kit\patch_data.py "%LOCALAPPDATA%\MOHFrontline-Recomp\game\files" --revert`.

- **Gerritt waits for you (Operation Rapunzel, issue #7).** In the original game, once freed Gerritt walks
  his whole path to the balcony without you. If you leave him to look for the painting or the clocks, he's
  gone when you come back. Now he stops when you are more than about 15 units away or out of his sight,
  and walks on once you are back within about 10 units and in view. This uses the game's own buddy
  sight check (the one the buddy in level 2_1 uses), added to his script in `DATA\2\2_3\level.viv`.
  The rest of the mission (the balcony, the objectives, the jump) is unchanged.
- **EXIT TO DESKTOP** in the pause menu (`PauseScr.scr` in every level's `level.viv`) and **ADVANCED VIDEO** in
  Options (`Options_Main.SCR` in `DATA\SHELL\shell.viv`). These are undone in place by `--revert`, without a
  backup copy.
- **Xbox button prompts** in the menus: the A, B, X and Y pictures are drawn by the script for an Xbox controller
  with the kit's layout, so "go back" (the GameCube's B) shows **X**. The control pad loses its GameCube tint, and
  the Memory Card messages say "X Button" where they said "B Button". The pictures of a whole GameCube
  controller on the Controller screens are unchanged.

## How it works

1. Setup unpacks a CISO to a temporary ISO if needed, extracts the disc, then checks the disc ID (GMFE69) and the SHA-256 of `files\Moh2RelGC.elf`, the real game program.
   The disc's `main.dol` is only a boot stub.
2. `kit\elf2dol.py` converts that ELF into the DOL the recompiler reads.
3. `runtime\dolrecomp.exe` translates the DOL into about 90 MB of C.
4. `kit\build_module.py` compiles that C with clang (ThinLTO, `-O3`, the PGO profile) into
   `module\gGMFE69_recomp.dll`.
5. `MOHFrontline.exe` starts `runtime\moderngekko-run.exe`, which loads the module and runs the game.

`runtime\msvcp140_atomic_wait.dll` is a small wrapper (source in `tzshim\`). Some newer Windows time
zones (for example Alberta's) are unknown to the system's ICU data, and Microsoft's C++ library then aborts
the runtime at start. The wrapper supplies a zone name instead.

## Source and license

GPL-3.0 (see `LICENSE`), like ModernGekko and DolRecomp. `kit\python\` is Python 3.14.6's official embeddable
package from python.org, unmodified (its licence is `kit\python\LICENSE.txt`); it runs the setup, `kit\setup.py`. The runtime binaries in `runtime\` are built from:

| Project | Commit | Local changes |
|---|---|---|
| [ExpansionPak/ModernGekko](https://github.com/ExpansionPak/ModernGekko) | `edd460a` | `patches/ModernGekko-edd460a.patch`: D3D11 backend option, speed in the title bar, PGO run fix, no mod-hook hash lookups when no mods are loaded, cached game-file hashes (start-up in seconds instead of minutes after the first run), no mod host-call hooks when no mods are loaded, a shader compilation mode set in GFX.ini is kept, the settings behind the in-game Advanced Video screen (`tools/video_menu.cpp`) |
| [ExpansionPak/RecompCore](https://github.com/ExpansionPak/RecompCore) (Dolphin fork, `vendor/dolphin`) | `10f7ac4` | `patches/RecompCore-10f7ac4.patch`: `ppc_native_region_available` stub, command FIFO fields on separate cache lines (less CPU/GPU thread contention), a leaner gather-pipe write path for the game's graphics commands, game window: mouse kept in the window (LockCursor), F5/F9 quick save/load, Tab fast-forward, Esc no longer quits, real borderless fullscreen at start without the sunken window edge, `[DSP] DSPThread` honoured instead of chosen from the core count, no crash or hang when the window closes, ubershaders are not rebuilt when they are not used, anisotropic filtering for 3D scenes while manual texture sampling is on, aiming down the sights |
| [ExpansionPak/DolRecomp](https://github.com/ExpansionPak/DolRecomp) (`vendor/dolphin/DolRecomp`) | `1bec355` | `patches/DolRecomp-1bec355.patch`: direct cross-chunk calls enabled, fast floating point, env defaults, sparse chunk entries (`DOLRECOMP_C_SPARSE_ENTRIES=1`), C injections at guest addresses (`DOLRECOMP_C_INJECT`, see `kit\inject.txt`) |

These were built with Visual Studio 2026 (MSVC 14.52; `dolrecomp.exe` and the time-zone shim with 14.51), Release with whole-program optimization
(`-DCMAKE_INTERPROCEDURAL_OPTIMIZATION=ON -DENABLE_LTO=ON`, plus `/wd5049`). The MSVC runtime DLLs are Microsoft's redistributables.

`runtime\OpenAL32.dll` is [OpenAL Soft](https://github.com/kcat/openal-soft) release `1.25.2` (tag commit
`b2c48f771`), unmodified, LGPL-2 (`runtime\OpenAL32-COPYING.txt`), SHA-256
`ce1372dabeac2083d25ee45e476665aeff7673c6e6221e9f6e05abcf9e906602`. It was built with the kit's pinned
llvm-mingw 20260616 clang and CMake 4.5 / Ninja:

```
cmake -S openal-soft-1.25.2 -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=x86_64-w64-mingw32-clang
  -DCMAKE_CXX_COMPILER=x86_64-w64-mingw32-clang++ -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres -DALSOFT_UTILS=OFF
  -DALSOFT_EXAMPLES=OFF -DALSOFT_TESTS=OFF -DALSOFT_INSTALL=OFF -DALSOFT_NO_CONFIG_UTIL=ON -DCMAKE_SHARED_LINKER_FLAGS=-static
cmake --build build
```

It embeds OpenAL Soft's built-in HRTF and needs only Windows' own DLLs. `tools\package.ps1 -OpenAL <build>`
puts it and its licence into `runtime\`.

Made with the help of an AI coding assistant. This is a fan project, not affiliated with or endorsed
by Electronic Arts or Nintendo. You need your own copy of the game.
