"""Babel's own toolchains, kept inside the project so nobody has to source them.

Compilers are far too big to commit to git (Rust's core library alone is over 100 MB,
a JDK is about 200 MB), so `python setup_babel.py` downloads the official builds into
`toolchain/` next to the code. Nothing is installed system-wide and PATH is never
changed; Babel puts `toolchain/` first on its own PATH each time it starts.

    python setup_babel.py            # everything this machine is missing
    python setup_babel.py --check    # just report what is ready
    python setup_babel.py rust java  # only these

Components: rust, node (with TypeScript), java, cc (gcc/g++, Windows only; on
Linux and macOS the system compiler is used).
Set BABEL_NO_DOWNLOAD=1 to stop any automatic download.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent
TOOLCHAIN = ROOT / "toolchain"
CARGO_HOME = TOOLCHAIN / "cargo"
RUSTUP_HOME = TOOLCHAIN / "rustup"
_EXE = ".exe" if os.name == "nt" else ""
_UA = {"User-Agent": "babel-setup"}
COMPONENTS = ("rust", "node", "java", "cc")


# -- finding what is already inside the project -------------------------------------
def _bin_dirs() -> list[Path]:
    dirs = [CARGO_HOME / "bin"]
    for name in ("node", "java", "cc"):
        base = TOOLCHAIN / name
        dirs += [base / "bin", base / "Contents" / "Home" / "bin", base]
    dirs.append(TOOLCHAIN / "ts" / "node_modules" / ".bin")
    return [d for d in dirs if d.is_dir()]


def activate() -> None:
    """Make bundled tools visible to this process (and every program it starts)."""
    dirs = _bin_dirs()
    if not dirs:
        return
    if (CARGO_HOME / "bin" / f"rustc{_EXE}").exists():
        os.environ["CARGO_HOME"] = str(CARGO_HOME)
        os.environ["RUSTUP_HOME"] = str(RUSTUP_HOME)
    jdk = TOOLCHAIN / "java"
    if jdk.is_dir():
        os.environ["JAVA_HOME"] = str(jdk / "Contents" / "Home" if (jdk / "Contents" / "Home").is_dir() else jdk)
    have = os.environ.get("PATH", "").split(os.pathsep)
    fresh = [str(d) for d in dirs if str(d) not in have]
    if fresh:
        os.environ["PATH"] = os.pathsep.join(fresh + have)


# -- helpers ---------------------------------------------------------------------------
def _say(*a) -> None:
    print(*a, file=sys.stderr, flush=True)


def _machine() -> tuple[str, str]:
    """(os, arch) as 'windows|linux|mac' and 'x64|arm64'."""
    arm = platform.machine().lower() in ("arm64", "aarch64")
    system = "windows" if os.name == "nt" else "mac" if sys.platform == "darwin" else "linux"
    return system, "arm64" if arm else "x64"


def _download(url: str, dest: Path, label: str) -> None:
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req) as resp, open(dest, "wb") as out:  # nosec B310 - fixed https sources
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        last = -1
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total and sys.stderr.isatty() is False:
                pct = done * 100 // total // 10 * 10
                if pct != last:
                    last = pct
                    _say(f"  {label}: {pct}%")
            elif total:
                print(f"\r  {label}: {done * 100 // total}%", end="", file=sys.stderr, flush=True)
    if total and sys.stderr.isatty():
        print(file=sys.stderr)


def _unpack(archive: Path, dest: Path) -> None:
    """Extract and flatten a single top-level folder, so dest/bin is where bin should be."""
    tmp = dest.with_name(dest.name + ".part")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
    else:
        with tarfile.open(archive) as t:
            t.extractall(tmp)  # nosec B202 - official archives from fixed hosts
    entries = list(tmp.iterdir())
    src = entries[0] if len(entries) == 1 and entries[0].is_dir() else tmp
    shutil.rmtree(dest, ignore_errors=True)
    shutil.move(str(src), str(dest))
    shutil.rmtree(tmp, ignore_errors=True)


def _json(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=_UA)) as r:  # nosec B310
        return json.load(r)


def _fetch_archive(url: str, name: str, dest: Path, ext: str) -> None:
    TOOLCHAIN.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / f"{name}{ext}"
        _download(url, archive, name)
        _unpack(archive, dest)


# -- components --------------------------------------------------------------------------
def _installer_triple() -> str:
    system, arch = _machine()
    if system == "windows":
        if arch == "arm64":
            return "aarch64-pc-windows-msvc"
        # With mingw gcc around, the gnu build links without Visual Studio.
        return "x86_64-pc-windows-gnu" if shutil.which("gcc") else "x86_64-pc-windows-msvc"
    if system == "mac":
        return "aarch64-apple-darwin" if arch == "arm64" else "x86_64-apple-darwin"
    return "aarch64-unknown-linux-gnu" if arch == "arm64" else "x86_64-unknown-linux-gnu"


def install_rust() -> bool:
    host = _installer_triple()
    url = f"https://static.rust-lang.org/rustup/dist/{host}/rustup-init{_EXE}"
    TOOLCHAIN.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        installer = Path(tmp) / f"rustup-init{_EXE}"
        _download(url, installer, "rustup")
        installer.chmod(0o755)
        env = dict(os.environ, CARGO_HOME=str(CARGO_HOME), RUSTUP_HOME=str(RUSTUP_HOME))
        cmd = [str(installer), "-y", "--profile", "minimal", "--no-modify-path",
               "--default-host", host, "--default-toolchain", "stable"]
        return subprocess.run(cmd, env=env, check=False).returncode == 0  # nosec B603


def install_node() -> bool:
    system, arch = _machine()
    releases = _json("https://nodejs.org/dist/index.json")
    version = next(r["version"] for r in releases if r["lts"])
    plat = {"windows": "win", "linux": "linux", "mac": "darwin"}[system]
    ext = ".zip" if system == "windows" else ".tar.xz"
    url = f"https://nodejs.org/dist/{version}/node-{version}-{plat}-{arch}{ext}"
    _fetch_archive(url, "node", TOOLCHAIN / "node", ext)
    activate()
    npm = shutil.which("npm")
    if not npm:
        return False
    _say("  installing TypeScript ...")
    ts_home = TOOLCHAIN / "ts"
    ts_home.mkdir(exist_ok=True)
    r = subprocess.run([npm, "install", "--prefix", str(ts_home), "typescript", "--no-audit", "--no-fund"],  # nosec B603
                       check=False, capture_output=True, text=True)
    return r.returncode == 0


def install_java() -> bool:
    system, arch = _machine()
    plat = {"windows": "windows", "linux": "linux", "mac": "mac"}[system]
    url = f"https://api.adoptium.net/v3/binary/latest/21/ga/{plat}/{arch}/jdk/hotspot/normal/eclipse"
    ext = ".zip" if system == "windows" else ".tar.gz"
    _fetch_archive(url, "java", TOOLCHAIN / "java", ext)
    return True


def install_cc() -> bool:
    system, arch = _machine()
    if system != "windows" or arch != "x64":
        _say("  C/C++: using the system compiler (install gcc/clang with your package manager).")
        return bool(shutil.which("gcc") or shutil.which("clang"))
    rel = _json("https://api.github.com/repos/brechtsanders/winlibs_mingw/releases/latest")
    asset = next(a for a in rel["assets"]
                 if a["name"].startswith("winlibs-x86_64-posix-seh-gcc") and a["name"].endswith(".zip")
                 and "llvm" not in a["name"])
    _fetch_archive(asset["browser_download_url"], "mingw", TOOLCHAIN / "cc", ".zip")
    return True


_INSTALL: dict[str, Callable[[], bool]] = {
    "rust": install_rust, "node": install_node, "java": install_java, "cc": install_cc,
}
_PROBES = {
    "rust": ("rustc",), "node": ("node", "tsc"), "java": ("javac", "java"), "cc": ("gcc", "g++"),
}
_SIZE = {"rust": "~250 MB download, ~850 MB on disk", "node": "~40 MB download", "java": "~200 MB download", "cc": "~260 MB download"}
_NEEDS = {
    "rust": "Rust target", "node": "JavaScript and TypeScript targets",
    "java": "Java target", "cc": "C and C++ targets",
}


def status() -> dict[str, bool]:
    activate()
    out = {}
    for name, tools in _PROBES.items():
        if name == "cc" and not all(shutil.which(t) for t in tools):
            out[name] = bool(shutil.which("clang") and shutil.which("clang++"))
        else:
            out[name] = all(shutil.which(t) for t in tools)
    return out


def ensure(name: str, quiet: bool = False) -> bool:
    """Make sure a component is usable, downloading it if it is missing."""
    if status()[name]:
        return True
    if os.environ.get("BABEL_NO_DOWNLOAD"):
        return False
    if not quiet:
        _say(f"{name}: not found. Fetching it into {TOOLCHAIN} ({_SIZE[name]}) ...")
    try:
        ok = _INSTALL[name]()
    except Exception as exc:  # offline, blocked, disk full ...
        _say(f"  could not install {name}: {exc}")
        return False
    activate()
    return ok and status()[name]


def ensure_rust(quiet: bool = False) -> Optional[str]:
    return shutil.which("rustc") if ensure("rust", quiet) else None


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    check = "--check" in args
    names = [a for a in args if not a.startswith("-")] or list(COMPONENTS)
    unknown = [n for n in names if n not in COMPONENTS]
    if unknown:
        print(f"unknown component(s): {', '.join(unknown)}; choose from {', '.join(COMPONENTS)}")
        return 2
    print(f"Babel setup ({platform.system()} {platform.machine()}), tools go in {TOOLCHAIN}")
    state = status()
    for name in names:
        print(f"  {'ready ' if state[name] else 'MISSING'}  {name:5}  {_NEEDS[name]}")
    if check:
        return 0 if all(state[n] for n in names) else 1
    failed = []
    for name in names:
        if not state[name]:
            print(f"\nSetting up {name} ...")
            if not ensure(name):
                failed.append(name)
    print()
    final = status()
    for name in names:
        print(f"  {'ready ' if final[name] else 'MISSING'}  {name}")
    if failed:
        print(f"\nCould not set up: {', '.join(failed)}. Babel still works for the other targets.")
        return 1
    print("\nAll set. Try: python babel_interpreter.py examples/04_grades.bbl rust")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
