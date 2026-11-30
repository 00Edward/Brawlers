# Mono Brawl

A pixel-art platform fighting game for Windows. A black fighter and a white
fighter brawl across stationary platforms with punches, kicks, combos, sweeps,
dashes and leaping air attacks. Train against a dummy in the Dojo, or fight
friends over your home network (LAN): up to four at once, with spectators.

![A roundhouse kick landing in the Dojo](docs/images/roundhouse.png)

## Contents

- [Quick start](#quick-start)
- [Controls](#controls)
- [Game modes](#game-modes)
- [Documentation](#documentation)
- [Troubleshooting](#troubleshooting)
- [Project facts](#project-facts)

## Quick start

You need a Windows PC with a keyboard.

### The easy way: the installer

1. Download **[MonoBrawlSetup.bat](https://github.com/00Edward/Brawlers/raw/main/installer/MonoBrawlSetup.bat)**
   (right-click the link, **Save link as...**).
2. Double-click it. If Windows shows "Windows protected your PC", click **More
   info**, then **Run anyway** (it is a plain script you can open in Notepad).
3. In the **Mono Brawl Setup** window, choose a folder (or keep the one shown),
   leave **Put a Mono Brawl shortcut on the desktop** ticked, and click
   **Install**.

The window shows each step as it happens, with a progress bar and a list of what
is downloading:

- **Python**: downloaded from python.org and installed just for you, only if
  this PC does not already have Python 3.10 or newer. No administrator rights
  are needed.
- **The game**: from this repository. If Git is installed it is cloned, so
  **UPDATE** in the game works; otherwise the ZIP is downloaded.
- **pygame-ce**: the one library the game needs.
- **The desktop shortcut.**

Then click **Play now**. Running the installer again on the same folder updates
the game and keeps your settings, music and recordings.

**Uninstalling:** choose **Settings > UNINSTALL** in the game (press it twice),
or double-click `installer\MonoBrawlUninstall.bat` in the game folder. A window
like the installer's sends the game folder and its desktop shortcut to the
Recycle Bin, so you can restore them. By default it first copies your music,
voice recordings and settings to **Documents\Mono Brawl saved**. Python is left
installed; pygame-ce is removed only if you tick the box.

### The manual way

This takes about five minutes the first time.

### 1. Install Python

Download Python 3 from [python.org/downloads](https://www.python.org/downloads/)
and run the installer. On its first screen, tick **Add python.exe to PATH**,
then click **Install Now**.

To check that it worked, open **PowerShell** (press the Windows key, type
PowerShell, press Enter) and run:

```powershell
python --version
```

It should print a version such as `Python 3.14.3`. If it says the command is not
found, close PowerShell, open a new one and try again.

### 2. Get the game

**Option A, with Git:** in PowerShell, go to the folder where you want the game
and run:

```powershell
git clone https://github.com/00Edward/Brawlers.git
```

This makes a folder called `Brawlers`.

**Option B, without Git:** on the [repository page](https://github.com/00Edward/Brawlers)
click **Code**, then **Download ZIP**. Right-click the downloaded file, choose
**Extract All**, and open the extracted `Brawlers-main` folder.

### 3. Install the one dependency

In PowerShell, go into the game folder (the one that contains `main.py` and
`requirements.txt`) and install it:

```powershell
cd Brawlers
```

```powershell
pip install -r requirements.txt
```

(For the ZIP download, use `cd Brawlers-main` instead, from the folder you
extracted it into.)

### 4. Play

From the same folder:

```powershell
python main.py
```

The game opens full screen. To get a **Mono Brawl** icon on your desktop that
starts the game with a double-click, run this once from the same folder:

```powershell
python tools/make_shortcut.py
```

If you later move the game folder, run that command again to fix the shortcut.

### First things to try

1. Choose **DOJO**, pick a stage, and fight the dummy, which stands still and
   comes back after every knockout.
2. Try the combo **P, P, K** (punch, punch, kick). The last hit becomes a
   roundhouse.
3. Hold **Left Shift** and **D** to sprint, then press and *hold* **K** for a
   flying kick.

## Controls

All keys can be changed in **Settings > Controls**.

| Action | Key |
|---|---|
| Move left / right | A / D |
| Jump | Space |
| Up: high guard (hold) | W |
| Duck (hold) | S |
| Drop down through a platform | Double-tap S |
| Sprint (hold) | Left Shift + A or D |
| Dash | Double-tap A or D |
| Punch | P |
| Kick | K |
| Block (hold, on the ground); tap just in time to parry | Left Alt |
| Push (shove) | J |
| Grab (hold to keep holding) | I |
| Uppercut | Hold W, press P |
| Sweep | Hold S, press K |
| Dive bomb (in the air) | Hold S, press P or K |
| Jumping punch / flying kick | While sprinting, press and hold P / K |
| Dive during a leap | S |
| Break free of a grab | Press J again and again |
| Throw (while grabbing) | P or K |

| Anywhere in the game | Key |
|---|---|
| In-game menu (Resume, Settings, Leave match) | Esc |
| Full screen on/off | F11 |
| Mute / unmute music (remembered) | F6, or the mute button at the top left |
| Previous / next music track | F7 / F8 (F5 also skips), or the buttons at the top left |
| Reshuffle the music / repeat all, one, off | F9 / F10, or the buttons at the top left |
| Quit immediately | Ctrl + Shift + Q |

Menus work with the arrow keys or W/S plus Enter, or with the mouse (the wheel
turns long lists). Menu pages open on the main menu screen: going deeper spins
the choices in like a slot machine, and going back slides them left. Short
settings drop down in place; long lists run like a waterfall, the chosen line at
the top. The small colour wheel in each fighter box opens that fighter's colour.

The full move list, with damage numbers, is in
[docs/HOW_TO_PLAY.md](docs/HOW_TO_PLAY.md).

## Game modes

| Mode | What it is |
|---|---|
| **Stages** | **Rooftops** and **Courtyard** are walled in. On **Island** you can be knocked into the sea for a RING OUT. |
| **Dojo** | You against a dummy that stands still and respawns after a knockout. No timer, no rounds. A short voiced dialogue scene plays first (you can skip it). |
| **LAN > Join** | Join a room on your home network. The list shows each room's mode, players and stage. |
| **LAN > Host > Spar** | Host a free fight: no rounds, knockouts counted, optional dummies. 2 to 4 fighters, the rest spectate. |
| **LAN > Host > Match** | Host a match with rounds and a winner; the winner stays on for the next one. |
| **Studio > Scenes / Actions** | Record or import voice lines for the dialogue scenes (Scenes) and the move pop-ups (Actions), and edit them. |
| **Settings** | In categories: Display, Audio, Match Rules, Controls and Fighter Colour (pick, type a hex code or set red/green/blue). Also available mid-fight from the Esc menu. |
| **Update** | Pulls the latest version from GitHub and offers to restart. Copies downloaded as a ZIP get a link to download it again. |

A two-players-on-one-keyboard mode exists but is switched off for now; see
[docs/CUSTOMIZING.md](docs/CUSTOMIZING.md#local-two-player).

### Playing a friend over LAN (short version)

1. Every PC installs the game as above. Everyone must have the **same version**:
   choose **UPDATE** on the main menu first. A room turns away anyone on a
   different version.
2. One player picks **LAN > HOST**, then **SPAR** or **MATCH**, sets the stage,
   fighters per match and room size, and waits. The screen shows that PC's IP
   address.
3. Everyone else picks **LAN > JOIN** and chooses the room from the list, or
   types the host's IP address and presses Enter.
4. The host chooses **START**. Extra people watch as spectators and take turns.
5. If Windows Firewall asks, click **Allow** for **private networks** on every PC.

Step-by-step help and fixes for connection problems are in
[docs/LAN.md](docs/LAN.md).

![GRAVITY KICK! from the top platform](docs/images/gravity_kick.png)

## Documentation

| Page | Covers |
|---|---|
| [How to play](docs/HOW_TO_PLAY.md) | Every move, damage numbers, combos, the screen meters, rounds and winning |
| [LAN play](docs/LAN.md) | Hosting and joining rooms, Spar and Match, spectators and turns, firewall, troubleshooting |
| [Studio](docs/SCENE_STUDIO.md) | Dialogue scenes, callout voice lines, recording, the clip editor, where files are kept |
| [Customizing](docs/CUSTOMIZING.md) | Your own music, backdrop photos, settings, key bindings |
| [Development](docs/DEVELOPMENT.md) | How the code is organised, running the tests, changing the rules |

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Reinstall Python and tick **Add python.exe to PATH**, then open a new PowerShell. `py main.py` often works too. |
| `pip` says it cannot find `requirements.txt` | You are in the wrong folder. Run `dir` and `cd` into the folder that lists `main.py`. Or install directly: `pip install pygame-ce` |
| `No module named pygame` | Run `pip install -r requirements.txt` again, using the same Python that runs the game. |
| The game is stuck full screen or frozen | Press **Ctrl + Shift + Q** to quit, or **F11** to switch to a window. |
| Some key presses go missing | Some keyboards cannot register many keys at once. Rebind keys in **Settings > Controls**. |
| No music | The game ships without music. Add your own; see [Customizing](docs/CUSTOMIZING.md#your-music). |
| Recording says "Nothing was heard" | Windows Settings > Privacy & security > Microphone: turn on access for desktop apps. |
| How do I uninstall? | **Settings > UNINSTALL** (press twice), or run `installer\MonoBrawlUninstall.bat`. See [Quick start](#the-easy-way-the-installer). |
| Something else went wrong | Look in `game.log` in the game folder; the error is written there. |

## Project facts

- Written in Python with [pygame-ce](https://pyga.me/); the only dependency.
- Built and tested on Windows 11 with Python 3.14. The desktop shortcut tool and
  folder buttons are Windows-only.
- The fighters, drawn stages and sound effects are generated by the code. The
  photos in `backdrops/` were supplied as free to use.
- Music and voice recordings are not included in this repository. Each player
  adds their own, and they stay on that PC (see `.gitignore`).
- Run the tests with `python -m unittest discover -s tests`.
