"""Isolated local-only fixtures shared by the helper regression suites."""

import contextlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
import uuid

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
INTAKE = "7011c505b670ff74dadc19eb30a24dc2eee87177"
TRAILER = "Co-authored-by: Copilot App <223556219+Copilot@users.noreply.github.com>"
sys.path.insert(0, str(ROOT / ".github/scripts"))
import source_version as source

# PR #9 adds DockMenuController.cpp/.h to the Xcode project and renames the
# experimental DOCK MENU command to DOCK SET MENU. Those are the only intake
# deltas permitted in the coordinator's project files; everything else there,
# and the committed package around them, must still match the intake commit.
DOCK_MENU_PROJECT_ENTRY = re.compile(
    rb"^.*(?:48FF3EA026AFCE9B00294463|48FF3EA126AFCE9B00294463|"
    rb"48FF3E9E26AFCE9B00294463|48FF3E9F26AFCE9B00294463).*\n",
    re.MULTILINE,
)


def without_dock_menu_project_entries(data):
    """Strip the two DOCK SET MENU source entries from a pbxproj payload."""
    return DOCK_MENU_PROJECT_ENTRY.sub(b"", data)


def without_dock_menu_command_rename(data):
    """Reverse the DOCK MENU -> DOCK SET MENU rename in a manifest payload."""
    return data.replace(b'"DOCK SET MENU(&J)"', b'"DOCK MENU(&J)"')



@contextlib.contextmanager
def cwd(path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


def original(path):
    return subprocess.check_output(["git", "show", f"{INTAKE}:{path}"], cwd=ROOT)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.root = ROOT / "tests" / (".helper-" + uuid.uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)

    def write(self, relative, data):
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def sources(self, destination=None, *, anchor=False):
        destination = self.root if destination is None else destination
        for path in source.SOURCE_PATHS:
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = original(path)
            if not anchor:
                version = source.read(ROOT).encode()
                if path == source.PROJECT:
                    raw = raw.replace(b"MARKETING_VERSION = 2.4.0;",
                                      b"MARKETING_VERSION = " + version + b";")
                    raw = raw.replace(b"CURRENT_PROJECT_VERSION = 2.3.0;",
                                      b"CURRENT_PROJECT_VERSION = " + version + b";")
                elif path == source.PLIST:
                    raw = raw.replace(b"<string>2.4.0</string>",
                                      b"<string>" + version + b"</string>")
                elif path == source.LOCALIZED:
                    raw = raw.replace(b'CFBundleShortVersionString = "2.3.0";',
                                      b'CFBundleShortVersionString = "' + version + b'";')
                    raw = raw.replace(b"Dock Tile version 2.3.0,",
                                      b"Dock Tile version " + version + b",")
            target.write_bytes(raw)


class GitFixture(Fixture):
    def setUp(self):
        super().setUp()
        self.local = self.root / "checkout"
        self.local.mkdir()
        self.bare = self.root / "origin.git"
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = {
            "PATH": os.environ["PATH"], "HOME": str(self.home),
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0", "PYTHONDONTWRITEBYTECODE": "1",
            "LC_ALL": "C", "LANG": "C",
        }
        self.git("init", "--quiet", "-b", "selected")
        for key, value in (("user.name", "Offline Fixture"),
                           ("user.email", "fixture@example.invalid"),
                           ("commit.gpgsign", "false"), ("tag.gpgsign", "false"),
                           ("core.autocrlf", "false"), ("core.filemode", "true"),
                           ("push.followTags", "true"), ("safe.bareRepository", "explicit")):
            self.git("config", key, value)
        self.git("commit", "--quiet", "--allow-empty", "-m", "ancestor")
        self.ancestor = self.git("rev-parse", "HEAD")
        self.sources(self.local)
        shutil.copytree(ROOT / ".github/scripts", self.local / ".github/scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / ".github/hooks", self.local / ".github/hooks")
        shutil.copytree(ROOT / ".github/migration-hooks", self.local / ".github/migration-hooks")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "selected source fixture")
        self.sha = self.git("rev-parse", "HEAD")
        self.ref = "refs/heads/selected"
        self.git("init", "--bare", "--quiet", str(self.bare))
        self.git("remote", "add", "origin", str(self.bare))
        self.git("-c", "push.followTags=false", "push", "--quiet", "--no-follow-tags",
                 "origin", f"HEAD:{self.ref}")

    def git(self, *args, input=None, check=True):
        if args and args[0] == "commit" and args[-2:] != ("-m", TRAILER):
            args = (*args, "-m", TRAILER)
        if args and args[0] == "commit-tree":
            input = (input or "").rstrip() + (
                "" if (input or "").rstrip().endswith(TRAILER) else "\n\n" + TRAILER
            ) + "\n"
        result = subprocess.run(["git", *args], cwd=self.local, env=self.env, input=input,
                                text=True, capture_output=True, check=check)
        return result.stdout.strip() if check else result

    def remote(self):
        return self.git("--git-dir=" + str(self.bare), "rev-parse", self.ref)

    def cli(self, relative, *args, env=None):
        return subprocess.run([sys.executable, relative, *args], cwd=self.local,
                              env=self.env if env is None else env, text=True,
                              capture_output=True, timeout=60)
