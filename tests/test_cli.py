"""The `babel` command and the legacy interpreter form agree."""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

import babel_cli
from babel_version import __version__


def _write(tmp_path, code='print "hi"'):
    prog = tmp_path / "prog.bbl"
    prog.write_text(code + "\n", encoding="utf-8")
    return str(prog)


def test_version_and_help(capsys):
    assert babel_cli.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == f"babel {__version__}"
    assert babel_cli.main(["--help"]) == 0
    assert "babel run" in capsys.readouterr().out
    assert babel_cli.main([]) == 2


def test_run_and_check(tmp_path, capsys):
    prog = _write(tmp_path)
    assert babel_cli.main(["run", prog]) == 0
    assert capsys.readouterr().out.strip() == "hi"
    assert babel_cli.main(["check", prog, "--strict"]) == 0
    assert "No syntax problems" in capsys.readouterr().out


def test_legacy_positional_form(tmp_path, capsys):
    prog = _write(tmp_path)
    assert babel_cli.main([prog, "run"]) == 0
    assert capsys.readouterr().out.strip() == "hi"
    assert babel_cli.main([prog, "check"]) == 0


def test_missing_file_is_an_error_not_a_traceback(tmp_path, capsys):
    assert babel_cli.main(["run", str(tmp_path / "nope.bbl")]) == 1
    assert "Error:" in capsys.readouterr().err


def test_version_single_source_of_truth():
    import babel_interpreter
    assert babel_interpreter.__version__ == __version__
    pyproject = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = { attr = "babel_version.__version__" }' in pyproject
    assert 'babel = "babel_cli:main"' in pyproject


def test_strict_check_knows_membership_operator():
    # Regression: `in` was reported as an undefined variable.
    from babel_interpreter import BabelInterpreter
    code = "xs = [1, 2]\nif 1 in xs\n    print \"y\"\n"
    assert BabelInterpreter().check(code, strict=True) == []


def test_unknown_and_misspelled_flags_error(tmp_path, capsys):
    prog = _write(tmp_path)
    assert babel_cli.main([prog, "check", "--strcit"]) == 2
    assert babel_cli.main([prog, "run", "extra"]) == 2
    assert babel_cli.main([prog, "bogus"]) == 2
    assert babel_cli.main(["run", prog, "--strict"]) == 2
    assert "unexpected argument" in capsys.readouterr().err


def test_output_option_and_no_clobber(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    prog = _write(tmp_path)
    sentinel = tmp_path / "output.py"
    sentinel.write_text("# mine, do not touch\n", encoding="utf-8")
    assert babel_cli.main([prog, "python"]) == 0
    out = capsys.readouterr().out
    assert "hi" in out
    assert sentinel.read_text(encoding="utf-8") == "# mine, do not touch\n"
    chosen = tmp_path / "chosen.py"
    assert babel_cli.main([prog, "python", "-o", str(chosen)]) == 0
    assert chosen.exists() and "hi" in chosen.read_text(encoding="utf-8")
    # real elapsed time, not a hard-coded zero
    import re
    m = re.search(r"Time: (\d+\.\d{4})s", capsys.readouterr().out)
    assert m and float(m.group(1)) > 0


def test_failed_compile_never_runs_stale_executable(tmp_path):
    """Valid program, then an invalid one with the same -o: the first
    program must not run again, and the exit code must be non-zero."""
    import shutil
    import subprocess
    if not (shutil.which("gcc") or shutil.which("clang")):
        import pytest
        pytest.skip("no C compiler")
    first = tmp_path / "first.bbl"
    first.write_text('print "first"\n', encoding="utf-8")
    second = tmp_path / "second.bbl"
    second.write_text("print undefined_thing +\n", encoding="utf-8")
    out_c = tmp_path / "output.c"
    ok = subprocess.run([sys.executable, str(ROOT_DIR / "babel_interpreter.py"),
                         str(first), "c", "-o", str(out_c)],
                        capture_output=True, text=True, timeout=120, cwd=tmp_path)
    assert ok.returncode == 0 and "first" in ok.stdout
    bad = subprocess.run([sys.executable, str(ROOT_DIR / "babel_interpreter.py"),
                          str(second), "c", "-o", str(out_c)],
                         capture_output=True, text=True, timeout=120, cwd=tmp_path)
    assert bad.returncode != 0
    assert "first" not in bad.stdout


def test_native_compile_failure_is_failure_even_if_exe_exists(tmp_path):
    import babel_interpreter
    exe = tmp_path / "prog.exe"
    exe.write_text("stale", encoding="utf-8")
    src = tmp_path / "output.c"
    src.write_text("not C at all {{{", encoding="utf-8")
    import shutil
    compiler = shutil.which("gcc") or shutil.which("clang")
    if not compiler:
        import pytest
        pytest.skip("no C compiler")
    assert babel_interpreter._compile_native_source(
        [[compiler, str(src), "-o", str(exe)]], str(exe), "C") is False
    assert exe.read_text(encoding="utf-8") == "stale"
