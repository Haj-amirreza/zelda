# Native N64 emulator validation

The user-provided original USA NTSC 1.0 ROM was booted using Mupen64Plus 2.6.0,
the Rice graphics plugin, HLE RSP, Xvfb and Mesa llvmpipe software rendering.
This does not require root, a GPU, a physical display, a downloaded ROM or
disabling package/TLS verification. Dummy audio/input are intentional for the
initial boot test; sound and interactive gameplay are not verified by that test.

All emulator binaries, original ROMs, extracted game data, screenshots and logs
remain in ignored `private/`. Do not distribute or commit them. A screenshot
proves the observed screen only, not a full playable Persian translation.

## Installed packages

The emulator is unpacked under `private/emulator/root` from Debian trixie amd64
packages. `private/toolchain/apt/config` selects a local APT state populated
from signed Debian InRelease metadata using the system Debian archive keyring.
APT downloads check package hashes against those authenticated indexes.
No system packages were installed or package-verification checks disabled.
The chain was also checked explicitly with the system `sqv` verifier:
Debian keyring → signed InRelease → SHA256 of the uncompressed Packages index
→ SHA256 of each of the 12 downloaded `.deb` files. Package versions and hashes
are recorded in ignored `private/emulator/packages.json`.

From the checkout root, after the local toolchain APT indexes are prepared:

```sh
mkdir -p private/emulator/debs private/emulator/root
cd private/emulator/debs
APT_CONFIG=/workspace/zelda/private/toolchain/apt/config apt-get download \
  mupen64plus-ui-console libmupen64plus2 mupen64plus-data \
  mupen64plus-video-rice mupen64plus-video-glide64mk2 mupen64plus-rsp-hle \
  mupen64plus-input-sdl mupen64plus-audio-sdl libsdl2-net-2.0-0 libspeexdsp1 \
  xvfb xserver-common
for package in ./*.deb; do dpkg-deb -x "$package" ../root; done
cd ../../..
```

The current emulator/RSP/input/graphics package versions are `2.6.0-2`;
Xvfb is `2:21.1.16-1.3+deb13u3`. Dependencies already present in the machine
include SDL2, GL/EGL, Mesa software drivers and X11 libraries. Future systems
must check `ldd` on the unpacked core/plugins/Xvfb for missing dependencies.
Library packages are also unpacked locally, never placed in system directories.

## Capture the original or a derived test ROM

Use a new output directory for each run:

```sh
.venv/bin/python private/emulator/run.py private/base-us-10.z64 \
  private/emulator/runs/baseline --frames 60,300,600
```

The harness creates its own temporary X display, sets local XDG cache/config/save
directories, requires a successful emulator exit and the requested screenshot
count, and rejects uniform images. It records the exact command, ROM/screenshot
SHA256 hashes and image statistics in `evidence.json`. It terminates only the
Xvfb process it starts. Default screenshots are at 640×480. The output PNGs still
need visual inspection to establish the expected game screen.

Screenshots at frame 300 showed the rendered night sky and moon over Hyrule;
frame 600 showed the Ocarina of Time title logo and Link riding Epona. The
core identified the original ROM MD5 as `5bd1fe107bf8106b2ab6650abecd54d6`,
selected CIC-X105 and ran its dynamic recompiler. This verifies baseline boot
and rendered title animation on **one** N64 emulator/plugin combination.

The harness can use `--gfx glide64mk2` for a second graphics plugin, or
`--input-sdl` for keyboard/controller input. Merely enabling a second plugin or
input option does not mean those paths have been tested. Use `--set` repeatedly
for documented Mupen64Plus configuration overrides. The launcher's default
180-second timeout is a wall-clock limit, not a claim about realtime speed.

An optional Glide64mk2 run returned normally but its screenshot API produced
three entirely black frames under this software-rendering setup; the harness
rejected them. This does not establish a ROM defect. Rice is the verified
capture path. SDL input and sound remain untested at this stage.

Before calling a derived ROM compatible, capture the changed message itself,
inspect Persian shaping/bidi and reveal order, then exercise actual menu
choices, dynamic inserts, saves and gameplay. Repeat on another emulator core
where practical. A baseline title capture cannot validate a native text patch.

## Deterministic natural input and observed Persian

`scripts/emulator_check.py` is now the tracked launcher. It can compile the
original MIT input plugin `native/scripted_input.c` and read an input schedule
with `--input-script examples/new-game-input.txt`. Each row is first poll,
last poll, a hexadecimal button mask, X axis and Y axis. Polls are not video
frames; wider pulses and a late Start after name-entry transition were needed.
The input source was host ABI/schedule-tested and also exercised by the actual
Mupen core. It supplies normal controller input and does not alter the game ROM.

Run `proof-interactive-03` created a new SRAM save and reached actual gameplay
intro. Frame3000 visibly shows connected right-aligned Persian narration
(0x109E page0); frame4500 visibly shows the three-line Persian Navi call
(0x1099 page0). ROM/screenshot hashes and scoped observations are saved in
`private/emulator/persian-validation.json`. This verifies those observed pages,
not all19proof pages, all menus, dynamic inserts, sound or a whole playthrough.

## Core-frame input and later opening pages

Use `--input-clock frames --input-script examples/new-game-frame-input.txt`
with the tracked launcher. The original input plugin registers a core frame
callback for screenshots/stop; repeated controller polls within a frame do
not advance the schedule. Its host tests cover that distinction.

Actual run `proof-frame-clock-02` completed with standard4MB RDRAM and a new
save. Images at6500,11000,14000 were inspected: partial right-aligned Navi
text, a later three-line Persian Deku page, and the subsequent original English
NAME dialogue. The latter is an explicit v1 limitation and v2's first target.
Exact hashes and observations are in `private/emulator/persian-validation.json`.
This sequence does not individually verify all19pages or exhaustively test
reveal/fade, dynamic inserts, saves after gameplay, sound, or Android/Windows.
