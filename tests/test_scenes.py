"""Dialogue scenes: the library, the recorder, the close-up screen and the studio.

The microphone is always replaced by a fake here; these tests never record.
"""

import array
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
import wave
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C, cutscene, fight, loading, menus, scenes, settings, studio, voice  # noqa: E402
from game.app import App  # noqa: E402


def tone(seconds, loud=12000, silence=0.0):
    count = int(voice.RATE * seconds)
    quiet = bytes(2 * int(voice.RATE * silence))
    return quiet + array.array("h", (int(loud * math.sin(i / 12))
                                     for i in range(count))).tobytes()


def wav(path, seconds, silence=0.0):
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(voice.RATE)
        out.writeframes(tone(seconds, silence=silence))
    return path


class FakeMic:
    """Delivers a tone as soon as it is opened."""

    def __init__(self, seconds=2.0, loud=12000, silence=0.0):
        self.data = tone(seconds, loud, silence)
        self.closed = False

    def __call__(self, callback):
        for start in range(0, len(self.data), 2048):
            callback(self.data[start:start + 2048])
        return self

    def close(self):
        self.closed = True


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp, ignore_errors=True)
        for patch in (mock.patch.object(settings, "save", lambda *a, **k: None),
                      mock.patch.object(C, "SCENES_DIR", os.path.join(self.temp, "scenes")),
                      mock.patch.object(C, "CALLOUTS_DIR", os.path.join(self.temp, "callouts"))):
            patch.start()
            self.addCleanup(patch.stop)
        options = settings.defaults()
        options["fullscreen"] = False
        self.app = App(options)

    def key(self, code, unicode=""):
        self.app.handle(pygame.event.Event(pygame.KEYDOWN, key=code, unicode=unicode,
                                           mod=0, scancode=0))

    def clip(self, seconds, name="clip.wav", silence=0.0):
        return wav(os.path.join(self.temp, name), seconds, silence)


class LibraryTests(Base):
    def test_first_run_has_one_selected_scene(self):
        found = self.app.scenes.all()
        self.assertEqual([s.id for s in found], [self.app.options["practice_scene"]])

    def test_lines_must_be_under_eight_seconds(self):
        scene = self.app.scenes.create()
        with self.assertRaisesRegex(scenes.SceneError, "under 8"):
            scene.set_clip(0, self.clip(8.2))
        self.assertIsNone(scene.clip(0))
        scene.set_clip(0, self.clip(7.8))
        self.assertTrue(scene.clip(0))

    def test_make_edit_reload_and_delete(self):
        library = self.app.scenes
        scene = library.create()
        scene.set_clip(1, self.clip(1))
        scene.set_clip(0, self.clip(1))
        scene.set_clip(0, self.clip(2))  # replaces
        scene.rename("  Rooftop trash talk  ")
        loaded = library.load(scene.id)
        self.assertEqual(loaded.name, "Rooftop trash talk")
        self.assertEqual([l["speaker"] for l in loaded.lines], [0, 1])
        loaded.clear_clip(0)
        self.assertEqual((library.load(scene.id).clip(0), loaded.clip(1) is not None), (None, True))
        library.delete(loaded)
        self.assertIsNone(library.load(scene.id))
        self.assertFalse(os.path.exists(scene.folder))

    def test_bad_files_are_rejected(self):
        scene = self.app.scenes.create()
        junk = os.path.join(self.temp, "junk.wav")
        with open(junk, "wb") as handle:
            handle.write(b"not audio")
        for path in (junk, os.path.join(self.temp, "missing.wav"), __file__):
            with self.assertRaises(scenes.SceneError):
                scene.set_clip(0, path)

    def test_a_scene_cannot_point_outside_its_folder(self):
        scene = self.app.scenes.create()
        with open(os.path.join(scene.folder, "scene.json"), "w") as handle:
            json.dump({"name": "x", "lines": [{"speaker": 0, "audio": "../../secret.wav"}]}, handle)
        self.assertEqual(self.app.scenes.load(scene.id).lines, [])
        self.assertIsNone(self.app.scenes.load(".."))


class RecorderTests(Base):
    def test_recording_is_capped_below_the_limit(self):
        mic = FakeMic(seconds=12)
        recorder = voice.Recorder(mic)
        self.assertTrue(recorder.full)
        path = os.path.join(self.temp, "take.wav")
        recorder.stop(path)
        self.assertTrue(mic.closed)
        self.assertLess(scenes.clip_seconds(path), C.MAX_LINE_SECONDS)
        self.app.scenes.create().set_clip(0, path)

    def test_recordings_start_right_where_the_voice_does(self):
        recorder = voice.Recorder(FakeMic(seconds=1.0, silence=0.7))
        path = os.path.join(self.temp, "take.wav")
        recorder.stop(path)
        self.assertAlmostEqual(scenes.clip_seconds(path), 1.0 + voice.PRE_ROLL, delta=0.02)

    def test_old_clips_with_silence_still_play_at_once(self):
        path = self.clip(1.0, silence=0.8)
        self.assertAlmostEqual(voice.load_trimmed(path).get_length(),
                               1.0 + voice.PRE_ROLL, delta=0.02)

    def test_callouts_are_loaded_once_and_trimmed(self):
        scenes.set_callout("gravity_kick", self.clip(1.0, silence=0.7))
        self.app.audio.preload_callouts()
        first = self.app.audio._callout_sound("gravity_kick")
        self.assertIs(self.app.audio._callout_sound("gravity_kick"), first)
        self.assertLess(first.get_length(), 1.1)
        scenes.set_callout("gravity_kick", self.clip(2.0, name="other.wav"))
        self.assertIsNot(self.app.audio._callout_sound("gravity_kick"), first)

    def test_silence_is_not_saved(self):
        recorder = voice.Recorder(FakeMic(loud=0))
        with self.assertRaisesRegex(scenes.SceneError, "Nothing was heard"):
            recorder.stop(os.path.join(self.temp, "take.wav"))


class CutsceneTests(Base):
    def finish_loading(self):
        """Practice shows the loading screen, then the fight."""
        self.assertIsInstance(self.app.scene, loading.LoadingScene)
        for _ in range(loading.LOADING_FRAMES):
            self.app.frame()
        self.assertIsInstance(self.app.scene, fight.PracticeFight)
    def go_to_practice(self):
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        next(i for i in menu.items.items if i.text() == "DOJO").action()
        self.key(pygame.K_RETURN)  # pick the stage

    def test_practice_shows_the_scene_then_starts(self):
        self.go_to_practice()
        scene = self.app.scene
        self.assertIsInstance(scene, cutscene.DialogueScene)
        for _ in range(scene.length):
            self.app.frame()
        self.finish_loading()

    def test_scene_can_be_skipped_but_not_instantly(self):
        self.go_to_practice()
        self.key(pygame.K_RETURN)
        self.assertIsInstance(self.app.scene, cutscene.DialogueScene)
        for _ in range(cutscene.SKIP_AFTER):
            self.app.frame()
        self.key(pygame.K_RETURN)
        self.finish_loading()

    def test_no_selected_scene_goes_straight_to_practice(self):
        self.app.options["practice_scene"] = ""
        self.go_to_practice()
        self.finish_loading()

    def test_lines_play_one_after_the_other(self):
        scene = self.app.scenes.create()
        scene.set_clip(0, self.clip(2))
        scene.set_clip(1, self.clip(3))
        screen = cutscene.DialogueScene(self.app, scene, lambda: None)
        (s1, e1, who1, sound1, levels), (s2, e2, who2, sound2, _) = screen.parts
        self.assertEqual((who1, who2, e1 - s1, e2 - s2), (0, 1, 2 * C.FPS, 3 * C.FPS))
        self.assertGreater(s2, e1)
        self.assertTrue(sound1 and sound2 and max(levels) == 1)
        self.app.go(screen)
        for _ in range(s1 + 30):
            self.app.frame()
        self.assertEqual(screen.current()[2], 0)


class StudioTests(Base):
    def editor(self, mic=None):
        scene = self.app.scenes.create()
        editor = studio.SceneEditor(self.app, scene, mic)
        self.app.go(editor)
        return editor

    def press(self, editor, row, column=0):
        editor.row, editor.column = row, column
        self.key(pygame.K_RETURN)

    def test_record_a_line_with_countdown(self):
        mic = FakeMic()
        editor = self.editor(mic)
        self.press(editor, 0, 1)  # Record, WHITE
        self.assertIsNone(editor.recorder)  # microphone not open yet
        for _ in range(studio.COUNTDOWN):
            self.app.frame()
        self.assertIsNotNone(editor.recorder)
        self.app.frame()
        self.key(pygame.K_RETURN)
        self.assertTrue(mic.closed)
        self.assertAlmostEqual(editor.lengths[1], 2 - 0.12, delta=0.05)
        self.assertIsNone(editor.lengths[0])

    def test_escape_cancels_and_keeps_the_old_line(self):
        editor = self.editor(FakeMic())
        editor.scene.set_clip(0, self.clip(3))
        editor.measure()
        self.press(editor, 0, 0)
        for _ in range(studio.COUNTDOWN):
            self.app.frame()
        self.key(pygame.K_ESCAPE)
        self.assertIs(self.app.scene, editor)
        self.assertAlmostEqual(scenes.clip_seconds(editor.scene.clip(0)), 3, delta=0.05)

    def test_missing_microphone_is_reported(self):
        def broken(callback):
            raise scenes.SceneError("No microphone was found")
        editor = self.editor(broken)
        self.press(editor, 0)
        for _ in range(studio.COUNTDOWN):
            self.app.frame()
        self.assertFalse(editor.busy)
        self.assertEqual(self.app.message[0], "No microphone was found")

    def test_rename_choose_preview_and_delete(self):
        editor = self.editor()
        scene_id = editor.scene.id
        self.press(editor, 6, 0)  # rename
        for _ in range(len(editor.typing)):
            self.key(pygame.K_BACKSPACE)
        for letter in "Wasd":  # menu keys are just letters while typing
            self.key(pygame.key.key_code(letter.lower()), letter)
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.scenes.load(scene_id).name, "Wasd")

        self.press(editor, 5, 1)  # use before Practice
        self.assertEqual(self.app.options["practice_scene"], scene_id)

        self.press(editor, 5, 0)  # preview, skip, back in the editor
        self.assertIsInstance(self.app.scene, cutscene.DialogueScene)
        for _ in range(cutscene.SKIP_AFTER):
            self.app.frame()
        self.key(pygame.K_ESCAPE)
        editor = self.app.scene
        self.assertIsInstance(editor, studio.SceneEditor)

        self.press(editor, 6, 1)  # delete needs two presses
        self.assertTrue(self.app.scenes.load(scene_id))
        self.key(pygame.K_RETURN)
        self.assertIsNone(self.app.scenes.load(scene_id))
        self.assertEqual(self.app.options["practice_scene"], "")
        self.assertIsInstance(self.app.scene, studio.SceneList)

    def test_list_pages_and_new_scene(self):
        for _ in range(8):
            self.app.scenes.create()
        listing = studio.SceneList(self.app)
        self.app.go(listing)
        self.app.frame()
        listing.turn(1)
        self.app.frame()
        listing.new()
        self.assertIsInstance(self.app.scene, studio.SceneEditor)
        self.app.frame()


class ClipEditorTests(Base):
    def open_editor(self):
        scenes.set_callout("gravity_punch", self.clip(2.0, silence=0.5))
        screen = studio.CalloutEditor(self.app)
        self.app.go(screen)
        screen.row, screen.column = 3, 0  # Edit clip, GRAVITY PUNCH
        self.key(pygame.K_RETURN)
        self.assertIsInstance(self.app.scene, studio.ClipEditor)
        return self.app.scene

    def test_trim_louder_and_save(self):
        editor = self.open_editor()
        self.app.frame()
        editor.auto_trim()
        self.assertAlmostEqual(editor.start / editor.rate, 0.5 - voice.PRE_ROLL, delta=0.01)
        editor.row, editor.column = 0, 3  # End >  (already at the end)
        self.key(pygame.K_RETURN)
        editor.row, editor.column = 0, 2  # < End, five times
        for _ in range(5):
            self.key(pygame.K_RETURN)
        editor.row, editor.column = 1, 1
        self.key(pygame.K_RIGHT)          # 125% volume
        self.assertEqual(editor.volume, 125)
        editor.play()
        self.app.frame()
        editor.save()
        self.assertIsInstance(self.app.scene, studio.CalloutEditor)
        seconds = scenes.clip_seconds(scenes.callout_path("gravity_punch"))
        self.assertAlmostEqual(seconds, 2.0 + voice.PRE_ROLL - 5 * studio.ClipEditor.NUDGE,
                               delta=0.02)
        with wave.open(scenes.callout_path("gravity_punch")) as clip:
            loudest = max(map(abs, array.array("h", clip.readframes(clip.getnframes()))))
        self.assertGreater(loudest, 14000)  # 12000 made 25% louder

    def test_drag_markers_with_the_mouse(self):
        editor = self.open_editor()
        view = self.app.viewport()

        def at(x):
            y = editor.WAVE.centery
            return (view.x + x * view.w / C.WIDTH, view.y + y * view.h / C.HEIGHT)
        quarter = editor.WAVE.x + editor.WAVE.w // 4
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at(editor.WAVE.x + 2),
                                           button=1))
        self.app.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=at(quarter), rel=(0, 0),
                                           buttons=(1, 0, 0)))
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at(quarter), button=1))
        self.assertAlmostEqual(editor.start / len(editor.samples), 0.25, delta=0.01)
        self.assertEqual(editor.end, len(editor.samples))

    def test_leaving_with_changes_asks_twice(self):
        editor = self.open_editor()
        editor.auto_trim()
        before = scenes.clip_seconds(scenes.callout_path("gravity_punch"))
        editor.row, editor.column = 2, 2
        self.key(pygame.K_RETURN)
        self.assertIs(self.app.scene, editor)
        self.key(pygame.K_RETURN)
        self.assertIsInstance(self.app.scene, studio.CalloutEditor)
        self.assertEqual(scenes.clip_seconds(scenes.callout_path("gravity_punch")), before)

    def test_scene_lines_can_be_edited_too(self):
        scene = self.app.scenes.create()
        scene.set_clip(1, self.clip(1.5, silence=0.6))
        screen = studio.SceneEditor(self.app, scene)
        self.app.go(screen)
        screen.row, screen.column = 3, 1
        self.key(pygame.K_RETURN)
        editor = self.app.scene
        editor.auto_trim()
        editor.save()
        self.assertIsInstance(self.app.scene, studio.SceneEditor)
        self.assertLess(scenes.clip_seconds(scene.clip(1)), 1.6)


class AudioSettingsTests(Base):
    def audio_page(self):
        screen = menus.SettingsScreen(self.app, category="AUDIO")
        self.app.go(screen)
        return screen

    def line(self, screen, start):
        return next(i for i, item in enumerate(screen.items.items) if item.text().startswith(start))

    def test_no_folder_skip_or_previous_lines(self):
        labels = [item.text() for item in self.audio_page().items.items]
        for gone in ("Open music folder", "Skip track", "<<  Previous track", "Track:"):
            self.assertFalse(any(label.startswith(gone) for label in labels), gone)
        self.assertIn("Mute:  NO", labels)

    def test_mute_is_remembered(self):
        saved = []
        with mock.patch.object(settings, "save", lambda options, *a: saved.append(dict(options))):
            screen = self.audio_page()
            screen.items.index = self.line(screen, "Mute")
            self.key(pygame.K_RETURN)
        self.assertTrue(self.app.audio.muted)
        self.assertTrue(saved[-1]["muted"])
        from game import audio
        self.assertTrue(audio.Audio(dict(self.app.options), self.temp).muted)

    def test_opening_song_choices(self):
        from game import audio
        folder = os.path.join(self.temp, "music")
        os.makedirs(folder)
        for name in ("Ready 4 War.wav", "b.wav"):
            wav(os.path.join(folder, name), 0.5)
        self.app.audio.folder = folder
        self.assertEqual(settings.defaults()["opening_track"], "Ready 4 War.mp3")
        self.app.options["opening_track"] = "Ready 4 War.wav"
        screen = self.audio_page()
        screen.items.index = self.line(screen, "Opening song")
        self.assertIn("Ready 4 War", screen.items.items[screen.items.index].text())
        seen = []
        for _ in range(3):
            self.key(pygame.K_RIGHT)
            seen.append(self.app.options["opening_track"])
        self.assertEqual(seen, ["", "b.wav", "Ready 4 War.wav"])  # NONE, then A-Z
        self.key(pygame.K_RIGHT)
        self.assertIn("NONE", screen.items.items[screen.items.index].text())
        options = dict(self.app.options, opening_track="b.wav", shuffle=True)
        self.assertEqual(audio.Audio(options, folder).current, "b.wav")
        options["opening_track"] = ""
        options["shuffle"] = False
        self.assertEqual(audio.Audio(options, folder).current, "b.wav")  # none: A-Z order

    def test_round_time_shows_seconds(self):
        screen = menus.SettingsScreen(self.app, category="MATCH RULES")
        labels = [item.text() for item in screen.items.items]
        self.assertIn("Round time:  < 99s >", labels)

    def test_music_bar_on_menus_but_not_in_fights(self):
        from game import fight
        self.app.go(menus.MainMenu(self.app))
        self.app.frame()
        self.assertEqual(set(self.app.music_buttons),
                         {"mute", "previous", "next", "shuffle", "repeat"})
        rect = self.app.music_buttons["mute"]
        view = self.app.viewport()
        at = (view.x + rect.centerx * view.w / C.WIDTH, view.y + rect.centery * view.h / C.HEIGHT)
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
        self.assertTrue(self.app.audio.muted)
        self.app.go(fight.PracticeFight(self.app, 0))
        self.app.frame()
        self.assertEqual(self.app.music_buttons, {})

    def test_going_back_slides_left(self):
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        self.app.frame()
        menu.items.items[3].action()  # SETTINGS
        self.app.frame()
        self.key(pygame.K_ESCAPE)
        back = self.app.scene.reel
        self.assertEqual(back.direction, -1)
        self.app.frame()
        self.assertTrue(0 < back.progress < 1)

    def test_controls_line_up_in_two_columns(self):
        screen = menus.ControlsScreen(self.app)
        self.app.go(screen)
        punch = next(i for i in screen.items.items if i.columns and i.columns[0]() == "Punch")
        self.assertEqual(punch.columns[1](), "P")
        screen.section.waiting = (0, "punch")
        self.assertEqual(punch.columns[1](), "PRESS A KEY")
        screen.section.waiting = None
        for _ in range(5):
            self.app.frame()
        # Static list too (over a fight, few lines): both columns are drawn.
        canvas = pygame.Surface((C.WIDTH, C.HEIGHT))
        plain = menus.ItemList(self.app, [punch], top=100)
        plain.draw(canvas)

    def test_long_pages_are_a_slot_wheel(self):
        screen = menus.ControlsScreen(self.app)
        self.app.go(screen)
        wheel = screen.items
        self.assertTrue(wheel.spinning)
        self.key(pygame.K_DOWN)
        self.key(pygame.K_DOWN)
        for _ in range(40):
            self.app.frame()
        self.assertAlmostEqual(wheel.scroll, 2, places=2)
        top, big, solid = wheel.place(2)
        lower, small, still_solid = wheel.place(5)
        self.assertEqual((top, big, solid), (wheel.top, 1, 255))  # the chosen line on top
        self.assertGreater(lower, top)
        self.assertLess(small, big)                   # smaller further down...
        self.assertEqual(still_solid, 255)            # ...but not faded
        self.assertFalse(wheel.visible(0))            # the lines above are gone
        self.assertFalse(wheel.visible(1))
        self.assertFalse(wheel.visible(len(wheel.items) - 1))  # past the bottom
        short = menus.MainMenu(self.app).items
        self.assertFalse(short.spinning)  # six or fewer: a plain list


class MenuTests(Base):
    def click(self, pos):
        view = self.app.viewport()
        at = (view.x + pos[0] * view.w / C.WIDTH, view.y + pos[1] * view.h / C.HEIGHT)
        self.app.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))

    def test_opens_on_the_title_page_then_fades_to_the_menu(self):
        self.assertIsInstance(self.app.scene, menus.Splash)
        for _ in range(menus.Splash.FRAMES):
            self.app.frame()
        self.assertIsInstance(self.app.scene, menus.MainMenu)

    def test_mute_button_on_the_title_and_loading_pages(self):
        from game import loading
        for scene in (menus.Splash(self.app),
                      loading.LoadingScene(self.app, 0, "DOJO", lambda b: menus.MainMenu(self.app))):
            self.app.go(scene)
            self.app.audio.muted = False
            self.click(scene.mute.rect.center)
            self.assertTrue(self.app.audio.muted)
            self.assertIs(self.app.scene, scene)  # the click did not skip the page
            scene.draw(self.app.canvas)            # now the volume icon
            self.click(scene.mute.rect.center)
            self.assertFalse(self.app.audio.muted)

    def test_music_keys(self):
        sound = self.app.audio
        self.key(pygame.K_F6)
        self.assertTrue(sound.muted)
        self.key(pygame.K_F6)
        self.assertFalse(sound.muted)
        moved = []
        sound.next = lambda step=1: moved.append("next")
        sound.previous = lambda: moved.append("previous")
        sound.tracks = ["a.wav"]
        sound.rescan = lambda: None
        for key in (pygame.K_F7, pygame.K_F8, pygame.K_F5):
            self.key(key)
        self.assertEqual(moved, ["previous", "next", "next"])
        screen = menus.ControlsScreen(self.app)
        screen.waiting = (0, "punch")
        screen.bind(pygame.K_F6)  # music keys cannot be used for fighting
        self.assertEqual(self.app.options["keys"][0]["punch"], "p")

    def test_cpu_button_shows_how_many(self):
        self.assertEqual([menus.cpu_label(n) for n in range(4)],
                         ["0 CPUS", "1 CPU", "2 CPUS", "3 CPUS"])

    def test_uninstall_needs_two_presses(self):
        from unittest import mock
        page = menus.SettingsScreen(self.app)
        self.app.go(page)
        line = next(i for i in page.items.items if i.text() == "UNINSTALL")
        with mock.patch.object(menus.version, "start_uninstall", return_value=True) as start,                 mock.patch.object(self.app, "quit") as quit_game:
            line.action()
            start.assert_not_called()
            self.assertEqual(line.text(), "PRESS AGAIN TO UNINSTALL")
            line.action()
            start.assert_called_once()
            quit_game.assert_called_once()
        with mock.patch.object(menus.version, "start_uninstall", return_value=False),                 mock.patch.object(self.app, "quit") as quit_game:
            line.action()
            line.action()
            quit_game.assert_not_called()  # not available: says so and stays open
        # Not offered over a fight.
        over_fight = menus.SettingsScreen(self.app, leave=lambda: None)
        self.assertNotIn("UNINSTALL", [i.text() for i in over_fight.items.items])

    def test_menus_cascade(self):
        from game import lobby, studio
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        labels = [item.text() for item in menu.items.items]
        self.assertEqual(labels, ["DOJO", "LAN  >", "STUDIO  >", "SETTINGS  >", "UPDATE", "QUIT"])
        menu.items.items[1].action()
        lan = self.app.scene
        self.assertEqual([i.text() for i in lan.items.items], ["JOIN", "HOST  >", "BACK"])
        lan.items.items[1].action()  # HOST drops its bubbles down in place
        self.assertIs(self.app.scene, lan)
        self.assertEqual([i.text() for i in lan.items.items],
                         ["JOIN", "HOST  >", "SPAR", "MATCH", "BACK"])
        self.assertTrue(lan.items.items[2].child)
        self.assertTrue(lan.items.items[0].disabled and lan.items.items[1].disabled)
        self.assertEqual(lan.caption_text(), "MAIN MENU  >  LAN  >  HOST")
        self.assertEqual(lan.items.index, 2)  # on SPAR
        self.key(pygame.K_UP)       # JOIN and HOST are darkened: the cursor skips them
        self.assertEqual(lan.items.index, 4)  # round to BACK
        self.key(pygame.K_RETURN)  # the BACK on screen closes the drop-down first...
        self.assertEqual([i.text() for i in lan.items.items], ["JOIN", "HOST  >", "BACK"])
        lan.items.items[1].action()
        self.key(pygame.K_ESCAPE)  # ...and so does Esc
        self.assertIs(self.app.scene, lan)
        self.key(pygame.K_ESCAPE)  # then it leaves the page
        self.assertIsInstance(self.app.scene, menus.MainMenu)
        self.app.go(studio.StudioMenu(self.app))
        self.app.frame()
        self.assertEqual([i.text() for i in self.app.scene.page.items.items],
                         ["SCENES", "ACTIONS", "BACK"])
        settings_page = menus.SettingsScreen(self.app)
        self.app.go(settings_page)
        self.assertEqual([i.text() for i in settings_page.items.items],
                         ["DISPLAY  >", "AUDIO  >", "MATCH RULES  >", "CONTROLS  >",
                          "FIGHTERS  >", "UNINSTALL", "BACK"])
        self.assertFalse(settings_page.items.spinning)  # a plain list, not a waterfall
        # A short category drops down in place...
        settings_page.items.items[2].action()  # MATCH RULES
        self.assertEqual(settings_page.section(), "MATCH RULES")
        labels = [i.text() for i in settings_page.items.items]
        # Its settings appear under it and push CONTROLS and the rest down.
        self.assertEqual(labels, ["DISPLAY  >", "AUDIO  >", "MATCH RULES  >",
                                  "Rounds to win:  < 2 >", "Round time:  < 99s >", "BACK",
                                  "CONTROLS  >", "FIGHTERS  >", "UNINSTALL"])  # BACK floats up under them
        chooseable = [i.text() for i in settings_page.items.items if not i.disabled]
        self.assertEqual(chooseable, ["Rounds to win:  < 2 >", "Round time:  < 99s >", "BACK"])
        self.assertFalse(settings_page.items.spinning)  # all in view, squeezed
        bottom = settings_page.items.rect(len(labels) - 1).bottom
        self.assertLessEqual(bottom, 340)
        for _ in range(40):
            self.app.frame()  # let BACK float up
        back_at = settings_page.items.rect(5).centery
        self.assertEqual(back_at, settings_page.items.rect(4).centery + round(settings_page.items.step))
        self.key(pygame.K_ESCAPE)  # closing throws BACK back down to the bottom
        for _ in range(40):
            self.app.frame()
        self.assertEqual(settings_page.items.items[-1].text(), "BACK")
        self.assertGreater(settings_page.items.rect(len(settings_page.items.items) - 1).centery, back_at)
        settings_page.items.items[2].action()
        settings_page.draw(self.app.canvas)
        self.app.frame()
        self.key(pygame.K_ESCAPE)
        self.assertIsNone(settings_page.section())
        # ...a long one (AUDIO) keeps its own page.
        settings_page.items.items[1].action()
        self.assertEqual(self.app.scene.category, "AUDIO")
        self.app.frame()
        self.key(pygame.K_ESCAPE)
        self.assertIsNone(self.app.scene.category)
        self.key(pygame.K_ESCAPE)
        self.assertIsInstance(self.app.scene, menus.MainMenu)

    def test_menus_spin_like_a_slot_machine_with_a_sound(self):
        from game import lobby
        played = []
        self.app.audio.sfx = played.append
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        self.app.frame()                     # on screen now
        menu.items.items[1].action()         # LAN >
        lan = self.app.scene
        self.assertIsInstance(lan, lobby.LanMenu)
        self.assertIsNotNone(lan.reel.previous)
        self.assertEqual(lan.reel.direction, 1)
        self.assertIn("reel", played)
        halfway = [self.app.frame() for _ in range(menus.Reel.FRAMES // 2)]
        self.assertTrue(0 < lan.reel.progress < 1)
        for _ in range(menus.Reel.FRAMES):
            self.app.frame()
        self.assertEqual(lan.reel.progress, 1)
        played.clear()
        self.key(pygame.K_ESCAPE)            # back to the main menu: spins the other way
        self.assertEqual(self.app.scene.reel.direction, -1)
        self.assertEqual(played, ["reel_back"])

    def test_a_menu_reached_from_elsewhere_just_spins_in(self):
        self.app.menu_snapshot = (pygame.Surface((10, 10)), self.app.frame_count - 50, 0)
        played = []
        self.app.audio.sfx = played.append
        menu = menus.MainMenu(self.app)
        self.assertIsNone(menu.reel.previous)
        self.assertEqual(played, [])
        self.assertIn("reel", self.app.audio.sounds)

    def test_mute_survives_a_dialogue_scene(self):
        self.app.audio.muted = True
        scene = self.app.scenes.create()
        screen = cutscene.DialogueScene(self.app, scene, lambda: None)
        self.app.go(screen)
        self.app.go(menus.MainMenu(self.app))
        self.assertTrue(self.app.audio.muted)
        self.assertEqual(self.app.audio.duck, 1.0)


class UpdateTests(Base):
    """The UPDATE screen with a stand-in for git: these tests never pull."""

    def git(self, answers, calls):
        def run(*args):
            calls.append(args[0])
            return answers.get(args[0], (0, ""))
        return run

    def finish(self, updater):
        from game import menus as m
        screen = m.UpdateScreen(self.app, updater)
        self.app.go(screen)
        updater.thread.join(5)
        self.app.frame()
        return screen

    def test_up_to_date_does_not_pull(self):
        from game import version
        calls = []
        updater = version.Updater(self.git({"rev-list": (0, "0")}, calls), has_git=True)
        screen = self.finish(updater)
        self.assertEqual(updater.state, "up_to_date")
        self.assertNotIn("pull", calls)
        self.assertEqual(screen.main_label(), "CHECK AGAIN")

    def test_newer_version_is_pulled_and_restart_offered(self):
        from game import version
        calls = []
        updater = version.Updater(self.git({"rev-list": (0, "3\n")}, calls), has_git=True)
        screen = self.finish(updater)
        self.assertEqual(updater.state, "updated")
        self.assertIn("pull", calls)
        self.assertIn("3 new changes", updater.detail)
        self.assertEqual(screen.main_label(), "RESTART NOW")

    def test_hand_edited_files_are_left_alone(self):
        from game import version
        updater = version.Updater(self.git({
            "rev-list": (0, "1"),
            "pull": (1, "error: Your local changes to the following files would be overwritten")},
            []), has_git=True)
        self.finish(updater)
        self.assertEqual(updater.state, "local_changes")

    def test_zip_copies_and_no_internet(self):
        from game import version
        for answers, has_git, state in (({}, False, "no_git"),
                                        ({"rev-parse": (128, "not a git repository")}, True, "no_git"),
                                        ({"fetch": (1, "could not resolve host")}, True, "error")):
            updater = version.Updater(self.git(answers, []), has_git=has_git)
            screen = self.finish(updater)
            self.assertEqual(updater.state, state)
            screen.draw(self.app.canvas)

    def test_build_ignores_line_endings_but_not_code(self):
        from game import version
        base = os.path.join(self.temp, "copy")
        os.makedirs(os.path.join(base, "game"))
        path = os.path.join(base, "game", "a.py")
        builds = []
        for code in (b"x = 1\r\ny = 2\r\n", b"x = 1\ny = 2\n", b"x = 1\ny = 3\n"):
            with open(path, "wb") as handle:
                handle.write(code)
            builds.append(version.build_id(base))
        self.assertEqual(builds[0], builds[1])
        self.assertNotEqual(builds[1], builds[2])


class ColorTests(Base):
    def screen(self):
        screen = menus.ColorScreen(self.app)
        self.app.go(screen)
        return screen

    def test_hex_parsing(self):
        from game import colors
        self.assertEqual(colors.parse("#ff8800"), (255, 136, 0))
        self.assertEqual(colors.parse("FF8800"), (255, 136, 0))
        for bad in ("#ff88", "orange", "#GG0000", None, 12):
            self.assertIsNone(colors.parse(bad))
        self.assertEqual(colors.clean("ff8800"), "#FF8800")
        self.assertEqual(colors.clean("nope"), "")

    def test_run_through_the_ready_made_colours(self):
        from game import colors as palette
        screen = self.screen()
        screen.items.index = 0  # Colour
        self.key(pygame.K_RIGHT)
        first = self.app.options["fighter_color"]
        self.key(pygame.K_RIGHT)
        self.assertEqual(self.app.options["fighter_color"], palette.to_hex(palette.PRESETS[2][1]))
        self.assertNotEqual(first, self.app.options["fighter_color"])
        self.assertIn("GOLD", screen.items.items[0].text())
        self.app.frame()

    def test_type_a_hex_code_and_a_number(self):
        screen = self.screen()
        screen.items.index = 4  # Hex
        self.key(pygame.K_RETURN)
        for char in "#00ff7f":
            self.key(pygame.key.key_code(char) if char != "#" else pygame.K_3, char)
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.options["fighter_color"], "#00FF7F")
        screen.items.index = 1  # Red: type 200
        self.key(pygame.K_RETURN)
        for char in "200":
            self.key(pygame.key.key_code(char), char)
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.options["fighter_color"], "#C8FF7F")
        self.key(pygame.K_LEFT)  # 5 less red
        self.assertEqual(self.app.options["fighter_color"], "#C3FF7F")
        screen.draw(self.app.canvas)
        screen.items.index = 5  # back to the usual colour
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.options["fighter_color"], "")

    def test_bad_hex_is_refused(self):
        screen = self.screen()
        self.app.options["fighter_color"] = "#112233"
        screen.items.index = 4
        self.key(pygame.K_RETURN)
        for char in "12":
            self.key(pygame.key.key_code(char), char)
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.options["fighter_color"], "#112233")

    def test_fighters_are_drawn_in_their_colour(self):
        from game import sprites
        layer = pygame.Surface((180, 140), pygame.SRCALPHA)
        self.app.sprites.draw(layer, 0, "idle", 1, 0, 90, 127, color=(255, 136, 0))
        found = {tuple(layer.get_at((x, y)))[:3] for x in range(0, 180, 3)
                 for y in range(0, 140, 3) if layer.get_at((x, y))[3] == 255}
        self.assertEqual(found, {(255, 136, 0)})

    def test_dojo_uses_your_colour_and_lan_passes_it_on(self):
        from game import fight, room as rooms
        self.app.options["fighter_color"] = "#FF8800"
        dojo = fight.PracticeFight(self.app, 0)
        self.assertEqual(dojo.match.color(0), (255, 136, 0))
        self.assertEqual(dojo.match.color(1), (255, 255, 255))
        room = rooms.Room(None, "match", size=4)
        guest = rooms.Member(1, "PLAYER 2")
        guest.color = "#00AA00"
        room.members.append(guest)
        room.queue.append(1)
        room.member(rooms.HOST).color = "#FF8800"
        match = room.new_match()
        copy = __import__("game.sim", fromlist=["Match"]).Match()
        import json
        copy.apply_snapshot(json.loads(json.dumps(match.snapshot())))
        self.assertEqual((copy.color(0), copy.color(1)), ((255, 136, 0), (0, 170, 0)))
        bad = match.snapshot()
        bad["colors"] = ["javascript:", 7]
        copy.apply_snapshot(bad)
        self.assertEqual(copy.colors, ["", ""])

    def test_menu_fighters_spar_inside_their_boxes(self):
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        self.app.frame()
        boxers = self.app.menu_fighters
        seen = set()
        for _ in range(3000):
            self.app.frame_count += 1
            for boxer in boxers:
                boxer.update()
                seen.add(boxer.state)
                self.assertTrue(0 <= boxer.lift <= 60)
                self.assertTrue(-10 <= boxer.drift <= 10)
        for move in ("punch", "roundhouse", "kick", "uppercut", "sweep", "jump_punch",
                     "flying_kick", "dive_bomb"):
            self.assertIn(move, seen)
        # Nothing is ever drawn outside the boxes.
        canvas = pygame.Surface((C.WIDTH, C.HEIGHT))
        for _ in range(200):
            canvas.fill((1, 2, 3))
            for boxer in boxers:
                boxer.update()
                boxer.draw(canvas, self.app.sprites, (255, 0, 0))
            for x in range(0, C.WIDTH, 2):
                for y in (100, 135, 315, 330):
                    self.assertEqual(tuple(canvas.get_at((x, y)))[:3], (1, 2, 3))


class QuitTests(Base):
    def test_quit_lands_a_punch_then_closes(self):
        played = []
        self.app.audio.sfx = played.append
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        quit_line = next(i for i in menu.items.items if i.text() == "QUIT")
        quit_line.action()
        self.assertIn("quit_punch", played)
        self.assertTrue(self.app.running)  # not yet: let the punch be heard
        for _ in range(31):
            self.app.frame()
        self.assertFalse(self.app.running)
        self.assertIn("quit_punch", __import__("game.audio", fromlist=["_MADE"])._MADE[
            next(iter(__import__("game.audio", fromlist=["_MADE"])._MADE))])


class QueueTests(Base):
    """The music queue: a fixed order, like a streaming playlist."""

    def player(self, shuffle=True, count=6, opening=""):
        from game import audio
        folder = os.path.join(self.temp, f"music{count}{shuffle}")
        os.makedirs(folder)
        for n in range(count):
            wav(os.path.join(folder, f"song{n}.wav"), 0.3)
        options = settings.defaults()
        options.update(shuffle=shuffle, opening_track=opening)
        return audio.Audio(options, folder)

    def test_previous_and_next_retrace_the_same_songs(self):
        sound = self.player()
        order = [sound.current]
        for _ in range(4):
            sound.next()
            order.append(sound.current)
        self.assertEqual(len(set(order)), 5)  # a shuffled queue, no repeats
        back = []
        for _ in range(4):
            sound.previous()
            back.append(sound.current)
        self.assertEqual(back, order[-2::-1])
        for song in order[1:]:
            sound.next()
            self.assertEqual(sound.current, song)

    def test_reshuffle_keeps_the_song_playing(self):
        sound = self.player()
        playing = sound.current
        before = list(sound.queue)
        shuffles = []
        for _ in range(5):
            sound.reshuffle()
            shuffles.append(list(sound.queue))
            self.assertEqual((sound.current, sound.queue[0], sound.position), (playing, playing, 0))
        self.assertTrue(any(q != before for q in shuffles))

    def test_opening_song_leads_the_queue(self):
        sound = self.player(opening="song4.wav")
        self.assertEqual((sound.current, sound.queue[0]), ("song4.wav", "song4.wav"))

    def song_ends(self, sound):
        from game import audio
        with mock.patch.object(pygame.mixer.music, "get_busy", lambda: False):
            sound.handle(pygame.event.Event(audio.TRACK_END))

    def test_repeat_all_one_and_off(self):
        sound = self.player(shuffle=False, count=3)
        self.assertEqual(sound.queue, ["song0.wav", "song1.wav", "song2.wav"])
        self.assertEqual(sound.options["repeat"], "all")
        sound.next()
        sound.next()
        self.song_ends(sound)  # repeat all: back to the start
        self.assertEqual(sound.current, "song0.wav")
        self.assertEqual(sound.cycle_repeat(), "one")
        self.song_ends(sound)
        self.assertEqual(sound.current, "song0.wav")
        self.assertEqual(sound.cycle_repeat(), "off")
        sound.next()
        sound.next()
        self.song_ends(sound)  # the end, and no repeat: it stops
        self.assertIsNone(sound.current)
        sound.apply()
        self.assertIsNone(sound.current)  # and stays stopped
        self.assertEqual(sound.cycle_repeat(), "all")

    def test_new_songs_join_the_queue(self):
        sound = self.player(count=3)
        playing = sound.current
        wav(os.path.join(sound.folder, "zzz.wav"), 0.3)
        sound.rescan()
        self.assertIn("zzz.wav", sound.queue)
        self.assertEqual(sound.queue[sound.position], playing)

    def test_shuffle_and_repeat_keys_and_buttons(self):
        sound = self.app.audio
        calls = []
        sound.reshuffle = lambda: calls.append("shuffle") or 3
        sound.cycle_repeat = lambda: calls.append("repeat") or "one"
        self.key(pygame.K_F9)
        self.key(pygame.K_F10)
        self.app.go(menus.MainMenu(self.app))
        self.app.frame()
        rect = self.app.music_buttons["repeat"]
        view = self.app.viewport()
        at = (view.x + rect.centerx * view.w / C.WIDTH, view.y + rect.centery * view.h / C.HEIGHT)
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
        self.assertEqual(calls, ["shuffle", "repeat", "repeat"])


class ColorPageTests(Base):
    def test_colour_wheel_button_in_each_fighter_box(self):
        self.app.go(menus.MainMenu(self.app))
        self.app.frame()
        left, right = self.app.color_wheels[0], self.app.color_wheels[1]
        boxes = [b.box for b in self.app.menu_fighters]
        # In the corner of each box nearest the middle of the screen.
        self.assertTrue(boxes[0].contains(left) and left.right > boxes[0].centerx)
        self.assertTrue(boxes[1].contains(right) and right.left < boxes[1].centerx)
        view = self.app.viewport()
        at = (view.x + right.centerx * view.w / C.WIDTH, view.y + right.centery * view.h / C.HEIGHT)
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
        self.assertIsInstance(self.app.scene, menus.ColorPage)
        self.assertEqual(self.app.scene.player, 1)

    def test_pick_on_the_square_and_strip(self):
        page = menus.ColorPage(self.app, 0)
        self.app.go(page)
        view = self.app.viewport()

        def at(x, y):
            return (view.x + x * view.w / C.WIDTH, view.y + y * view.h / C.HEIGHT)
        strip, square = page.STRIP, page.SQUARE
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at(strip.centerx, strip.top + 1), button=1))
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at(strip.centerx, strip.top + 1), button=1))
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at(square.right - 1, square.top), button=1))
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at(square.right - 1, square.top), button=1))
        r, g, b = page.rgb
        self.assertGreater(r, 240)  # full red
        self.assertLess(max(g, b), 15)
        self.app.frame()

    def click(self, rect):
        view = self.app.viewport()
        at = (view.x + rect.centerx * view.w / C.WIDTH, view.y + rect.centery * view.h / C.HEIGHT)
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))

    def test_separate_hex_and_rgb_bubbles(self):
        page = menus.ColorPage(self.app, 1)
        self.app.go(page)
        self.assertEqual(page.bubble_text("hex"), "#FFFFFF")
        self.assertEqual(page.bubble_text("rgb"), "(255, 255, 255)")
        # HEX #______
        self.click(page.HEX)
        self.assertEqual(page.bubble_text("hex"), "#______")
        for char in "00ff7":
            self.key(0, char)
        self.assertEqual(page.bubble_text("hex"), "#00FF7_")
        self.key(pygame.K_RETURN)  # only five digits: not yet
        self.assertEqual(page.typing, "hex")
        self.key(0, "f")
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.options["fighter_color_2"], "#00FF7F")
        # RGB (___, ___, ___)
        self.click(page.RGB)
        self.assertEqual(page.bubble_text("rgb"), "(___, ___, ___)")
        for char in "12,200":
            self.key(0, char)
        self.assertEqual(page.bubble_text("rgb"), "(12_, 200, ___)")
        self.key(0, "3")
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.options["fighter_color_2"], "#0CC803")
        self.click(page.RGB)
        for char in "300":
            self.key(0, char)
        for char in "1,1":
            self.key(0, char)
        self.key(pygame.K_RETURN)  # 300 is too big: nothing changes
        self.assertEqual(self.app.options["fighter_color_2"], "#0CC803")
        self.key(pygame.K_ESCAPE)  # stop typing
        self.assertIsNone(page.typing)
        page.draw(self.app.canvas)
        page.reset()
        self.assertEqual(self.app.options["fighter_color_2"], "")
        self.key(pygame.K_ESCAPE)
        self.assertIsInstance(self.app.scene, menus.MainMenu)

    def test_second_colour_paints_the_dojo_dummy(self):
        from game import fight
        self.app.options["fighter_color_2"] = "#123456"
        dojo = fight.PracticeFight(self.app, 0)
        self.assertEqual(dojo.match.color(1), (0x12, 0x34, 0x56))

    def test_dojo_uses_the_stage_pictures_again(self):
        page = menus.StageSelect(self.app, lambda i: None)
        self.assertEqual(len(page.previews), 3)
        self.app.go(page)
        self.app.frame()


class CpuTests(Base):
    def test_user_left_cpus_right_and_two_cpus_spar_in_one_box(self):
        self.app.go(menus.MainMenu(self.app))
        self.app.frame()
        self.assertEqual(len(self.app.menu_fighters), 2)
        menus.set_cpus(self.app, 2)
        self.app.frame()
        user, cpu1, cpu2 = self.app.menu_fighters
        self.assertEqual(cpu1.box, cpu2.box)            # the same box...
        self.assertEqual((cpu1.facing, cpu2.facing), (-1, 1))  # ...facing each other
        self.assertLess(cpu2.spot, cpu1.spot)
        self.assertNotEqual(user.box, cpu1.box)
        menus.set_cpus(self.app, 5)                     # three at most for now
        self.assertEqual(self.app.options["cpus"], 3)
        self.app.frame()
        self.assertEqual(len({b.box.x for b in self.app.menu_fighters[1:]}), 1)  # all in one box

    def test_fighters_tree_in_settings(self):
        page = menus.SettingsScreen(self.app)
        self.app.go(page)
        fighters = [i.text() for i in page.items.items].index("FIGHTERS  >")
        page.items.items[fighters].action()
        labels = [i.text() for i in page.items.items]
        self.assertEqual(labels[fighters + 1:fighters + 4],
                         ["CPUs:  < 1 >", "USER COLOUR  >", "CPU 1 COLOUR  >"])
        page.items.index = fighters + 1
        self.key(pygame.K_RIGHT)
        self.assertEqual(self.app.options["cpus"], 2)
        page.rebuild()
        self.assertIn("CPU 2 COLOUR  >", [i.text() for i in page.items.items])

    def test_colour_page_tabs(self):
        menus.set_cpus(self.app, 2)
        page = menus.ColorPage(self.app, 0)
        self.app.go(page)
        self.assertEqual([label for _, label, _ in page.tabs()], ["USER", "CPU 1", "CPU 2"])
        self.key(pygame.K_DOWN)
        self.key(pygame.K_DOWN)
        self.assertEqual((page.player, page.key), (2, "fighter_color_3"))
        rect = page.tabs()[1][2]
        view = self.app.viewport()
        at = (view.x + rect.centerx * view.w / C.WIDTH, view.y + rect.centery * view.h / C.HEIGHT)
        self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
        self.assertEqual(page.player, 1)
        menus.set_cpus(self.app, 3)
        self.assertEqual(page.tabs()[-1][1], "CPU 3")
        page.draw(self.app.canvas)

    def test_cpus_button_counts_up_then_back_to_none(self):
        menu = menus.MainMenu(self.app)
        self.app.go(menu)
        self.app.frame()
        rect = menu.CPU_BUTTON
        view = self.app.viewport()
        at = (view.x + rect.centerx * view.w / C.WIDTH, view.y + rect.centery * view.h / C.HEIGHT)
        seen = []
        for _ in range(4):
            self.app.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1))
            self.app.frame()
            seen.append(self.app.options["cpus"])
            self.assertEqual(len(self.app.menu_fighters), 1 + seen[-1])
        self.assertEqual(seen, [2, 3, 0, 1])

    def test_add_and_remove_cpus_in_the_dojo(self):
        from game import fight
        menus.set_cpus(self.app, 1)
        dojo = fight.PracticeFight(self.app, 0)
        self.app.go(dojo)
        for _ in range(3):
            self.app.frame()
        dojo.match.fighters[0].x = 200.0
        dojo.match.fighters[0].kos = 4
        self.key(pygame.K_EQUALS)
        self.assertEqual((len(dojo.match.fighters), self.app.options["cpus"]), (3, 2))
        self.assertEqual((dojo.match.fighters[0].x, dojo.match.fighters[0].kos), (200.0, 4))
        self.key(pygame.K_EQUALS)
        self.key(pygame.K_EQUALS)  # three at most
        self.assertEqual(len(dojo.match.fighters), 4)
        for _ in range(4):
            self.key(pygame.K_MINUS)
        self.assertEqual((len(dojo.match.fighters), self.app.options["cpus"]), (1, 0))
        for _ in range(30):
            self.app.frame()  # fighting alone works
        self.key(pygame.K_ESCAPE)  # and from the pause menu
        dojo.pause_menu.index = 1
        self.key(pygame.K_RIGHT)
        self.assertEqual(len(dojo.match.fighters), 2)

    def test_drop_down_is_a_cash_register(self):
        played = []
        self.app.audio.sfx = played.append
        page = menus.SettingsScreen(self.app)
        self.app.go(page)
        for _ in range(30):
            self.app.frame()
        reel = page.reel
        page.items.items[2].action()          # MATCH RULES
        self.assertIs(page.reel, reel)        # no spin
        self.assertIn("register", played)
        self.assertIsNotNone(page.items.drop)
        first_bubble = page.items.rect(3).centery
        for _ in range(30):
            self.app.frame()
        self.assertIsNone(page.items.drop)
        self.assertGreater(page.items.rect(3).centery, first_bubble)  # it dropped down
        played.clear()
        self.key(pygame.K_ESCAPE)             # the drawer shuts: no side swipe
        self.assertIs(page.reel, reel)
        self.assertEqual(played, ["register_close"])

    def test_dojo_with_two_cpus(self):
        from game import fight
        menus.set_cpus(self.app, 2)
        self.app.options["fighter_color_3"] = "#00FF00"
        dojo = fight.PracticeFight(self.app, 0)
        self.app.go(dojo)
        self.assertEqual(len(dojo.match.fighters), 3)
        self.assertEqual(dojo.match.dummies, {1, 2})
        self.assertEqual(dojo.labels(), ["YOU", "CPU 1", "CPU 2"])
        self.assertEqual(dojo.match.color(2), (0, 255, 0))
        for _ in range(5):
            self.app.frame()


class CalloutTests(Base):
    def test_record_play_and_delete_a_callout(self):
        mic = FakeMic(seconds=2)
        editor = studio.CalloutEditor(self.app, mic)
        self.app.go(editor)
        editor.row, editor.column = 0, 1  # Record GRAVITY KICK
        self.key(pygame.K_RETURN)
        for _ in range(studio.COUNTDOWN + 1):
            self.app.frame()
        self.key(pygame.K_RETURN)
        self.assertTrue(scenes.callout_path("gravity_kick"))
        self.assertIsNone(scenes.callout_path("gravity_punch"))
        self.assertTrue(self.app.audio.callout("gravity_kick"))
        self.assertFalse(self.app.audio.callout("gravity_punch"))
        editor.row, editor.column = 4, 1  # Delete, twice
        self.key(pygame.K_RETURN)
        self.key(pygame.K_RETURN)
        self.assertIsNone(scenes.callout_path("gravity_kick"))

    def test_callouts_must_be_short(self):
        with self.assertRaisesRegex(scenes.SceneError, "under 4"):
            scenes.set_callout("gravity_punch", self.clip(4.5))
        recorder = voice.Recorder(FakeMic(seconds=9), C.MAX_CALLOUT_SECONDS)
        path = os.path.join(self.temp, "take.wav")
        recorder.stop(path)
        scenes.set_callout("gravity_punch", path)
        self.assertLess(scenes.clip_seconds(scenes.callout_path("gravity_punch")), 4)

    def test_a_gravity_hit_says_the_recorded_line(self):
        scenes.set_callout("gravity_punch", self.clip(1))
        scene = fight.PracticeFight(self.app, 0)
        self.app.go(scene)
        said = []
        self.app.audio.callout = said.append
        scene.effects([("hit", 300, 250), ("smash", 300, 250), ("gravity_punch", 300, 250)])
        self.assertEqual(said, ["gravity_punch"])
        self.assertEqual(scene.view.popup[0], "GRAVITY PUNCH!")
        self.app.frame()

    def test_studio_list_opens_callouts(self):
        listing = studio.SceneList(self.app)
        self.app.go(listing)
        listing.callouts()
        self.assertIsInstance(self.app.scene, studio.CalloutEditor)
        self.app.frame()
        self.key(pygame.K_ESCAPE)
        self.assertIsInstance(self.app.scene, studio.StudioMenu)


if __name__ == "__main__":
    unittest.main()
