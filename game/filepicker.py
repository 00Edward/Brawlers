"""The Windows "open file" window, run in a separate process so it cannot
disturb the game window."""

import json
import logging
import subprocess
import sys

PICKER = """
import json, sys, tkinter
from tkinter import filedialog
root = tkinter.Tk()
root.withdraw()
root.attributes('-topmost', True)
options = dict(title=sys.argv[1], parent=root,
               filetypes=[('Audio', '*.mp3 *.ogg *.wav *.flac')])
if sys.argv[2] == 'many':
    paths = list(filedialog.askopenfilenames(**options))
else:
    paths = [p for p in [filedialog.askopenfilename(**options)] if p]
sys.stdout.buffer.write(json.dumps(paths).encode('utf-8'))
"""

FAILED = "Could not open the file window"


class FilePicker:
    def __init__(self, app):
        self.app = app
        self.process = None
        self.chosen = None
        self.restore_fullscreen = False

    @property
    def busy(self):
        return self.process is not None

    def open(self, title, chosen, many=False):
        """chosen(list of paths) is called once the player picks something."""
        if self.process:
            return
        self.chosen = chosen
        # The file window would be hidden behind a full screen game.
        if self.app.options["fullscreen"]:
            self.restore_fullscreen = True
            self.app.open_window(fullscreen=False)
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self.process = subprocess.Popen(
                [sys.executable, "-c", PICKER, title, "many" if many else "one"],
                stdout=subprocess.PIPE, creationflags=flags)
        except OSError:
            logging.warning(FAILED, exc_info=True)
            self.app.toast(FAILED)
            self._finish()

    def _finish(self):
        self.process = None
        if self.restore_fullscreen:
            self.restore_fullscreen = False
            self.app.open_window()

    def update(self):
        if not self.process or self.process.poll() is None:
            return
        output = self.process.stdout.read()
        failed = self.process.returncode != 0
        self.process.stdout.close()
        self._finish()
        try:
            paths = [] if failed else json.loads(output.decode("utf-8") or "[]")
        except ValueError:
            failed, paths = True, []
        if failed:
            self.app.toast(FAILED)
        elif paths:
            self.chosen(paths)

    def close(self):
        if self.process:
            self.process.kill()
            self.process.stdout.close()
            self._finish()
