"""Unilingua's own toolchains, kept inside the project so nobody has to source them.

Compilers are far too big to commit to git (Rust's core library alone is over 100 MB,
a JDK is about 200 MB), so `python setup_unilingua.py` downloads the official builds into
`toolchain/` next to the code. Nothing is installed system-wide and PATH is never
changed; Unilingua puts `toolchain/` first on its own PATH each time it starts.

    python setup_unilingua.py            # everything this machine is missing
    python setup_unilingua.py --check    # just report what is ready
    python setup_unilingua.py rust java  # only these

Components: rust, node (with TypeScript), java, cc (gcc/g++, Windows only; on
Linux and macOS the system compiler is used).
Set UNILINGUA_NO_DOWNLOAD=1 to stop any automatic download.

Every download is verified against the publisher's own SHA-256 before it is
unpacked or run, and a mismatch (or a missing checksum) aborts the install:
rustup's published .sha256, Node's SHASUMS256.txt, Adoptium's package
checksum, and the GitHub release-asset digest for winlibs MinGW. TypeScript
is installed by npm, which verifies registry package integrity itself.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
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


def _default_toolchain_dir(root: Path = ROOT, env: Optional[dict] = None) -> Path:
    """Where downloaded compilers live.

    UNILINGUA_TOOLCHAIN_DIR wins. Otherwise next to the code (a checkout, or a
    user install); if that directory is read-only (a system-wide install),
    a per-user cache directory instead of failing.
    """
    env = os.environ if env is None else env
    override = env.get("UNILINGUA_TOOLCHAIN_DIR") or env.get("BABEL_TOOLCHAIN_DIR")
    if override:
        return Path(override).expanduser()
    if os.access(root, os.W_OK):
        return root / "toolchain"
    return Path.home() / ".cache" / "unilingua" / "toolchain"


TOOLCHAIN = _default_toolchain_dir()
CARGO_HOME = TOOLCHAIN / "cargo"
RUSTUP_HOME = TOOLCHAIN / "rustup"
_EXE = ".exe" if os.name == "nt" else ""
_UA = {"User-Agent": "unilingua-setup"}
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


class ChecksumError(RuntimeError):
    """A downloaded toolchain did not match the publisher's SHA-256."""


_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_sha256(path: Path, expected: Optional[str], label: str) -> None:
    """Fail closed: no checksum, a malformed one, or a mismatch all abort."""
    if not expected or not _HEX64.match(expected.strip()):
        raise ChecksumError(f"{label}: publisher checksum missing or malformed; refusing to use the download")
    actual = _sha256_file(path)
    if actual.lower() != expected.strip().lower():
        raise ChecksumError(
            f"{label}: SHA-256 mismatch (expected {expected.strip().lower()}, got {actual}); "
            "refusing to use the download"
        )
    _say(f"  {label}: SHA-256 verified")


def _parse_shasums(text: str, filename: str) -> Optional[str]:
    """Find `filename` in a SHASUMS256.txt / .sha256 style listing.

    Lines look like `<hex>  <name>` or `<hex> *<name>`; a lone hex digest
    (single-file .sha256) is also accepted. Duplicate entries for the same
    file must agree: conflicting digests are ambiguous and abort, rather
    than silently trusting whichever came first.
    """
    found: set[str] = set()
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) == 1:
            if _HEX64.match(parts[0]):
                found.add(parts[0].lower())
            continue
        name = parts[1].lstrip("*").removeprefix("./")
        if name == filename or Path(name).name == filename:
            if not _HEX64.match(parts[0]):
                raise ChecksumError(
                    f"checksum entry for {filename} is malformed; refusing to use the download"
                )
            found.add(parts[0].lower())
    if len(found) > 1:
        raise ChecksumError(
            f"conflicting checksum entries for {filename}; refusing to use the download"
        )
    return found.pop() if found else None


def _fetch_text(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=_UA)) as r:  # nosec B310 - fixed https sources
        return r.read().decode("utf-8", errors="replace")


def _fetch_archive(url: str, name: str, dest: Path, ext: str, sha256: Optional[str] = None) -> None:
    TOOLCHAIN.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / f"{name}{ext}"
        _download(url, archive, name)
        _verify_sha256(archive, sha256, name)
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
    TOOLCHAIN.mkdir(parents=True, exist_ok=True)
    expected = _parse_shasums(_fetch_text(url + ".sha256"), f"rustup-init{_EXE}")
    with tempfile.TemporaryDirectory() as tmp:
        installer = Path(tmp) / f"rustup-init{_EXE}"
        _download(url, installer, "rustup")
        _verify_sha256(installer, expected, "rustup")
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
    filename = f"node-{version}-{plat}-{arch}{ext}"
    url = f"https://nodejs.org/dist/{version}/{filename}"
    expected = _parse_shasums(_fetch_text(f"https://nodejs.org/dist/{version}/SHASUMS256.txt"), filename)
    _fetch_archive(url, "node", TOOLCHAIN / "node", ext, sha256=expected)
    activate()
    npm = shutil.which("npm")
    if not npm:
        return False
    _say("  installing TypeScript ...")
    ts_home = TOOLCHAIN / "ts"
    ts_home.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([npm, "install", "--prefix", str(ts_home), "typescript", "--no-audit", "--no-fund"],  # nosec B603
                       check=False, capture_output=True, text=True)
    return r.returncode == 0


def install_java() -> bool:
    system, arch = _machine()
    plat = {"windows": "windows", "linux": "linux", "mac": "mac"}[system]
    adoptium_arch = "aarch64" if arch == "arm64" else "x64"
    assets = _json(
        "https://api.adoptium.net/v3/assets/latest/21/hotspot"
        f"?architecture={adoptium_arch}&image_type=jdk&jvm_impl=hotspot&os={plat}&vendor=eclipse"
    )
    package = assets[0]["binary"]["package"]
    ext = ".zip" if system == "windows" else ".tar.gz"
    _fetch_archive(package["link"], "java", TOOLCHAIN / "java", ext, sha256=package.get("checksum"))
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
    digest = str(asset.get("digest") or "")
    expected = digest.removeprefix("sha256:") if digest.startswith("sha256:") else None
    _fetch_archive(asset["browser_download_url"], "mingw", TOOLCHAIN / "cc", ".zip", sha256=expected)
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
    if os.environ.get("UNILINGUA_NO_DOWNLOAD") or os.environ.get("BABEL_NO_DOWNLOAD"):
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
    unknown_flags = [a for a in args if a.startswith("-") and a != "--check"]
    if unknown_flags:
        print(f"unknown flag(s): {', '.join(unknown_flags)}; usage: unilingua setup [--check] [{'|'.join(COMPONENTS)} ...]")
        return 2
    check = "--check" in args
    names = list(dict.fromkeys(a for a in args if not a.startswith("-"))) or list(COMPONENTS)
    unknown = [n for n in names if n not in COMPONENTS]
    if unknown:
        print(f"unknown component(s): {', '.join(unknown)}; choose from {', '.join(COMPONENTS)}")
        return 2
    print(f"Unilingua setup ({platform.system()} {platform.machine()}), tools go in {TOOLCHAIN}")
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
        print(f"\nCould not set up: {', '.join(failed)}. Unilingua still works for the other targets.")
        return 1
    print("\nAll set. Try: python unilingua_interpreter.py examples/04_grades.uni rust")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
