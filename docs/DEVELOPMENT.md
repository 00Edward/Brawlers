# Development

[Back to the README](../README.md)

## Setup

```powershell
pip install -r requirements.txt
```

```powershell
python main.py
```

Errors are written to `game.log` in the game folder (the desktop shortcut runs
without a console).

## Tests

```powershell
python -m unittest discover -s tests
```

The tests run headless (SDL's dummy video and audio drivers). They never use the
real microphone, settings, scenes or callout folders: those are swapped for
temporary ones. They cover movement, collisions, every attack, combos and the
anti-lock rule, knockdowns, leaps and gravity hits, rounds, the LAN protocol
(two game instances over loopback), the menus, Scene Studio and the clip editor.

## How the code is organised

| File | Job |
|---|---|
| `main.py` | Entry point; sets up logging to `game.log` |
| `game/app.py` | Window, main loop, scaling the 640x360 canvas to the screen, global keys (F5, F11, Ctrl+Shift+Q) |
| `game/config.py` | **Every tuning number**: speeds, attack frame data, damage, cooldowns, ports |
| `game/sim.py` | The rules: movement, platforms, attacks, combos, hits, rounds. No drawing, no keyboard, no network |
| `game/levels.py` | Platform layouts and spawn points of the two stages |
| `game/controls.py` | Turns key bindings into input bit masks |
| `game/render.py` | Draws the fight: stage, fighters, effects, health bars and meters |
| `game/sprites.py` | The fighters, drawn in code from stick-figure poses |
| `game/fight.py` | Fight screens: Practice, LAN host and LAN client, pause menu, victory screen |
| `game/net.py` | LAN networking: host server, discovery broadcast, connections |
| `game/lobby.py` | Host and join screens |
| `game/menus.py` | Main menu, stage select, Settings, Controls |
| `game/audio.py` | Music playback, generated sound effects, callout voice lines |
| `game/scenes.py` | Dialogue scene and callout files on disk |
| `game/cutscene.py` | The close-up dialogue screen |
| `game/studio.py` | Scene Studio, the recording screens and the clip editor |
| `game/voice.py` | Microphone recording and silence trimming |
| `game/backdrops.py`, `game/loading.py` | Backdrop photos and loading screens |
| `game/settings.py` | Loading and saving `settings.json`, with checks on every value |
| `tools/make_shortcut.py` | Creates the desktop shortcut and its icon |

### The simulation

`sim.Match.step(inputs)` advances the fight by one frame (1/60 s). `inputs` is a
pair of bit masks, one per player (`LEFT`, `RIGHT`, `UP`, `DOWN`, `SPRINT`,
`PUNCH`, `KICK`, `BLOCK`). Each step leaves a list of `events` (hits, blocks,
swings, callouts) that the renderer and audio react to.

Because the simulation knows nothing about keyboards or screens, Practice and
the LAN host run exactly the same code, and the tests drive it directly.

### LAN

The host runs the `Match`. The client sends its input mask every frame and
receives a full snapshot (`Match.snapshot()`) every frame, one JSON object per
line over TCP. `Match.apply_snapshot()` validates everything it receives.
**Change `PROTOCOL_VERSION` in `config.py` whenever the snapshot format
changes**, so mismatched versions are refused instead of misbehaving.

## Changing the game

- **Balance:** almost everything is in `game/config.py`. Each attack in
  `ATTACKS` has `startup`, `active` and `recovery` frames, `damage`, `hitstun`,
  `blockstun`, `knockback` and a hit `box` (forward start, top, forward end,
  bottom, measured from the fighter's feet).
- **The anti-lock rule:** after any hit, the victim must be able to act before a
  new attack can land, except inside the punch, punch, kick combo. The test
  `test_no_endless_lock_from_mashing` checks this; run it after changing frame
  data.
- **Stages:** edit `LEVELS` in `game/levels.py`. Platforms are `(x, y, width)`
  on the 640x360 canvas; the floor is at `GROUND_Y`. Add `"ground": (left,
  right)` to make the floor stop short of the walls so fighters can fall off
  (see the Island); `RING_OUT_DAMAGE` in `config.py` sets the cost of a fall
  (100 makes it an instant knockout). Each stage needs a drawing in
  `THEMES` in `game/render.py`.
- **Art:** the fighters are posed in `game/sprites.py`. To use image sprites,
  replace `SpriteSet`.
- **New callouts:** add an entry to `CALLOUTS` in `game/scenes.py` and to
  `CALLOUT_TEXT` in `game/render.py`, and emit the event from `sim.py`.

## What is not in the repository

`.gitignore` leaves out each player's own `settings.json`, `game.log`, music,
dialogue scenes and callout recordings.
