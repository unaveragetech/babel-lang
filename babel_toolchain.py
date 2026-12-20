"""Babel's own Rust toolchain, so nobody has to install Rust by hand.

The compiler (rustc) is far too large to commit to git (the core library alone is
over 100 MB), so Babel keeps it next to the project instead, in `toolchain/`:

    python tools/get_rust.py        # one-time, about 170 MB, uses the official installer

It is also fetched automatically the first time you run a program with the `rust`
target and no Rust is found. Nothing is installed system-wide and your PATH is not
changed. Set BABEL_NO_DOWNLOAD=1 to stop any automatic download.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
TOOLCHAIN = ROOT / "toolchain"
CARGO_HOME = TOOLCHAIN / "cargo"
RUSTUP_HOME = TOOLCHAIN / "rustup"
_EXE = ".exe" if os.name == "nt" else ""


def _bin_dir() -> Path:
    return CARGO_HOME / "bin"


def activate() -> None:
    """Make a bundled toolchain visible to this process (and the programs it starts)."""
    if (_bin_dir() / f"rustc{_EXE}").exists():
        os.environ["CARGO_HOME"] = str(CARGO_HOME)
        os.environ["RUSTUP_HOME"] = str(RUSTUP_HOME)
        path = os.environ.get("PATH", "")
        if str(_bin_dir()) not in path.split(os.pathsep):
            os.environ["PATH"] = str(_bin_dir()) + os.pathsep + path


def _installer_triple() -> str:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if os.name == "nt":
        # With mingw gcc around, the gnu build links without Visual Studio.
        if arm:
            return "aarch64-pc-windows-msvc"
        return "x86_64-pc-windows-gnu" if shutil.which("gcc") else "x86_64-pc-windows-msvc"
    if sys.platform == "darwin":
        return "aarch64-apple-darwin" if arm else "x86_64-apple-darwin"
    return "aarch64-unknown-linux-gnu" if arm else "x86_64-unknown-linux-gnu"


def ensure_rust(quiet: bool = False) -> Optional[str]:
    """Return the path to rustc, installing the bundled toolchain if there is none."""
    activate()
    found = shutil.which("rustc")
    if found:
        return found
    if os.environ.get("BABEL_NO_DOWNLOAD"):
        return None
    say = (lambda *_a: None) if quiet else (lambda *a: print(*a, file=sys.stderr))
    triple = _installer_triple()
    host = triple
    url = f"https://static.rust-lang.org/rustup/dist/{host}/rustup-init{_EXE}"
    say(f"Rust not found. Downloading Babel's Rust toolchain (about 170 MB) into {TOOLCHAIN} ...")
    TOOLCHAIN.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        installer = Path(tmp) / f"rustup-init{_EXE}"
        try:
            urllib.request.urlretrieve(url, installer)  # nosec B310 - fixed https URL on static.rust-lang.org
        except Exception as exc:  # network down, offline machine, ...
            say(f"Could not download Rust ({exc}). Install it from https://rustup.rs and try again.")
            return None
        installer.chmod(0o755)
        env = dict(os.environ, CARGO_HOME=str(CARGO_HOME), RUSTUP_HOME=str(RUSTUP_HOME))
        cmd = [str(installer), "-y", "--profile", "minimal", "--no-modify-path",
               "--default-host", host, "--default-toolchain", "stable"]
        result = subprocess.run(cmd, env=env, capture_output=quiet, text=True, check=False)  # nosec B603
        if result.returncode != 0:
            say("The Rust installer did not finish. See the messages above.")
            return None
    activate()
    return shutil.which("rustc")


def main() -> int:
    path = ensure_rust()
    if not path:
        return 1
    print(subprocess.run([path, "--version"], capture_output=True, text=True, check=False).stdout.strip())  # nosec B603
    print(f"rustc: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
