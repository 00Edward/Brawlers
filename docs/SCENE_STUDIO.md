# Studio

[Back to the README](../README.md)

The Studio is where you voice the game. Open **STUDIO** on the main menu; it
has two tabs:

- **SCENES:** the dialogue scenes that play before the Dojo.
- **ACTIONS:** the callout lines spoken when a move's name pops up mid-fight.

## Dialogue scenes

![A dialogue scene](images/dialogue.png)

Before a Dojo fight, a close-up shows both fighters from the chest up, split
by a lightning bolt. Black says their line, then White. The speaker bobs with
their voice and the listener's side dims. Press **Enter**, **Esc** or click to
skip.

Each scene holds **one line per fighter, under 8 seconds each**. A fighter
without a line still gets a short silent moment.

### Making a scene

![The scene editor](images/scene_studio.png)

1. In **STUDIO > SCENES**, choose **+ New scene** (or pick an existing scene to edit it).
2. Under **BLACK** or **WHITE**:
   - **Record**: a 3-2-1 countdown, then speak. Press **Enter**, **Space** or
     click to finish. Recording also stops by itself just under the limit.
     **Esc** cancels and keeps the old line.
   - **Import file**: choose a WAV, MP3, OGG or FLAC file.
   - **Play**: listen to the line.
   - **Edit clip**: open the [clip editor](#the-clip-editor).
   - **Delete line**: press twice to confirm.
3. **Preview scene** plays the whole scene.
4. **Plays before Dojo: YES** makes this the scene shown before the Dojo.
   Only one scene can be chosen; set it to NO everywhere to start the Dojo
   straight away.
5. **Rename** (type, then Enter) and **Delete scene** (press twice).

The list shows how many lines each scene has and which one plays before the Dojo.

## Actions (callout voices)

Open **STUDIO > ACTIONS**. Each pop-up can have one recorded
line, **under 4 seconds**:

| Pop-up | When it appears |
|---|---|
| GRAVITY PUNCH | A jumping punch from a platform hits someone lower down |
| GRAVITY KICK | A flying kick from a platform hits someone lower down |

The controls are the same as for scene lines: Record, Import file, Play, Edit
clip and Delete line. Lines are loaded when a fight starts, so they play the
instant the pop-up appears.

## The clip editor

**Edit clip** under any line opens the waveform of that recording.

- **Trim:** drag the **green** marker (start) and the **red** marker (end), or
  nudge them 0.02 seconds at a time with **< Start**, **Start >**, **< End** and
  **End >**. The kept part is shown in blue.
- **Auto trim silence** cuts the quiet parts at the start and end.
- **Volume:** 25% to 300%. Select it and press Left or Right.
- **Play** previews only the kept part, with a moving white playhead.
- **Save** replaces the clip. MP3, OGG and FLAC files are saved as WAV.
- **Undo changes** resets the markers and volume. **Back** asks for a second
  press if there are unsaved changes.

## Tips for recording

- New recordings are trimmed automatically so the voice starts the moment the
  line plays. Older clips skip their leading silence when played.
- The music pauses while you record so it does not get picked up.
- The microphone is only open while the RECORDING screen is showing.
- If recording says **Nothing was heard**, open Windows Settings > Privacy &
  security > Microphone and turn on **Let desktop apps access your microphone**.
- Voices play at the **Gameplay volume**. During a dialogue scene the music is
  turned down.

## Where the files are

| Folder | Holds |
|---|---|
| `scenes/scene_1/`, `scenes/scene_2/`, ... | `scene.json` (the name and lines) plus `black.wav` / `white.wav` (or .mp3, .ogg, .flac) |
| `callouts/` | `gravity_punch.wav`, `gravity_kick.wav` |

These folders are **not uploaded to GitHub** (see `.gitignore`), so your voice
stays on your PC. To share scenes with a friend, copy the folders into their
game folder. A scene's `scene.json` looks like this:

```json
{
  "version": 1,
  "name": "Scene 1",
  "lines": [
    {"speaker": 0, "audio": "black.wav"},
    {"speaker": 1, "audio": "white.wav"}
  ]
}
```

`speaker` 0 is Black and 1 is White; lines play in the order listed.
