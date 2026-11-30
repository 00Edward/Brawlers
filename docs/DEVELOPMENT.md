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
(two game instances over loopback), the menus, LAN rooms with spectators and rotation, 3-4 fighter fights,
the Studio and the clip editor.

## How the code is organised

| File | Job |
|---|---|
| `main.py` | Entry point; sets up logging to `game.log` |
| `game/app.py` | Window, main loop, scaling the 640x360 canvas to the screen, global keys (music F5-F8, F11, Ctrl+Shift+Q) |
| `game/config.py` | **Every tuning number**: speeds, attack frame data, damage, cooldowns, ports |
| `game/sim.py` | The rules: movement, platforms, attacks, combos, hits, rounds. No drawing, no keyboard, no network |
| `game/levels.py` | Platform layouts and spawn points of the two stages |
| `game/controls.py` | Turns key bindings into input bit masks |
| `game/render.py` | Draws the fight: stage, fighters, effects, health bars and meters |
| `game/sprites.py` | The fighters, drawn in code from stick-figure poses |
| `game/fight.py` | Fight screens: Dojo, LAN host and LAN guest (fighter or spectator), pause menu, victory screen |
| `game/room.py` | LAN rooms: who is in, who fights and who watches, turns after each match |
| `game/net.py` | LAN networking: host server, discovery broadcast, connections |
| `game/lobby.py` | Host and join screens |
| `game/menus.py` | Main menu, stage select, Settings, Controls |
| `game/audio.py` | Music playback, generated sound effects, callout voice lines |
| `game/scenes.py` | Dialogue scene and callout files on disk |
| `game/cutscene.py` | The close-up dialogue screen |
| `game/studio.py` | The Studio (Scenes and Actions tabs), recording screens and the clip editor |
| `game/voice.py` | Microphone recording and silence trimming |
| `game/backdrops.py`, `game/loading.py` | Backdrop photos and loading screens |
| `game/version.py` | The build number (a fingerprint of `game/*.py`) and the GitHub updater |
| `game/settings.py` | Loading and saving `settings.json`, with checks on every value |
| `tools/make_shortcut.py` | Creates the desktop shortcut and its icon |

### The simulation

`sim.Match(level, fighters=2..4, mode="match"|"spar"|"dojo", dummies=...)`
holds a fight. `Match.step(inputs)` advances it by one frame (1/60 s). `inputs`
is a list of bit masks, one per fighter (`LEFT`, `RIGHT`, `UP`, `DOWN`,
`SPRINT`, `PUNCH`, `KICK`, `BLOCK`); dummies ignore theirs. Each step leaves a
list of `events` (hits, blocks, swings, callouts) that the renderer and audio
react to.

Because the simulation knows nothing about keyboards or screens, the Dojo and
the LAN host run exactly the same code, and the tests drive it directly.

### LAN

The host's `room.Room` tracks everyone in the room and their place in line;
`Room.new_match()` builds a `Match` for the first people in the queue and
`Room.rotate()` sets the line for the next one. The host runs the `Match`. Each
guest sends its input mask every frame and receives a full snapshot
(`Match.snapshot()`) every frame, together with which fighter it controls
(`you`, or none for a spectator), one JSON object per line over TCP. Discovery
replies carry the room's mode, people, size and stage as JSON. `Match.apply_snapshot()` validates everything it receives.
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
