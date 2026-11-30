"""Which version of the game this is, and updating it from GitHub.

BUILD is a short fingerprint of the game's own code (the .py files in game/).
Two copies with the same code have the same BUILD however they were downloaded
(git clone or ZIP), so LAN rooms can insist that everyone runs the same version.

Updating uses Git, which a cloned copy already has; nothing else is needed.
A copy downloaded as a ZIP has no Git history, so it is pointed to the website.
"""

import glob
import hashlib
import logging
import os
import shutil
import subprocess
import sys
import threading

from . import config as C

REPO_URL = "https://github.com/00Edward/Brawlers"
UPDATE_HINT = "Both PCs need the latest version: Main menu > UPDATE."


def build_id(root=C.ROOT):
    """8 hex characters that change whenever any game code changes."""
    digest = hashlib.sha256()
    for path in sorted(glob.glob(os.path.join(root, "game", "*.py"))):
        try:
            with open(path, "rb") as handle:
                code = handle.read()
        except OSError:
            continue
        # Git may store Windows or Unix line endings; they are the same code.
        digest.update(os.path.basename(path).encode() + b"\0")
        digest.update(code.replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()[:8]


BUILD = build_id()


def run_git(*args, root=C.ROOT, timeout=60):
    """(exit code, output) of a git command in the game folder."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                              timeout=timeout, creationflags=flags)
    except (OSError, subprocess.SubprocessError) as error:
        return 1, str(error)
    return done.returncode, (done.stdout + done.stderr).strip()


class Updater:
    """Checks GitHub for a newer version and pulls it, in the background so the
    screen keeps drawing. state is one of: checking, up_to_date, updated,
    no_git, local_changes, error. detail holds a sentence for the screen."""

    def __init__(self, run=run_git, has_git=None):
        self.run = run
        self.has_git = has_git if has_git is not None else bool(shutil.which("git"))
        self.state, self.detail = "checking", "Checking GitHub for a newer version..."
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.state, self.detail = "checking", "Checking GitHub for a newer version..."
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def _work(self):
        try:
            self.state, self.detail = self._update()
        except Exception as error:  # never let a failed update stop the game
            logging.warning("Update failed", exc_info=True)
            self.state, self.detail = "error", f"The update failed: {error}"[:120]

    def _update(self):
        if not self.has_git:
            return "no_git", "Git is not installed, so this copy cannot update itself."
        code, _ = self.run("rev-parse", "--is-inside-work-tree")
        if code:
            return "no_git", "This copy was not downloaded with Git, so it cannot update itself."
        code, output = self.run("fetch", "--quiet")
        if code:
            return "error", "Could not reach GitHub. Check the internet connection."
        code, behind = self.run("rev-list", "--count", "HEAD..@{u}")
        if code or not behind.strip().isdigit():
            return "error", "This copy is not following the GitHub repository."
        behind = int(behind.strip())
        if behind == 0:
            return "up_to_date", "You already have the latest version."
        code, output = self.run("pull", "--ff-only", "--quiet")
        if code:
            if "overwritten" in output or "local changes" in output:
                return "local_changes", ("Files here were changed by hand, so the update "
                                         "was not applied. Nothing was lost.")
            return "error", ("The update could not be applied automatically. "
                             "Nothing was changed.")
        changes = "1 new change" if behind == 1 else f"{behind} new changes"
        return "updated", f"Updated with {changes}. Restart the game to use them."


def restart():
    """Start a fresh copy of the game; the caller then quits this one."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([sys.executable, os.path.join(C.ROOT, "main.py")], cwd=C.ROOT,
                     creationflags=flags)


UNINSTALLER = os.path.join(C.ROOT, "installer", "MonoBrawlUninstall.bat")


def start_uninstall():
    """Open the uninstall window for this copy of the game. It waits for the
    game to close before removing anything. False if it is not available."""
    if sys.platform != "win32" or not os.path.isfile(UNINSTALLER):
        return False
    import shutil
    import tempfile
    copy = os.path.join(tempfile.gettempdir(), "MonoBrawlUninstall.bat")
    shutil.copyfile(UNINSTALLER, copy)  # never run from inside the folder it removes
    env = dict(os.environ, MONOBRAWL_FOLDER=C.ROOT, MONOBRAWL_WAIT_PID=str(os.getpid()))
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(["cmd.exe", "/c", copy], cwd=tempfile.gettempdir(), env=env,
                     creationflags=flags)
    return True
