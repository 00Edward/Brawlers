# Customizing

[Back to the README](../README.md)

## Settings

Open **SETTINGS** from the main menu, or press **Esc** during a fight and choose
**Settings**. Settings are grouped into **DISPLAY**, **AUDIO**, **MATCH RULES**,
**CONTROLS** and **FIGHTER COLOUR**, all shown on the main menu screen itself.
Choosing a category drops its settings down as bubbles below it, and the other
categories step aside; **Esc** or the **BACK** line closes the drop-down, and
pressing it again leaves Settings. **LAN > HOST** works the same way, dropping
down **SPAR** and **MATCH**. Long pages turn like a slot wheel: the chosen line is
in the middle and the others shrink and fade above and below it. Changes are saved straight away to
`settings.json` in the game folder. Delete that file to go back to the defaults.

| Setting | Choices |
|---|---|
| **Display:** Full screen | On / off (also F11) |
| **Audio:** Music | On / off |
| Mute | Yes / no. Remembered the next time the game opens (also F6, or a speaker button) |
| Music volume | 0% to 100% |
| Gameplay volume | 0% to 100%; sound effects and voice lines |
| Shuffle music | On / off |
| Opening song | The song that always plays first when the game opens: Ready 4 War by default, NONE, or any of your songs |
| Add music files... | See [Your music](#your-music) |
| **Match Rules:** Rounds to win | 1, 2 or 3 |
| Round time | 60s, 99s or no limit |
| **Controls** | See [Key bindings](#key-bindings) |
| **Fighter colour** | See [Fighter colour](#fighter-colour) |

Round settings changed mid-fight apply from the next match.

## Fighter colour

**Settings > Fighter colour** sets the colour of your fighter:

- run through the 16 ready-made colours on the **Colour** line with Left/Right,
- or change **Red**, **Green** and **Blue** with Left/Right (5 at a time), or
  press Enter on one of them and type a number from 0 to 255,
- or press Enter on **Hex** and type a code such as `FF8800`.

The fighter on the left of the main menu shows the colour as you change it.
**Use the usual colour** goes back to the default (black). Your colour shows in
the Dojo, on the main menu, and to everyone in LAN games; fighters who have not
chosen one keep the usual black, white, gold or blue for their place.

## Your music

The game ships without music. To add some:

- **Settings > Audio > Add music files...** and choose files, or
- copy files into the `music` folder inside the game folder, or
- in windowed mode (F11), drag music files onto the game window.

MP3, OGG, WAV and FLAC all work. Music starts by itself when the game opens and
plays the tracks in turn (or shuffled).

The top left of every screen except the fight shows what is playing, with three
buttons and their keys: **mute** (F6), **previous track** (F7) and **next track**
(F8; F5 works too). Click them or press the keys; the keyboard's own media keys
work as well. Mute is remembered between games.

**Opening song:** Settings > Audio > Opening song picks the song that always
plays first when the game opens: **Ready 4 War** by default, **NONE** for the
usual order, or any of your songs.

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

**Settings > Controls** lists every action and its key. Select one (or click
it) and press Enter, then press the new key. If that key was already in use, the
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
