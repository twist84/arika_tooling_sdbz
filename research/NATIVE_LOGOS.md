# The logos at the start

- [EU-beta startup logos: CAppLogoMain native lifecycle](#eu-beta-startup-logos-capplogomain-native-lifecycle)
- [Original EU-beta boot logos: resource names, loading and sprite setup](#original-eu-beta-boot-logos-resource-names-loading-and-sprite-setup)

## EU-beta startup logos: CAppLogoMain native lifecycle

Target: original EU-beta `SLES_541.61` (4,180,784 bytes), SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.
The executable was locally hash-verified before disassembly. No binary bytes,
textures, fonts, or screen captures are committed.

### Distinct startup applications

ELF string getters and embedded class-name records reveal at least:

| Name | Evidence | Status |
| --- | --- | --- |
| `CAppLogoMain` | name literal `0x4D91F8`; getter `0x41EC80`; base/phase vtables `0x4F7250`/`0x4F7278` | logo lifecycle recovered below |
| `CAppWarning` | name literal `0x4D8518`; base/phase vtables `0x4F72B0`/`0x4F72D8` | separate next research target |
| `CAppTitleMain` | name literal `0x4D7F90` | separate next research target |

These identities are not evidence of the precise initial app order.
The three logo resource keys are now recovered independently in
[research/NATIVE_LOGOS.md](NATIVE_LOGOS.md#original-eu-beta-boot-logos-resource-names-loading-and-sprite-setup).
Do not infer boot sequencing from ELF string proximity.

### Logo application vtable and state fields

`0x41E620` constructs the `CAppLogoMain` application and stores the
`0x4F7250` base and `0x4F7278` phase vtables. The phase vtable
contains callbacks `0x41E680` (initialize), `0x41E750` (resource
setup/loading), `0x41E850` (begin), `0x41E890` (update),
`0x41EB00` (release), and `0x41EB90` (sprite render preparation).

| Object offset | Native evidence | Meaning in the isolated model |
| --- | --- | --- |
| `+0x28` | `0x41E8A0` / `0x41E8B0` | clock-object pointer; its `+4` float is added each update |
| `+0xA0` | `0x41E934` / `0x41EC38` | skip input latch |
| `+0xA1` | `0x41E904` | active logo index, copied from `+0xA2` |
| `+0xA2` | `0x41E92C..0x41E93C` | next logo index, wraps through 0,1,2 |
| `+0xA4` | `0x41E8A8` | logical update phase |
| `+0xA8` | `0x41E764..0x41E7E8` | resource loader index; not a display clock |
| `+0xAC` | `0x41E8A4..0x41E8BC` | accumulated float32 age |

All initial zeroes follow explicit stores at `0x41E620..0x41E67C`
or `0x41E680..0x41E748`, not assumed host defaults.

### State transitions at 0x41E890

| Phase | Branch/evidence | Result |
| --- | --- | --- |
| 0 | `0x41E900..0x41E950` | copy next logo into active; advance next mod 3; clear skip and age; phase 1, *falls into phase 1* |
| 1 | `0x41E954..0x41E970` | if `0x2C0C20` nonzero, hold; otherwise age=0, phase 2, *falls into phase 2* |
| 2 | `0x41E974..0x41E990` + `0x41EBF0` | hold until either input gate or `age >= 2.0`; then phase 3, **returns; phase 3 executes next update** |
| 3, logos 0/1 | `0x41E994..0x41E9E4` and `0x41EAC0` | if not skip-latched, invoke two helper calls; phase 4 |
| 3, logo 2 | `0x41E9C0` to `0x41EA78` | invoke final two helper calls; optional `0x3E0B00` if skip-latched; phase 10 |
| 4 | `0x41E9E8..0x41EA08` | hold while `0x2C0C20` nonzero; else age=0, phase 5, **returns; phase 5 executes next update** |
| 5 | `0x41EA0C..0x41EA50` | hold until float32 `age >= 0x3DAAAAAB` (approximately 1/12 second); invoke helpers and restart at phase 0 |
| 10 | `0x41EA54..0x41EA68` | return completion `v0=1` only when `0x2C0C20` returns zero |

The logo's two-second age is measured **after** phase 1's readiness
gate returns zero; phase 1 can take arbitrarily many ticks. The
native implementation falls from phase 0 into phase 1 and 2 within one update,
but **not** from 2 into 3 or from 4 into 5.
An authored 60 FPS transition schedule would be incorrect.

At `0x41EC50`, two input sources read halfwords at offset `+0x22`,
test bit `0x10` and OR the results. Their physical button identity
has not been independently captured. If active, `0x41EBF0` sets
`+0xA0` and returns ready immediately; otherwise it tests age against
exact `2.0f` (`0x41EC10..0x41EC20`). The 1/12-second value is
the raw float32 constant `0x3DAAAAAB` (`0x41EA10..0x41EA20`).

### Implementation

`arika/boot/logo_runtime.py` implements deterministic `c_logo_runtime.step(`
`delta_seconds, audio_busy, controller0, controller1)` with an independent
`begin()`, `snapshot()`, and emitted external-call markers. The external
`audio_busy` boolean is exactly the observed return from `0x2C0C20`,
**not** an assertion that a sound is audible. No wall clock or
Qt timer exists in the model. Age updates round to float32.

Give its CLI a JSON array of observed/synthetic per-update inputs:

```json
[
  {"delta_seconds": 0.0, "audio_busy": false},
  {"delta_seconds": 2.0, "audio_busy": false},
  {"delta_seconds": 0.0, "audio_busy": false}
]
```

```sh
python -m arika.boot.logo_runtime samples.json --elf path/to/EU-beta/SLES_541.61
python -m unittest discover -s tests -p 'test_logo_runtime.py' -v
```

Pass `--elf` to hash-check the original input and its key instruction
words. CI does not ship an ELF: without the optional
`SDBZ_EU_BETA_ELF` environment variable, the precise ELF test is skipped.
All other synthetic tests run in Windows/Linux CI.

### Not yet recovered

- The three logo resource **names**, asynchronous loader path and sprite
  rectangle are recovered. Runtime resource object identity, TIM2 chunk
  selection when ambiguous, and actual GS texture bindings are still unknown.
  See [research/NATIVE_LOGOS.md](NATIVE_LOGOS.md#original-eu-beta-boot-logos-resource-names-loading-and-sprite-setup).
- The downstream app route after phase 10 returns completion.
- The meaning of native helper `0x3E0B00` and whether the two
  `0x2C0C90`/`0x2C08A0` calls directly correspond to audio or fades.
- Exact startup screen pixels, alpha/depth/GS state and native raster
  parity. The native sprite source/destination rectangles are now proven.
- `CAppWarning` initialization/update/draw and `CAppTitleMain` flow.

**Next:** capture runtime resource/GS state for pixel parity and trace
`CAppWarning` plus its handoff into `CAppTitleMain`. The separate
original-asset Qt preview is described in [Original EU-beta boot logos: resource names, loading and sprite setup](#original-eu-beta-boot-logos-resource-names-loading-and-sprite-setup).

## Original EU-beta boot logos: resource names, loading and sprite setup

Target: verified **EU beta** `SLES_541.61`, 4,180,784 bytes, SHA-256
`80499dc1456e57ce939b150520069b413a6c9b18e529bb2cc8e608c48c031bd0`.

This work builds upon [research/NATIVE_LOGOS.md](NATIVE_LOGOS.md#eu-beta-startup-logos-capplogomain-native-lifecycle)
and deliberately avoids main-menu rendering. All addresses are original
EE virtual addresses. Do not substitute the similarly named retail EU ELF.

### Three exact resources, in native display order

At `0x41E754..0x41E77C`, `CAppLogoMain::load` retrieves three
**32-bit address values**, encoded through `lwc1` and stores them
into stack slots. The pointer words are at `0x4B4770..0x4B4778`.
The loader uses the current `this+0xA8` index to select the
corresponding name and 12-byte resource wrapper.

| Logo index | Pointer table | String address | Native resource key | Wrapper pointer field |
| ---: | --- | --- | --- | --- |
| 0 | `0x4B4770` | `0x4D91A0` | `dis/d03/d03t0205` | `this+0x2C` |
| 1 | `0x4B4774` | `0x4D91C0` | `dis/d03/d03t0203` | `this+0x30` |
| 2 | `0x4B4778` | `0x4D91E0` | `dis/d03/d03t0202` | `this+0x34` |

These are **actual embedded resource keys**, not guesses from artwork.
They do not include file extensions in the ELF. Do not use the
similarly named `dis/main_menu` resource.

### Native resource lifecycle

- `0x41E7B4` obtains the active wrapper pointer from
  `this+0x2C+4*loader_index`. When present, `0x41E7C0`
  calls `0x2FB8C0` to test whether it is ready. Only then is
  `+0xA8` incremented.
- If no wrapper exists, `0x41E7F0` calls allocator `0x1110C0`
  **with length 12**. It initializes the wrapper via `0x2FB9B0`
  and invokes `0x2FB850 → 0x2FB560` with the selected string.
  `0x1110C0` is an allocator, not a resource ID 12.
- `0x41E7E0..0x41E7E8` returns ready only after
  **all three** indexed wrappers have finished loading.
- The release callback `0x41EB00` iterates the three wrappers,
  uses `0x2FB860` to clear them, and releases the application clock.
- `0x2FB960` unwraps a ready resource through wrapper `+0x08`,
  then record `+0x34` and its first pointer. An unready wrapper
  returns zero. That result is **not a proven PIX index**.

The display-phase logo index `this+0xA1` is distinct from the loader
index `this+0xA8`. Do not mix them.

### One native sprite instance, re-bound for each draw

The class initializes exactly one embedded generic sprite at
`this+0x40` in `0x41E680`.

| Native call | Implementation | Recovered sprite fields |
| --- | --- | --- |
| `0x41E6E8` | `0x2FD910` | `sprite+0x4D = 1` |
| vtable `+0x14` at `0x41E708` | `0x2FD970` | source bounds `(0, 0, 512, 447)`, stored at `+0x28..+0x2E` |
| vtable `+0x20` at `0x41E728` | `0x2FD920` | destination bounds `(0, 0, 512, 448)`, stored at `+0x4E..+0x54` |

At draw callback `0x41EB90`:
1. Read active index `this+0xA1` and pick the corresponding wrapper.
2. Call `0x2FB960` and pass the returned resource pointer to
   `0x2FD8F0`, with four **initial** sampler bytes `(0,1,0,0)`.
3. Dispatch the sprite's vtable `+0x10` draw function `0x2FD8A0`.

This confirms which **logical resource** is attached to the sprite
and which texture/screen rectangles were initialized. The actual
runtime resource object, intermediate opcode-1 commands, GS
`TEX0/TEX1/CLAMP/ALPHA/TEST/ZBUF` and framebuffer output require
captured execution. Initial selector 1 is consistent with an
initial linear preference, **not** evidence of final per-draw GS state.

### Integrated Arika Editor startup/splash view

The existing `arika/editor/editor.py` **Menu** workspace now has two independent
tabs: **Main menu** and **Startup / Splash**. To use it:

1. Start `launch_editor.bat` as usual.
2. Use **File → Open archive…** and select your EU-beta
   `INFO.DAT` / `GAME.DAT` pair.
3. Select **Menu** in the workspace bar (or **Menu Editor** in the view
   dropdown), then **Startup / Splash**.
4. Use **Play** to run the three-logo sequence automatically,
   **Pause** to freeze its current native state, and **Play** again to
   resume. **Step one native update** still advances exactly one logical
   update using the **Observed delta** field when paused.
5. **Reset** restarts the logo state without reloading the archive.
   Changing the archive or leaving the Startup / Splash tab pauses
   playback, so no old resources continue running in the background.

The logo viewer consumes the **same** `m_virtual_files` mapping as the
existing main-menu preview. No additional file dialogs, writes to disk,
proprietary assets in Git, or separate process are needed. Archive
replacement clears the prior logo images, missing keys and ambiguous
resource matches are reported, and the Qt canvas fits the editor tab
while preserving the diagnostic 4:3 presentation.

The original loader names extensionless resource keys. The integrated
archive matcher accepts those keys and their standard `.pix` archive
suffix, normalized for slashes/case; it never searches by basename or
silently chooses an atlas. This is still a **logo application**
diagnostic, separate from the already recovered main-menu state machine.

The standalone `arika/boot/logo_preview.py` CLI remains available if
needed. Supply extracted assets whose names match the native keys:

```text
extracted/dis/d03/d03t0205
extracted/dis/d03/d03t0203
extracted/dis/d03/d03t0202
```

```sh
python -m arika.boot.logo_preview --assets-root extracted --elf SLES_541.61
```

Alternatively use the user's original archive pair:

```sh
python -m arika.boot.logo_preview --info INFO.DAT --game GAME.DAT --elf SLES_541.61
```

The standalone tool extracts those exact keys with the existing archive
backend, if supplied. Both preview modes support only a single unambiguous
FPIX/XPIX/TIM2 image (or standalone TIM2); multiple texture entries
are **reported as unresolved**, not silently mapped to entry zero.
Missing or unsupported resources show an explicit message.

The display uses the proven native rectangles in a 512×448 logical
canvas presented as 4:3. A **manual logical-step** control accepts
`delta_seconds`, the external `0x2C0C20` busy result, and bit
`0x10` controller input for one update. **Play/Pause** uses a Qt
precise timer for UI scheduling and forwards the **measured monotonic
elapsed time** since the last callback; the 16 ms timer interval is
only a UI refresh target, not an assumed native PS2 frame duration.
Pausing preserves the current phase, logo index and age. Resuming
starts a fresh elapsed-time measurement, without counting paused
time. Completion stops the timer and disables further playback
until Reset. **Observed delta** remains a manual-step control
and does not override automatic elapsed-time playback.

This is a diagnostic preview: external `0x2C0C20` readiness is
controlled by the **busy** checkbox, not actual game audio;
the input bit is sampled once per update. No authored global frame
clock, synthetic fade timings, system-font substitute, or guessed
sprite selection schedule is introduced.

**Known visual limitations:** Qt uses its own sampling and blending;
the comparison display stretches 512×448 to 4:3, and the real game
may apply further GS state and presentation processing. The result
is a resource/placement diagnostic, not a PCSX2 pixel-perfect match.

### Reproducibility

```sh
python -m arika.boot.logo_resources SLES_541.61 --assets-root extracted
python -m unittest discover -s tests -p 'test_logo_runtime.py' -v
python -m unittest discover -s tests -p 'test_logo_resources.py' -v
python -m unittest discover -s tests -p 'test_logo_preview.py' -v
```

The exact-ELF tests opt into the private binary through
`SDBZ_EU_BETA_ELF`. CI uses only generated synthetic TIM2/FPIX
images and verifies the Qt output offscreen; no proprietary data
or screenshots are committed.

### Further scope

Next examine `CAppWarning` and `CAppTitleMain` launch
and handoff callsites, along with the boot-logo asset data and
observed native GS commands if original PCSX2 captures are available.
Do not infer application order solely from ELF string proximity.
