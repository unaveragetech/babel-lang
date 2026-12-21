"""Round 6 rename: Babel Lang -> Unilingua compatibility surface.

Legacy spellings keep working for one version: .bbl files, IMPORT BABEL,
BABEL_* environment variables, and the deprecated `babel` command alias
(declared in pyproject.toml). New spellings are the default everywhere.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import unilingua_interpreter as interp  # noqa: E402


def _run_cli(args, cwd, env=None):
    full_env = {**os.environ, **(env or {})}
    return subprocess.run(
        [sys.executable, str(ROOT / "unilingua_cli.py"), *args],
        capture_output=True, text=True, cwd=cwd, env=full_env, timeout=60,
    )


def test_uni_and_bbl_programs_both_run(tmp_path):
    for name in ("hello.uni", "hello.bbl"):
        (tmp_path / name).write_text('print "hi from " + "unilingua"\n', encoding="utf-8")
        result = _run_cli(["run", name], tmp_path)
        assert result.returncode == 0, result.stderr
        assert "hi from unilingua" in result.stdout


def test_import_babel_legacy_spelling(tmp_path):
    (tmp_path / "helper.uni").write_text(
        "function double(n)\n    return n * 2\n", encoding="utf-8")
    (tmp_path / "main.uni").write_text(
        'IMPORT BABEL "helper.uni" AS h\nprint h.double(21)\n', encoding="utf-8")
    result = _run_cli(["run", "main.uni"], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "42" in result.stdout


def test_import_unilingua_new_spelling(tmp_path):
    (tmp_path / "helper.uni").write_text(
        "function double(n)\n    return n * 2\n", encoding="utf-8")
    (tmp_path / "main.uni").write_text(
        'IMPORT UNILINGUA "helper.uni" AS h\nprint h.double(21)\n', encoding="utf-8")
    result = _run_cli(["run", "main.uni"], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "42" in result.stdout


def test_legacy_bbl_module_file_resolves(tmp_path, monkeypatch):
    (tmp_path / "legacy_mod.bbl").write_text(
        "function triple(n)\n    return n * 3\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    resolved = interp._resolve_unilingua_module_path("legacy_mod")
    assert resolved.name == "legacy_mod.bbl"
    assert resolved.exists()


def test_restrict_imports_env_fallback(monkeypatch):
    monkeypatch.delenv("UNILINGUA_RESTRICT_IMPORTS", raising=False)
    monkeypatch.setenv("BABEL_RESTRICT_IMPORTS", "1")
    assert interp.imports_restricted() is True
    monkeypatch.delenv("BABEL_RESTRICT_IMPORTS", raising=False)
    monkeypatch.setenv("UNILINGUA_RESTRICT_IMPORTS", "1")
    assert interp.imports_restricted() is True
    monkeypatch.delenv("UNILINGUA_RESTRICT_IMPORTS", raising=False)
    assert interp.imports_restricted() is False


def test_pyproject_declares_unilingua_and_deprecated_babel_alias():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "unilingua"' in text
    assert 'unilingua = "unilingua_cli:main"' in text
    assert 'babel = "unilingua_cli:main"' in text
