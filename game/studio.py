"""Scene Studio: make, voice, preview, choose and delete dialogue scenes."""

import array
import math
import os
import tempfile
import wave

import pygame

from . import config as C
from . import scenes, settings, text, voice
from .cutscene import DialogueScene
from .filepicker import FilePicker
from .menus import CREAM, DIM, GOLD, MainMenu, Scene, backdrop

COUNTDOWN = 3 * 40  # frames: 3, 2, 1
CONFIRM_FRAMES = 3 * C.FPS
PANEL = (66, 46, 88)
SELECTED = (120, 70, 120)


class Button:
    def __init__(self, rect, label, action):
        self.rect = pygame.Rect(rect)
        self.label = label  # text, or a function returning text
        self.action = action


class ButtonScreen(Scene):
    """Rows of buttons driven by arrows/WASD + Enter, or the mouse."""

    def __init__(self, app):
        super().__init__(app)
        self.rows = []
        self.row = self.column = 0
        self.confirming = None  # (key, frames left) for delete buttons

    def selected(self):
        self.row = min(self.row, len(self.rows) - 1)
        return self.rows[self.row][min(self.column, len(self.rows[self.row]) - 1)]

    def press(self, button):
        self.app.audio.sfx("menu")
        button.action()

    def confirmed(self, key):
        """True on the second press of the same delete button."""
        if self.confirming and self.confirming[0] == key:
            self.confirming = None
            return True
        self.confirming = (key, CONFIRM_FRAMES)
        return False

    def is_confirming(self, key):
        return bool(self.confirming) and self.confirming[0] == key

    def update(self):
        if self.confirming:
            key, frames = self.confirming
            self.confirming = (key, frames - 1) if frames > 1 else None

    def back(self):
        raise NotImplementedError

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.back()
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.row = (self.row - 1) % len(self.rows)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.row = (self.row + 1) % len(self.rows)
            elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                step = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
                count = len(self.rows[self.row])
                self.column = (min(self.column, count - 1) + step) % count
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.press(self.selected())
        elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            pos = self.app.to_canvas(event.pos)
            for r, row in enumerate(self.rows):
                for c, button in enumerate(row):
                    if button.rect.collidepoint(pos):
                        self.row, self.column = r, c
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                            self.press(button)
                        return

    def draw_buttons(self, surface, size=22):
        current = self.selected()
        for row in self.rows:
            for button in row:
                active = button is current
                pygame.draw.rect(surface, SELECTED if active else PANEL, button.rect,
                                 border_radius=4)
                label = button.label() if callable(button.label) else button.label
                text.draw(surface, label, button.rect.center, size, GOLD if active else CREAM)


class StudioMenu(Scene):
    """STUDIO: the Scenes tab (dialogue before the Dojo) and the Actions tab
    (voice lines for move pop-ups)."""

    def __init__(self, app):
        super().__init__(app)
        from .menus import Item, MenuPage
        self.page = MenuPage(app, "STUDIO", [
            Item("SCENES", lambda: app.go(SceneList(app))),
            Item("ACTIONS", lambda: app.go(CalloutEditor(app))),
        ], lambda: app.go(MainMenu(app)),
            hint="Scenes: dialogue before the Dojo.  Actions: lines for move pop-ups.")

    def handle(self, event):
        self.page.handle(event)

    def update(self):
        self.page.update()

    def draw(self, surface):
        self.page.draw(surface)


class SceneList(ButtonScreen):
    PAGE = 6

    def __init__(self, app, select=None):
        super().__init__(app)
        self.scenes = app.scenes.all()
        ids = [s.id for s in self.scenes]
        self.page = ids.index(select) // self.PAGE if select in ids else 0
        self.build()
        if select in ids:
            self.row = ids.index(select) % self.PAGE

    @property
    def pages(self):
        return max(1, math.ceil(len(self.scenes) / self.PAGE))

    def label(self, scene):
        voiced = sum(scene.clip(s) is not None for s in (0, 1))
        mark = "  -  PLAYS BEFORE DOJO" if scene.id == self.app.options["practice_scene"] else ""
        return f"{scene.name}   ({voiced}/2 lines){mark}"

    def build(self):
        shown = self.scenes[self.page * self.PAGE:(self.page + 1) * self.PAGE]
        self.rows = [[Button((80, 66 + i * 30, 480, 26), lambda s=s: self.label(s),
                             lambda s=s: self.edit(s))] for i, s in enumerate(shown)]
        if self.pages > 1:
            self.rows.append([Button((200, 250, 116, 24), "< Page", lambda: self.turn(-1)),
                              Button((324, 250, 116, 24), "Page >", lambda: self.turn(1))])
        self.rows.append([Button((80, 280, 236, 24), "+ New scene", self.new),
                          Button((324, 280, 236, 24), "Actions  >", self.callouts)])
        self.rows.append([Button((200, 308, 240, 24), "Back", self.back)])

    def turn(self, step):
        self.page = (self.page + step) % self.pages
        self.build()
        self.row = next(i for i, row in enumerate(self.rows) if len(row) == 2)

    def edit(self, scene):
        self.app.go(SceneEditor(self.app, scene))

    def new(self):
        try:
            scene = self.app.scenes.create()
        except OSError:
            self.app.toast("Could not create a scene")
            return
        self.edit(scene)

    def callouts(self):
        self.app.go(CalloutEditor(self.app))

    def back(self):
        self.app.go(StudioMenu(self.app))

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, "STUDIO  >  SCENES", (C.WIDTH // 2, 32), 46, GOLD)
        self.draw_buttons(surface)
        if not self.scenes:
            text.draw(surface, "No scenes yet.", (C.WIDTH // 2, 150), 26, DIM)
        page = f"Page {self.page + 1} of {self.pages}.  " if self.pages > 1 else ""
        text.draw(surface, page + "Pick a scene to edit it.", (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)


class RecordingScreen(ButtonScreen):
    """Two columns of Record / Import / Play / Delete, one per voice slot.
    Subclasses say what the slots are and where their clips live."""

    LIMIT = C.MAX_LINE_SECONDS
    TOP = 108  # first button row

    def __init__(self, app, opener=None):
        super().__init__(app)
        self.opener = opener        # replaces the microphone in tests
        self.picker = FilePicker(app)
        self.lengths = [None, None]
        self.countdown = 0
        self.recording = None       # slot being recorded
        self.recorder = None
        self.channel = None

    # ---- to be provided
    def slot_name(self, slot):
        raise NotImplementedError

    def clip(self, slot):
        raise NotImplementedError

    def store(self, slot, path):
        raise NotImplementedError

    def remove(self, slot):
        raise NotImplementedError

    # ---- shared
    def voice_rows(self):
        rows = []
        for i, (label, action) in enumerate((("Record", self.record), ("Import file", self.pick),
                                             ("Play", self.play), ("Edit clip", self.edit),
                                             ("Delete line", self.clear))):
            row = []
            for slot in (0, 1):
                name = label
                if action == self.clear:
                    name = lambda s=slot: "Press again to delete" \
                        if self.is_confirming(("line", s)) else "Delete line"
                row.append(Button((60 + slot * 290, self.TOP + i * 27, 230, 23), name,
                                  lambda a=action, s=slot: a(s)))
            rows.append(row)
        return rows

    def measure(self):
        for slot in (0, 1):
            path = self.clip(slot)
            try:
                self.lengths[slot] = scenes.clip_seconds(path) if path else None
            except scenes.SceneError:
                self.lengths[slot] = None

    @property
    def busy(self):
        return self.countdown or self.recorder

    def record(self, slot):
        self.stop_playing()
        if pygame.mixer.get_init():
            pygame.mixer.music.pause()  # keep the music out of the microphone
        self.recording, self.countdown = slot, COUNTDOWN

    def start_recording(self):
        try:
            self.recorder = voice.Recorder(self.opener, self.LIMIT)
        except scenes.SceneError as error:
            self.app.toast(str(error))
            self.end_recording()

    def finish_recording(self, trim=0.0):
        handle, path = tempfile.mkstemp(suffix=".wav", prefix="monobrawl_")
        os.close(handle)
        try:
            self.recorder.stop(path, trim)
            self.store(self.recording, path)
            self.app.toast(f"Saved {self.slot_name(self.recording)}")
        except scenes.SceneError as error:
            self.app.toast(str(error))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
            self.end_recording()
            self.measure()

    def end_recording(self):
        if self.recorder:
            self.recorder.cancel()
        self.recorder = None
        self.countdown = 0
        self.recording = None
        if pygame.mixer.get_init():
            pygame.mixer.music.unpause()

    def pick(self, slot):
        def chosen(paths):
            try:
                self.store(slot, paths[0])
                self.app.toast(f"Added {self.slot_name(slot)}")
            except scenes.SceneError as error:
                self.app.toast(str(error))
            self.measure()
        self.stop_playing()
        self.picker.open(f"Choose {self.slot_name(slot)} (under {self.LIMIT:g} seconds)", chosen)

    def play(self, slot):
        self.stop_playing()
        path = self.clip(slot)
        if not path:
            self.app.toast("Nothing recorded yet")
        elif pygame.mixer.get_init():
            try:
                sound = pygame.mixer.Sound(path)
                sound.set_volume(self.app.options["sfx_volume"] / 10)
                self.channel = sound.play()
            except (pygame.error, OSError):
                self.app.toast("That clip could not be played")

    def stop_playing(self):
        if self.channel:
            self.channel.stop()
            self.channel = None

    def reopen(self):
        """A fresh copy of this screen, to come back to after editing."""
        raise NotImplementedError

    def edit(self, slot):
        path = self.clip(slot)
        if not path:
            self.app.toast("Nothing recorded yet")
            return
        if not pygame.mixer.get_init():
            self.app.toast("Editing needs a sound device")
            return
        self.stop_playing()
        row, column = self.row, self.column

        def done():
            screen = self.reopen()
            screen.row, screen.column = row, column
            self.app.go(screen)
        try:
            editor = ClipEditor(self.app, self.slot_name(slot), path,
                                lambda new: self.store(slot, new), done)
        except (pygame.error, OSError):
            self.app.toast("That clip could not be opened")
            return
        self.app.go(editor)

    def clear(self, slot):
        if not self.clip(slot):
            self.app.toast("Nothing recorded yet")
        elif self.confirmed(("line", slot)):
            self.stop_playing()
            self.remove(slot)
            self.measure()

    def handle(self, event):
        if self.picker.busy:
            return
        key = event.key if event.type == pygame.KEYDOWN else None
        click = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
        if self.busy:
            if key == pygame.K_ESCAPE:
                self.end_recording()
                self.app.toast("Recording cancelled")
            elif self.recorder and (click or key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                                                    pygame.K_SPACE)):
                self.finish_recording(trim=0.12)
        else:
            super().handle(event)

    def update(self):
        super().update()
        self.picker.update()
        if self.countdown:
            self.countdown -= 1
            if not self.countdown:
                self.start_recording()
        elif self.recorder and self.recorder.full:
            self.finish_recording()

    def close(self):
        self.stop_playing()
        self.picker.close()
        if self.busy:
            self.end_recording()

    def draw_slots(self, surface, title, hint):
        backdrop(surface)
        text.draw(surface, title, (C.WIDTH // 2, 30), 42, GOLD)
        for slot in (0, 1):
            x = 175 + slot * 290
            pygame.draw.rect(surface, (168, 108, 120), (x - 115, 54, 230, 46), border_radius=6)
            length = self.lengths[slot]
            status = "nothing yet" if length is None else f"line: {length:.1f} seconds"
            text.draw(surface, self.slot_name(slot), (x, 67), 26)
            text.draw(surface, status, (x, 88), 20)
        self.draw_buttons(surface)
        if self.picker.busy:
            hint = "Choose a file in the file window..."
        text.draw(surface, hint, (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)
        if self.busy:
            self.draw_recording(surface)

    def draw_recording(self, surface):
        shade = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
        shade.fill((20, 10, 30, 225))
        surface.blit(shade, (0, 0))
        middle = C.WIDTH // 2
        text.draw(surface, self.slot_name(self.recording), (middle, 70), 46, GOLD)
        if self.countdown:
            text.draw(surface, "Get ready", (middle, 130), 30)
            text.draw(surface, str(math.ceil(self.countdown / 40)), (middle, 200), 110, GOLD)
            text.draw(surface, "Esc cancels", (middle, 310), 22, DIM)
            return
        seconds = self.recorder.seconds
        pygame.draw.circle(surface, (232, 66, 62), (middle - 92, 132), 10)
        text.draw(surface, "RECORDING", (middle + 12, 132), 40)
        text.draw(surface, f"{seconds:.1f} / {self.LIMIT:g} s", (middle, 180), 34)
        for y, fraction, color in ((210, seconds / self.recorder.LIMIT, (96, 214, 255)),
                                   (234, self.recorder.level, (86, 204, 96))):
            pygame.draw.rect(surface, PANEL, (middle - 160, y, 320, 14))
            pygame.draw.rect(surface, color, (middle - 160, y, round(320 * min(1, fraction)), 14))
        text.draw(surface, "time", (middle - 168, 217), 18, DIM, anchor="midright")
        text.draw(surface, "mic", (middle - 168, 241), 18, DIM, anchor="midright")
        text.draw(surface, "Enter or Space to finish.  Esc cancels and keeps the old line.",
                  (middle, 310), 22, DIM)


class SceneEditor(RecordingScreen):
    def __init__(self, app, scene, opener=None):
        super().__init__(app, opener)
        self.scene = scene
        self.typing = None          # the new name while renaming
        self.measure()
        self.build()

    def slot_name(self, slot):
        return f"{C.NAMES[slot]}'S LINE"

    def clip(self, slot):
        return self.scene.clip(slot)

    def store(self, slot, path):
        self.scene.set_clip(slot, path)

    def remove(self, slot):
        self.scene.clear_clip(slot)

    def reopen(self):
        return SceneEditor(self.app, self.scene, self.opener)

    def build(self):
        chosen = lambda: "Plays before Dojo: " + \
            ("YES" if self.app.options["practice_scene"] == self.scene.id else "NO")
        delete = lambda: "Press again to delete" if self.is_confirming("scene") else "Delete scene"
        self.rows = self.voice_rows() + [
            [Button((60, 251, 230, 23), "Preview scene", self.preview),
             Button((350, 251, 230, 23), chosen, self.choose)],
            [Button((60, 278, 230, 23), "Rename", self.rename),
             Button((350, 278, 230, 23), delete, self.delete)],
            [Button((205, 310, 230, 23), "Back", self.back)],
        ]

    def preview(self):
        def done():
            editor = SceneEditor(self.app, self.scene, self.opener)
            editor.row, editor.column = self.row, self.column
            self.app.go(editor)
        self.app.go(DialogueScene(self.app, self.scene, done))

    def choose(self):
        options = self.app.options
        options["practice_scene"] = "" if options["practice_scene"] == self.scene.id \
            else self.scene.id
        settings.save(options)

    def rename(self):
        self.typing = self.scene.name

    def delete(self):
        if self.confirmed("scene"):
            self.stop_playing()
            self.app.scenes.delete(self.scene)
            if self.app.options["practice_scene"] == self.scene.id:
                self.app.options["practice_scene"] = ""
                settings.save(self.app.options)
            self.app.go(SceneList(self.app))

    def back(self):
        self.app.go(SceneList(self.app, self.scene.id))

    def handle(self, event):
        if self.typing is None or self.busy or self.picker.busy:
            super().handle(event)
            return
        key = event.key if event.type == pygame.KEYDOWN else None
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.scene.rename(self.typing)
            self.typing = None
        elif key == pygame.K_ESCAPE:
            self.typing = None
        elif key == pygame.K_BACKSPACE:
            self.typing = self.typing[:-1]
        elif key is not None and event.unicode and event.unicode.isprintable():
            self.typing = (self.typing + event.unicode)[:scenes.MAX_NAME]

    def draw(self, surface):
        if self.typing is None:
            self.draw_slots(surface, self.scene.name,
                            f"One line each, under {C.MAX_LINE_SECONDS:g} seconds. "
                            "Black speaks first.")
        else:
            self.draw_slots(surface, self.typing + "_",
                            "Type a name, then press Enter. Esc cancels.")


class CalloutEditor(RecordingScreen):
    """Voice lines said when a move's name pops up during a fight."""

    LIMIT = C.MAX_CALLOUT_SECONDS
    KEYS = tuple(scenes.CALLOUTS)

    def __init__(self, app, opener=None):
        super().__init__(app, opener)
        self.measure()
        self.rows = self.voice_rows() + [[Button((205, 262, 230, 23), "Back", self.back)]]

    def slot_name(self, slot):
        return scenes.CALLOUTS[self.KEYS[slot]]

    def clip(self, slot):
        return scenes.callout_path(self.KEYS[slot])

    def store(self, slot, path):
        scenes.set_callout(self.KEYS[slot], path)

    def remove(self, slot):
        scenes.clear_callout(self.KEYS[slot])

    def reopen(self):
        return CalloutEditor(self.app, self.opener)

    def back(self):
        self.app.go(StudioMenu(self.app))

    def draw(self, surface):
        self.draw_slots(surface, "STUDIO  >  ACTIONS",
                        f"Said when the pop-up appears. Under {self.LIMIT:g} seconds each.")
        text.draw(surface, "A gravity hit: leap from a platform and strike someone lower.",
                  (C.WIDTH // 2, 300), 20, CREAM)


class ClipEditor(ButtonScreen):
    """Trim the start and end of a recorded line and set its volume.

    Drag the green (start) or red (end) marker on the waveform, or use the
    buttons. Saving writes a WAV in place of the old clip."""

    WAVE = pygame.Rect(40, 62, 560, 118)
    VOLUMES = (25, 50, 75, 100, 125, 150, 200, 250, 300)
    NUDGE = 0.02  # seconds per button press

    def __init__(self, app, title, path, save, done):
        super().__init__(app)
        self.title, self.save_to, self.done = title, save, done
        self.rate, _, channels = pygame.mixer.get_init()
        raw = array.array("h", pygame.mixer.Sound(path).get_raw())
        if channels > 1:  # one channel is enough for a voice
            mixed = array.array("h", bytes(2 * (len(raw) // channels)))
            for c in range(channels):
                part = raw[c::channels]
                for i in range(len(mixed)):
                    mixed[i] += part[i] // channels
            raw = mixed
        self.samples = raw
        self.start, self.end = 0, len(raw)
        self.volume = 100
        self.dragging = None
        self.channel = None
        self.played_at = None
        self.columns = self.waveform()
        self.build()

    def waveform(self):
        width = self.WAVE.w
        step = max(1, len(self.samples) // width)
        loudest = max(1, max(map(abs, self.samples), default=1))
        return [max(map(abs, self.samples[i * step:(i + 1) * step:8]), default=0) / loudest
                for i in range(width)]

    def build(self):
        def nudge(which, step):
            return lambda: self.move(which, step * int(self.NUDGE * self.rate))
        volume = lambda: f"Volume: < {self.volume}% >"
        leave = lambda: "Press again to discard" if self.is_confirming("leave") else "Back"
        self.rows = [
            [Button((40, 214, 130, 23), "< Start", nudge("start", -1)),
             Button((176, 214, 130, 23), "Start >", nudge("start", 1)),
             Button((334, 214, 130, 23), "< End", nudge("end", -1)),
             Button((470, 214, 130, 23), "End >", nudge("end", 1))],
            [Button((40, 244, 180, 23), "Auto trim silence", self.auto_trim),
             Button((230, 244, 180, 23), volume, lambda: self.change_volume(1)),
             Button((420, 244, 180, 23), "Play", self.play)],
            [Button((40, 280, 180, 23), "Save", self.save),
             Button((230, 280, 180, 23), "Undo changes", self.undo),
             Button((420, 280, 180, 23), leave, self.back)],
        ]

    @property
    def changed(self):
        return (self.start, self.end, self.volume) != (0, len(self.samples), 100)

    def move(self, which, frames):
        shortest = int(0.1 * self.rate)
        if which == "start":
            self.start = max(0, min(self.end - shortest, self.start + frames))
        else:
            self.end = min(len(self.samples), max(self.start + shortest, self.end + frames))

    def auto_trim(self):
        self.start, self.end = voice.silence_bounds(self.samples, self.rate)

    def change_volume(self, step):
        index = self.VOLUMES.index(self.volume)
        self.volume = self.VOLUMES[(index + step) % len(self.VOLUMES)]

    def undo(self):
        self.start, self.end, self.volume = 0, len(self.samples), 100

    def edited(self):
        """The kept part at the chosen volume."""
        part = self.samples[self.start:self.end]
        if self.volume == 100:
            return part
        gain = self.volume / 100
        return array.array("h", (max(-32768, min(32767, int(v * gain))) for v in part))

    def play(self):
        self.stop()
        channels = pygame.mixer.get_init()[2]
        part = self.edited()
        out = array.array("h", bytes(2 * len(part) * channels))
        for c in range(channels):
            out[c::channels] = part
        self.channel = pygame.mixer.Sound(buffer=out.tobytes()).play()
        self.played_at = pygame.time.get_ticks()

    def stop(self):
        if self.channel:
            self.channel.stop()
        self.channel = self.played_at = None

    def save(self):
        self.stop()
        handle, path = tempfile.mkstemp(suffix=".wav", prefix="monobrawl_")
        os.close(handle)
        try:
            with wave.open(path, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(self.rate)
                out.writeframes(self.edited().tobytes())
            self.save_to(path)
        except (OSError, wave.Error, scenes.SceneError) as error:
            self.app.toast(str(error) if isinstance(error, scenes.SceneError)
                           else "The clip could not be saved")
            return
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        self.app.toast("Clip saved")
        self.done()

    def back(self):
        if not self.changed or self.confirmed("leave"):
            self.done()

    def close(self):
        self.stop()

    def x_for(self, frame):
        return self.WAVE.x + self.WAVE.w * frame / max(1, len(self.samples))

    def frame_for(self, x):
        share = (x - self.WAVE.x) / self.WAVE.w
        return int(max(0.0, min(1.0, share)) * len(self.samples))

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            x, y = self.app.to_canvas(event.pos)
            if self.WAVE.inflate(0, 20).collidepoint(x, y):
                # Grab whichever marker is nearer.
                near_start = abs(x - self.x_for(self.start)) <= abs(x - self.x_for(self.end))
                self.dragging = "start" if near_start else "end"
                self.drag_to(x)
                return
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = None
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self.drag_to(self.app.to_canvas(event.pos)[0])
            return
        elif event.type == pygame.KEYDOWN and self.selected().label is not None \
                and event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d) \
                and self.row == 1 and self.column == 1:
            self.change_volume(-1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1)
            return
        super().handle(event)

    def drag_to(self, x):
        target = self.frame_for(x)
        if self.dragging == "start":
            self.move("start", target - self.start)
        else:
            self.move("end", target - self.end)

    def update(self):
        super().update()
        if self.channel and not self.channel.get_busy():
            self.stop()

    def draw(self, surface):
        backdrop(surface)
        text.draw(surface, f"EDIT: {self.title}", (C.WIDTH // 2, 28), 36, GOLD)
        box = self.WAVE
        pygame.draw.rect(surface, (30, 16, 32), box.inflate(6, 6))
        pygame.draw.rect(surface, PANEL, box)
        middle = box.centery
        kept = range(int(self.x_for(self.start)), int(self.x_for(self.end)) + 1)
        gain = self.volume / 100
        for i, level in enumerate(self.columns):
            x = box.x + i
            height = min(box.h // 2 - 2, int(level * gain * (box.h // 2 - 4)))
            color = (96, 214, 255) if x in kept else (90, 80, 110)
            pygame.draw.line(surface, color, (x, middle - height), (x, middle + height))
        for frame, color in ((self.start, (86, 204, 96)), (self.end, (232, 66, 62))):
            x = round(self.x_for(frame))
            pygame.draw.line(surface, color, (x, box.top - 4), (x, box.bottom + 4), 3)
        if self.played_at is not None:
            seconds = (pygame.time.get_ticks() - self.played_at) / 1000
            x = round(self.x_for(self.start + seconds * self.rate))
            if x <= self.x_for(self.end):
                pygame.draw.line(surface, (255, 255, 255), (x, box.top), (x, box.bottom), 2)
        rate = self.rate
        text.draw(surface, f"Start {self.start / rate:.2f}s    End {self.end / rate:.2f}s    "
                  f"Length {(self.end - self.start) / rate:.2f}s",
                  (C.WIDTH // 2, 196), 22, CREAM)
        self.draw_buttons(surface, size=20)
        text.draw(surface, "Drag the green (start) and red (end) markers. "
                  "Volume: Left/Right.", (C.WIDTH // 2, C.HEIGHT - 12), 18, DIM)
