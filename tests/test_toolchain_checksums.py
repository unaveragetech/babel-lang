"""Toolchain downloads must verify against the publisher's SHA-256 and
fail closed. Fixtures/mocks only — no real toolchain is downloaded here."""
import hashlib
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

import unilingua_toolchain as toolchain


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_verify_accepts_matching_digest(tmp_path):
    blob = tmp_path / "node.tar.xz"
    blob.write_bytes(b"official build")
    toolchain._verify_sha256(blob, _digest(b"official build"), "node")  # no raise


@pytest.mark.parametrize("expected", [None, "", "not-a-digest", "ab" * 10])
def test_verify_fails_closed_without_a_real_checksum(tmp_path, expected):
    blob = tmp_path / "node.tar.xz"
    blob.write_bytes(b"official build")
    with pytest.raises(toolchain.ChecksumError):
        toolchain._verify_sha256(blob, expected, "node")


def test_verify_rejects_tampered_download(tmp_path):
    blob = tmp_path / "rustup-init"
    blob.write_bytes(b"tampered")
    with pytest.raises(toolchain.ChecksumError, match="mismatch"):
        toolchain._verify_sha256(blob, _digest(b"official build"), "rustup")


def test_parse_node_shasums():
    good, other = "a" * 64, "b" * 64
    text = f"{other}  node-v22.0.0-linux-arm64.tar.xz\n{good}  node-v22.0.0-linux-x64.tar.xz\n"
    assert toolchain._parse_shasums(text, "node-v22.0.0-linux-x64.tar.xz") == good
    assert toolchain._parse_shasums(text, "node-v22.0.0-win-x64.zip") is None


def test_parse_rustup_sha256():
    good = "c" * 64
    assert toolchain._parse_shasums(f"{good} *./rustup-init\n", "rustup-init") == good
    assert toolchain._parse_shasums(f"{good} *./rustup-init.exe\n", "rustup-init.exe") == good
    assert toolchain._parse_shasums(good + "\n", "rustup-init") == good
    assert toolchain._parse_shasums("garbage\n", "rustup-init") is None


def test_fetch_archive_verifies_before_unpacking(tmp_path, monkeypatch):
    payload = b"not really an archive"
    unpacked = []
    monkeypatch.setattr(toolchain, "TOOLCHAIN", tmp_path)
    monkeypatch.setattr(toolchain, "_download", lambda url, dest, label: Path(dest).write_bytes(payload))
    monkeypatch.setattr(toolchain, "_unpack", lambda archive, dest: unpacked.append(dest))

    with pytest.raises(toolchain.ChecksumError):
        toolchain._fetch_archive("https://example.invalid/x.zip", "node", tmp_path / "node", ".zip",
                                 sha256=_digest(b"something else"))
    assert unpacked == []  # mismatch: never unpacked

    toolchain._fetch_archive("https://example.invalid/x.zip", "node", tmp_path / "node", ".zip",
                             sha256=_digest(payload))
    assert unpacked == [tmp_path / "node"]


def test_install_cc_uses_github_asset_digest(monkeypatch):
    seen = {}
    release = {"assets": [
        {"name": "winlibs-x86_64-posix-seh-gcc-1-llvm-2-mingw-w64ucrt-3-r1.zip",
         "browser_download_url": "https://example.invalid/llvm.zip", "digest": "sha256:" + "d" * 64},
        {"name": "winlibs-x86_64-posix-seh-gcc-1-mingw-w64ucrt-3-r1.zip",
         "browser_download_url": "https://example.invalid/mingw.zip", "digest": "sha256:" + "e" * 64},
    ]}
    monkeypatch.setattr(toolchain, "_machine", lambda: ("windows", "x64"))
    monkeypatch.setattr(toolchain, "_json", lambda url: release)
    monkeypatch.setattr(toolchain, "_fetch_archive",
                        lambda url, name, dest, ext, sha256=None: seen.update(url=url, sha256=sha256))
    assert toolchain.install_cc() is True
    assert seen == {"url": "https://example.invalid/mingw.zip", "sha256": "e" * 64}


def test_install_java_uses_adoptium_checksum(monkeypatch):
    seen = {}
    assets = [{"binary": {"package": {
        "name": "OpenJDK21U-jdk_x64_linux_hotspot.tar.gz",
        "link": "https://example.invalid/jdk.tar.gz",
        "checksum": "f" * 64,
    }}}]
    monkeypatch.setattr(toolchain, "_machine", lambda: ("linux", "x64"))
    monkeypatch.setattr(toolchain, "_json", lambda url: assets)
    monkeypatch.setattr(toolchain, "_fetch_archive",
                        lambda url, name, dest, ext, sha256=None: seen.update(url=url, sha256=sha256))
    assert toolchain.install_java() is True
    assert seen == {"url": "https://example.invalid/jdk.tar.gz", "sha256": "f" * 64}


def test_toolchain_dir_override_and_fallback(tmp_path):
    assert toolchain._default_toolchain_dir(tmp_path, {"UNILINGUA_TOOLCHAIN_DIR": "/opt/tc"}) == Path("/opt/tc")
    assert toolchain._default_toolchain_dir(tmp_path, {}) == tmp_path / "toolchain"
    assert toolchain._default_toolchain_dir(Path("/nonexistent-root-xyz"), {}) == \
        Path.home() / ".cache" / "unilingua" / "toolchain"


def test_parse_shasums_rejects_conflicting_duplicates():
    good, other = "a" * 64, "b" * 64
    text = f"{good}  node.tar.xz\n{other}  node.tar.xz\n"
    with pytest.raises(toolchain.ChecksumError, match="conflicting"):
        toolchain._parse_shasums(text, "node.tar.xz")
    # A lone digest disagreeing with the named entry is also a conflict.
    with pytest.raises(toolchain.ChecksumError, match="conflicting"):
        toolchain._parse_shasums(f"{other}\n{good}  node.tar.xz\n", "node.tar.xz")
    # Identical duplicates are fine.
    assert toolchain._parse_shasums(f"{good}  node.tar.xz\n{good}  node.tar.xz\n", "node.tar.xz") == good


def test_parse_shasums_rejects_malformed_entry_for_target():
    with pytest.raises(toolchain.ChecksumError, match="malformed"):
        toolchain._parse_shasums("nothex  node.tar.xz\n", "node.tar.xz")


def test_fetch_archive_creates_nested_toolchain_dir(tmp_path, monkeypatch):
    payload = b"archive bytes"
    nested = tmp_path / "deep" / "deeper" / "toolchain"
    monkeypatch.setattr(toolchain, "TOOLCHAIN", nested)
    monkeypatch.setattr(toolchain, "_download", lambda url, dest, label: Path(dest).write_bytes(payload))
    monkeypatch.setattr(toolchain, "_unpack", lambda archive, dest: None)
    toolchain._fetch_archive("https://example.invalid/x.zip", "node", nested / "node", ".zip",
                             sha256=_digest(payload))
    assert nested.is_dir()


def test_setup_rejects_unknown_flags():
    assert toolchain.main(["--bogus"]) == 2
    assert toolchain.main(["--check", "--bogus"]) == 2
