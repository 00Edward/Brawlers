# Mono Brawl

A two-player platform fighting game: a black fighter against a white fighter.

## Run

Double-click **Mono Brawl** on the desktop. To run it by hand instead:

```powershell
pip install -r requirements.txt
```

```powershell
python main.py
```

If you move this folder, run `python tools/make_shortcut.py` to fix the shortcut.

## Controls (see and change them in Settings > Controls)

| Action | Key |
|---|---|
| Move | A / D |
| Jump | W |
| Duck (hold) | S |
| Drop off a platform | Double-tap S |
| Sweep | Hold S, press V |
| Sprint (hold) | Left Shift |
| Dash | Double-tap A or D |
| Punch | G |
| Kick | V |
| Block (hold, on the ground) | Left Alt |

**Ctrl + Shift + Q** quits the game immediately, from any screen.

Esc opens the in-game menu (Resume, Settings, Leave match). This pauses
practice fights; a LAN fight keeps running. F5 skips to the next music track,
F11 toggles full screen.

The second player on the same keyboard is switched off for now, so **Local
Versus** is hidden: play another person over LAN. To bring it back, set
`LOCAL_PLAYERS = 2` in `game/config.py`.

Settings has separate music and gameplay volume controls.

## Practice

**Practice** on the main menu puts you (Player 1 keys) against a dummy that just
stands there. It respawns with full health shortly after a knockout. There is no
timer or round count; press Esc to leave.

## Dialogue scenes (Scene Studio)

Before a Practice fight, a close-up scene shows both fighters split by a
lightning bolt while they say their lines. Black speaks first, then White. Press
Enter or Esc to skip it.

Make your own under **Scene Studio** on the main menu:

* **+ New scene**, then for each fighter **Record** (3-2-1 countdown, Enter to
  finish) or **Import file** (WAV, MP3, OGG, FLAC). Each line must be under
  8 seconds; a fighter can have one line per scene.
* **Play**, **Preview scene**, **Rename**, **Delete line** and **Delete scene**
  for editing. Delete buttons need a second press.
* **Edit clip** opens the clip editor: drag the green start and red end
  markers on the waveform (or nudge them with the buttons), **Auto trim
  silence**, change the volume, **Play**, then **Save**. It works for scene lines
  and callout voices alike.
* New recordings are trimmed automatically so the voice starts the moment the
  line plays; older clips skip their leading silence when played.
* **Plays before Practice: YES** picks the scene used. Only one can be picked;
  with none, Practice starts straight away.

Voices follow the gameplay volume, and the music turns down while a scene plays.
The microphone is only open while the RECORDING screen is showing. If nothing is
heard, check Windows Settings > Privacy & security > Microphone, and allow
desktop apps.

Each scene is a folder in `scenes/` (a `scene.json` plus `black.*` and
`white.*` clips), so you can back them up or copy them to another PC.

## Backgrounds and loading screens

Every fight gets a random photo from the `backdrops` folder (20 Greek and Roman
scenes to start with). Each one is shown once before any comes round again, and
the same one never plays twice in a row.

* **Practice:** a loading screen shows the photo full size with the stage name and
  a tip, then fades into the fight. Enter skips it after a moment; Esc goes back.
* **LAN games:** the photo covers the start of round 1 with "ROUND 1" on top,
  then fades into the fight. The host picks it and both PCs show the same one.
  A rematch gets a new photo.
* In the fight itself the photo is toned down to mid brightness so both the black
  and the white fighter stay easy to see. The platforms and floor take its colours.
* The stage you choose (Rooftops or Courtyard) still sets the platform layout.

To add your own, drop JPG or PNG files into `backdrops` (16:9 looks best; other
shapes are cropped to fit). The file name becomes the caption, so
`cape_sounion.jpg` shows as CAPE SOUNION. With the folder empty, the original
drawn stages come back. For LAN games, both PCs need the same pictures; if the
client is missing one, it just shows the drawn stage.

## Rules

* Punch is fast and does 6 damage. Kick is slower, reaches further and does 11.
* **Combo: punch, punch, kick.** The kick becomes a roundhouse that does 18
  damage. Press each button separately; you do not need exact timing. If the
  first punch lands at close range, the rest of the combo follows through unless
  something interrupts it. Blocking stops it.
* **Duck** to let punches and roundhouses pass over you. Normal kicks still hit.
* **Sweep** (duck + kick): 8 damage and knocks the opponent down. Nothing can
  hurt a fallen fighter until they are back on their feet. Jump over it or block it.
* **Leaping attacks:** while sprinting, press and *hold* Punch for a jumping
  punch or Kick for a flying kick. Start from anywhere: you fly toward the
  opponent, up to three quarters of the stage, sinking slightly as you go. The
  farther away you start, the harder it hits (jump punch 8 to 22, flying kick
  10 to 26). A quick tap still gives the normal attack. They share a 5 second
  cooldown, shown under the dash meter.
* **Dive:** press or hold S during a leap to plunge down at a steep angle.
  Holding S carries you through platforms; a tap lands on the next one below.
* **Gravity hits:** leap from a platform and strike someone lower down for bonus
  damage (more the bigger the drop). The victim flashes violet, the lightning
  turns violet and GRAVITY PUNCH! or GRAVITY KICK! pops up. Record a voice line
  for each pop-up in Scene Studio > Callout voices (under 4 seconds); recorded
  lines are kept in the `callouts` folder.
* Heavy hits (roundhouse and leaping attacks) burst into sparks, light the
  screen with lightning, rumble it and flash the victim red.
* Dash: a quick burst left or right, on the ground or in the air. You get two;
  after the second, both come back 20 seconds later. The meter under each health
  bar shows what is left. Dashes reset each round.
* Blocking stops all damage. You cannot block in the air.
* First to 2 round wins (1-3 in Settings). On time up, more health wins.

## LAN play

1. Both PCs need this folder and must be on the same home network.
2. One player: **Host LAN Game**, pick a stage. The host plays black.
3. Other player: **Join LAN Game**, choose the game in the list, or type the
   host's IP address shown on the host screen.
4. If Windows Firewall asks, allow Python on **private** networks.

Each player uses the Player 1 keys on their own PC. The host's round settings
apply. Ports used: TCP 50707, UDP 50708. Connections from outside the local
network are refused. There is no password, so host only on a network you trust.

## Your music

Put MP3, OGG, WAV or FLAC files in the `music` folder, or use **Settings > Add
music files**. In windowed mode you can also drag files onto the game. Music
starts automatically and plays the tracks in turn (or shuffled). Settings has
**Previous track** and **Skip track** buttons (also in the in-game Settings), and
F5 skips too. Press Enter (or click) on the **Track** line to make that track
always open the game; press it again to clear it.

## Art and sound

The fighters, drawn stages and sound effects are generated by the code. The
photos in `backdrops` were supplied as free to use. To use your own art, change
`game/sprites.py`. Free CC0 art is available from sites such as kenney.nl and
opengameart.org (check each item's licence).

## Tests

```powershell
python -m unittest discover -s tests
```
