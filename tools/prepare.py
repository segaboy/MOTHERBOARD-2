"""Fetch the pinned build dependencies. Existing checkouts are read-only."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
BOOTHUSH = "85d4fb19daec3a563374f2035815dc0c0e6ef8f9"
LAKESNES = "9db90b86e46a377609305e298dd92d71cd1d4c8a"


def git(folder, *args):
    return subprocess.run(
        ["git", "-C", folder, *args], check=True, stdout=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace"
    ).stdout.strip()


def verify(folder, revision, patch):
    if not (folder / ".git").exists() or git(folder, "rev-parse", "HEAD") != revision:
        raise ValueError(f"{folder} is not a checkout of {revision}")
    if patch:
        # This also checks newly added files that are outside the base commit.
        git(folder, "apply", "--reverse", "--check", patch)
    elif not (folder / "snes" / "ppu.c").is_file() or not (folder / "LICENSE.txt").is_file():
        raise ValueError(f"Incomplete LakeSnes checkout at {folder}")


def prepare(folder, source, revision, patch=None):
    if folder.exists() or folder.is_symlink():
        try:
            verify(folder, revision, patch)
        except (ValueError, subprocess.CalledProcessError) as error:
            raise ValueError(
                f"Leaving {folder} untouched. Preserve your changes and move the "
                f"directory aside before retrying. Details: {error}"
            ) from error
        print(f"Reusing {folder.name} at {revision[:12]}")
        return

    # Publish only after fetching and verifying the complete dependency.
    print(f"Preparing {folder.name} at {revision[:12]}", flush=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".prepare-") as temp:
        repo = Path(temp) / "tree"
        repo.mkdir()
        git(repo, "init", "--quiet")
        git(repo, "config", "core.autocrlf", "false")
        git(repo, "remote", "add", "origin", source)
        git(repo, "fetch", "--no-tags", "--depth=1", "origin", revision)
        if not patch:
            git(repo, "sparse-checkout", "set", "--no-cone", "/snes/", "/LICENSE.txt")
        git(repo, "checkout", "--quiet", "--detach", revision)
        if patch:
            git(repo, "apply", "--check", patch)
            git(repo, "apply", patch)
        verify(repo, revision, patch)
        repo.rename(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boothush-source", default="https://github.com/segaboy/boothush.git",
                        help="Git URL or absolute path to a local BootHush mirror")
    parser.add_argument("--lakesnes-source", default="https://github.com/angelo-wf/LakeSnes.git",
                        help="Git URL or absolute path to a local LakeSnes mirror")
    args = parser.parse_args()
    patch = ROOT / "BootHush-v18.patch"
    if not patch.is_file():
        raise FileNotFoundError(patch)
    prepare(ROOT / "boothush", args.boothush_source, BOOTHUSH, patch)
    prepare(ROOT / "snes" / "LakeSnes", args.lakesnes_source, LAKESNES)
    print("BootHush and the offline SNES reference core are ready.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Dependency setup failed: {error}")
