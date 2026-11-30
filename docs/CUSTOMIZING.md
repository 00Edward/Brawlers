# Customizing

[Back to the README](../README.md)

## Settings

Open **SETTINGS** from the main menu, or press **Esc** during a fight and choose
**Settings**. Settings are grouped into **DISPLAY**, **AUDIO**, **MATCH RULES**
and **CONTROLS**; Esc goes back up a level. Changes are saved straight away to
`settings.json` in the game folder. Delete that file to go back to the defaults.

| Setting | Choices |
|---|---|
| **Display:** Full screen | On / off (also F11) |
| **Audio:** Music | On / off |
| Mute music for now | Silences the music until you unmute (also F6, or the speaker icon) |
| Music volume | 0% to 100% |
| Gameplay volume | 0% to 100%; sound effects and voice lines |
| Shuffle music | On / off |
| Track | The track playing. Left/Right change it. Enter makes it the opening track (see below). |
| Previous track / Skip track | Move through your music |
| Add music files... / Open music folder | See [Your music](#your-music) |
| **Match Rules:** Rounds to win | 1, 2 or 3 |
| Round time | 60, 99 or no limit |
| **Controls** | See [Key bindings](#key-bindings) |
| **Fighter colour** | See [Fighter colour](#fighter-colour) |

Round settings changed mid-fight apply from the next match.

## Fighter colour

**Settings > Fighter colour** sets the colour of your fighter:

- click one of the 16 ready-made colours,
- or change **Red**, **Green** and **Blue** with Left/Right (5 at a time), or
  press Enter on one of them and type a number from 0 to 255,
- or press Enter on **Hex** and type a code such as `FF8800`.

**Use the usual colour** goes back to the default (black). Your colour shows in
the Dojo, on the main menu, and to everyone in LAN games; fighters who have not
chosen one keep the usual black, white, gold or blue for their place.

## Your music

The game ships without music. To add some:

- **Settings > Audio > Add music files...** and choose files, or
- **Settings > Audio > Open music folder** and copy files into it, or
- in windowed mode (F11), drag music files onto the game window.

MP3, OGG, WAV and FLAC all work. Music starts by itself when the game opens and
plays the tracks in turn (or shuffled). **F8** (or F5) or **Skip track** moves on;
**F7** or **Previous track** goes back, even when shuffled. **F6** mutes and
unmutes, as does the speaker icon on the title page and loading screens. The
keyboard's own media keys work too.

**Opening track:** play the track you want, then press **Enter** (or click) on
the **Track** line in Settings > Audio. It shows `(opens game)` and from then on always
plays first when the game starts. Press it again to clear the choice.

Your music stays on your PC; it is not uploaded to GitHub.

## Backdrop photos

Every fight uses a random photo from the `backdrops` folder as its background,
toned down so the fighters stand out. The Dojo shows it full size on a loading
screen first, and LAN games show it over the start of round 1. Each photo is
used once before any repeats.

- **Add your own:** put JPG or PNG files in `backdrops`. 16:9 looks best; other
  shapes are cropped. The file name becomes the caption, so `cape_sounion.jpg`
  shows as CAPE SOUNION.
- **Remove them all** to go back to the drawn Rooftops and Courtyard stages.
- The stage you pick still decides where the platforms are.
- For LAN games, both PCs need the same photos to see the same background.

## Key bindings

**Settings > Controls** lists every action and its key. Click a key, or select
it and press Enter, then press the new key. If that key was already in use, the
two swap. **Esc** cancels; **Restore default keys** puts everything back.
Esc, F5 to F8 and F11 cannot be assigned. The defaults are A/D move, Space
jump, W up, S duck, Left Shift sprint, P punch, K kick, Left Alt block,
J push and I grab.

## Local two-player

A mode for two people on one keyboard exists but is switched off for now. To
turn it on, open `game/config.py` and change:

```python
LOCAL_PLAYERS = 1
```

to `2`. **LOCAL VERSUS** then appears on the main menu, and Settings > Controls
shows a second column. Player 2's default keys are the arrow keys, Right Ctrl
(sprint), comma (punch), full stop (kick) and slash (block).

## Desktop shortcut

```powershell
python tools/make_shortcut.py
```

Run from the game folder, this creates (or fixes) a **Mono Brawl** shortcut on
the desktop that starts the game without a console window.
