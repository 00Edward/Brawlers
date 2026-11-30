# Customizing

[Back to the README](../README.md)

## Settings

Open **SETTINGS** from the main menu, or press **Esc** during a fight and choose
**Settings**. Settings are grouped into **DISPLAY**, **AUDIO**, **MATCH RULES**,
**CONTROLS** and **FIGHTER COLOUR**, all shown on the main menu screen itself,
plus **UNINSTALL** (see [Uninstalling](#uninstalling)).
A short category (Display, Match Rules, Fighters) drops its settings down as
bubbles right under it, pushing the categories below it down, with a cash
register's cha-ching (and a clack when it closes). The other
categories stay in view but darkened and cannot be chosen; only the new bubbles
and **BACK** can. **Esc** or **BACK** closes the drop-down, and pressing it again
leaves Settings. Long ones (Audio, Controls) open their own page. **LAN > HOST** works the same way, dropping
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
| **Fighters:** CPUs | 0 to 3 CPUs in the Dojo and in the menu's right-hand box |
| User / CPU colours | See [Fighter colour](#fighter-colour) |

Round settings changed mid-fight apply from the next match.

## Fighter colour

The main menu shows the **USER** (you) in the left box and the **CPUs** in the
right box. The button under that box shows how many (**0 CPUS** to **3 CPUS**) and adds one each press up to 3, then
goes back to none; with more than one, they spar together in the box.
Click the small **colour wheel** in the inner top corner of a box (or choose a
colour under **Settings > Fighters**). The colour page has:

- tabs along the top for the **USER** and each **CPU** (Up/Down move between
  them),

- a **colour picker**: click or drag on the square (how strong and how bright)
  and on the strip beside it (which colour); Left/Right shift the colour too,
- a **HEX** bubble, shown as `#______` while you type six hex digits (click it
  or press Enter), and an **RGB** bubble, shown as `(___, ___, ___)` while you
  type red, green and blue from 0 to 255 (click it or press Tab; a comma or Tab
  moves to the next number). Enter sets the colour; Esc cancels,
- **USUAL COLOUR** to go back to the default.

The usual colours are black for the user, then white, gold and blue for CPUs 1 to 3.
The CPU colours are used for the Dojo's dummies. Your colour shows in
the Dojo, on the main menu, and to everyone in LAN games; fighters who have not
chosen one keep the usual black, white, gold or blue for their place.

## Your music

The game ships without music. To add some:

- **Settings > Audio > Add music files...** and choose files, or
- copy files into the `music` folder inside the game folder, or
- in windowed mode (F11), drag music files onto the game window.

MP3, OGG, WAV and FLAC all work. Music starts by itself when the game opens.

The music plays from a **queue**, like a streaming playlist: the order is made
once (shuffled, or A to Z with Shuffle off), and previous and next walk along
it, so going back and forward always returns to the same songs. A song more
than three seconds in goes back to its own start first.

The top left of every screen except the fight shows what is playing, with five
buttons and their keys:

| Button | Key | Does |
|---|---|---|
| Mute | F6 | Mutes and unmutes; remembered between games |
| Previous | F7 | The song before in the queue |
| Next | F8 (or F5) | The next song in the queue |
| Reshuffle | F9 | A new shuffled order; the song playing keeps playing |
| Repeat | F10 | Repeat all (default), repeat this song, or no repeat (stops at the end) |

Click the buttons or press the keys; the keyboard's own media keys work too.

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
Esc and F5 to F11 cannot be assigned. The defaults are A/D move, Space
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

## Uninstalling

**Settings > UNINSTALL** (on the main menu's Settings, not the one over a fight)
asks you to press it again, then opens the uninstall window and closes the game.
You can also double-click `installer\MonoBrawlUninstall.bat`. The window:

1. waits for the game to close;
2. copies `music`, `scenes`, `callouts` and `settings.json` to
   **Documents\Mono Brawl saved** (untick **Keep my music...** to skip this);
3. removes the desktop shortcut, but only if it opens this copy of the game;
4. removes pygame-ce, only if you tick that box;
5. sends the game folder to the **Recycle Bin**, so it can be restored.

Python stays installed. If the folder is a Git clone, the window warns that
unpushed changes go to the Recycle Bin with it. To put your saved files back
after reinstalling, copy them from Documents\Mono Brawl saved into the new game
folder.
