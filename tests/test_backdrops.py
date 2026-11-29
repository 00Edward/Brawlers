"""Random photo backdrops and loading screens.
Run with:  python -m unittest discover -s tests"""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import backdrops, config as C, fight, loading, render, settings, sim  # noqa: E402
from game.app import App  # noqa: E402


class BackdropTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    def setUp(self):
        self.temp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.temp, True)

    def make_folder(self, count):
        for i in range(count):
            image = pygame.Surface((320, 180))
            image.fill((20 + i * 30, 10, 200 - i * 20))
            pygame.draw.rect(image, (250, 250, 240), (200, 20, 60, 140))
            pygame.image.save(image, os.path.join(self.temp, f"photo_{i}.png"))

    def test_the_project_ships_with_photos(self):
        self.assertGreaterEqual(len(backdrops.names()), 20)

    def test_every_photo_shows_once_before_repeats_and_never_twice_in_a_row(self):
        self.make_folder(5)
        with mock.patch.object(backdrops, "_bag", []):
            picks = [backdrops.pick(self.temp) for _ in range(50)]
        for start in range(0, 50, 5):
            self.assertEqual(sorted(picks[start:start + 5]), backdrops.names(self.temp))
        self.assertTrue(all(a != b for a, b in zip(picks, picks[1:])))

    def test_an_empty_or_missing_folder_falls_back_to_the_drawn_stage(self):
        self.assertIsNone(backdrops.pick(self.temp))
        self.assertIsNone(backdrops.pick(os.path.join(self.temp, "nowhere")))
        self.assertEqual(render.build_stage(0, None).get_size(), (C.WIDTH, C.HEIGHT))
        self.assertEqual(render.build_stage(0, "missing.jpg").get_size(), (C.WIDTH, C.HEIGHT))

    def test_stage_photos_stay_in_the_middle_brightness_range(self):
        """So the black and the white fighter both stand out."""
        sky = pygame.Rect(0, 90, C.WIDTH, 78)  # above the platforms, below the bars
        for name in backdrops.names():
            darkest, brightest = backdrops.tone_range(render.build_stage(0, name), sky)
            self.assertGreaterEqual(darkest, backdrops.STAGE_LOW - 12, name)
            self.assertLessEqual(brightest, backdrops.STAGE_HIGH + 12, name)
            self.assertIsNotNone(backdrops.art(name), name)

    def test_snapshot_carries_the_backdrop_and_rejects_paths(self):
        match = sim.Match(1, backdrop="colosseum.jpg")
        copy = sim.Match()
        copy.apply_snapshot(match.snapshot())
        self.assertEqual(copy.backdrop, "colosseum.jpg")
        for bad in ("../settings.json", "C:\\\\x.jpg", ".hidden.jpg", 5, "x" * 300):
            data = match.snapshot()
            data["backdrop"] = bad
            copy.apply_snapshot(data)
            self.assertIsNone(copy.backdrop, bad)
        data = match.snapshot()
        del data["backdrop"]  # an older host
        copy.apply_snapshot(data)
        self.assertIsNone(copy.backdrop)

    def test_tip_and_title_are_the_same_on_every_pc(self):
        self.assertEqual(backdrops.tip("aqueduct.jpg"), backdrops.tip("aqueduct.jpg"))
        self.assertEqual(backdrops.title("cape_sounion.jpg"), "CAPE SOUNION")


class LoadingTests(unittest.TestCase):
    def make_app(self):
        options = settings.defaults()
        options["fullscreen"] = False
        options["rounds_to_win"] = 1
        with mock.patch.object(settings, "save"):
            app = App(options)
        self.addCleanup(app.scene.close)
        return app

    def key(self, app, code):
        app.handle(pygame.event.Event(pygame.KEYDOWN, key=code, unicode="", mod=0, scancode=0))

    def practice_loading(self, app):
        scene = loading.LoadingScene(app, 0, "PRACTICE",
                                     lambda name: fight.PracticeFight(app, 0, name))
        app.go(scene)
        return scene

    def test_practice_loading_screen_then_the_same_backdrop_in_the_fight(self):
        app = self.make_app()
        scene = self.practice_loading(app)
        self.assertIsNotNone(scene.backdrop)
        for _ in range(loading.LOADING_FRAMES):
            app.frame()
        self.assertIsInstance(app.scene, fight.PracticeFight)
        self.assertEqual(app.scene.match.backdrop, scene.backdrop)
        self.assertIsNotNone(app.scene.curtain())  # fading off
        for _ in range(loading.FADE_FRAMES):
            app.frame()
        self.assertIsNone(app.scene.curtain())

    def test_loading_can_be_skipped_but_not_instantly_and_esc_goes_back(self):
        app = self.make_app()
        self.practice_loading(app)
        self.key(app, pygame.K_RETURN)
        self.assertIsInstance(app.scene, loading.LoadingScene)
        for _ in range(loading.SKIP_AFTER):
            app.frame()
        self.key(app, pygame.K_RETURN)
        self.assertIsInstance(app.scene, fight.PracticeFight)
        self.practice_loading(app)
        self.key(app, pygame.K_ESCAPE)
        self.assertEqual(type(app.scene).__name__, "MainMenu")

    def test_every_practice_session_gets_a_new_backdrop(self):
        app = self.make_app()
        seen = [self.practice_loading(app).backdrop for _ in range(6)]
        self.assertTrue(all(a != b for a, b in zip(seen, seen[1:])))

    def test_versus_shows_the_picture_over_round_one_then_rematch_picks_another(self):
        app = self.make_app()
        app.go(fight.LocalFight(app, 1))
        scene = app.scene
        first = scene.match.backdrop
        self.assertIsNotNone(first)
        self.assertIsNotNone(scene.curtain())
        for _ in range(loading.CURTAIN_FRAMES):
            app.frame()
        self.assertIsNone(scene.curtain())
        scene.rematch()
        self.assertNotEqual(scene.match.backdrop, first)
        self.assertIsNotNone(scene.curtain())

    def test_screens_draw(self):
        app = self.make_app()
        for progress, alpha in ((0.0, 255), (0.5, 255), (1.0, 90)):
            loading.draw(app.canvas, "medusa.jpg", 0, "LAN MATCH", progress, alpha, "hint")
            loading.draw(app.canvas, None, 1, "PRACTICE", progress, alpha)
        app.go(fight.LocalFight(app, 0))
        app.frame()


if __name__ == "__main__":
    unittest.main()
